import re
from datetime import date, datetime, time, timedelta

from django.contrib import messages
from django.db import connection, transaction, IntegrityError, DataError
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.urls import reverse
from django.views.decorators.cache import never_cache


# ===============================================================
# Small helper functions
# ===============================================================

def is_timekeeper_designation(designation):
    # "Time Keeper", "Timekeeper" and "timekeeper" all count
    return designation.replace(" ", "").lower() == "timekeeper"


def is_timekeeper(request):
    # True only for a logged-in, active employee whose designation is Timekeeper
    if "staff_id" not in request.session:
        return False

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT designation, status FROM employee WHERE emp_id = %s",
            [request.session["staff_id"]],
        )
        row = cursor.fetchone()

    if row is None:
        return False
    if row[1] != "Active":
        return False
    return is_timekeeper_designation(row[0])


def as_time(value):
    # MySQL gives a TIME column back in different shapes. Turn any of them into a time
    if value is None:
        return None
    if isinstance(value, timedelta):
        seconds = int(value.total_seconds())
        return time((seconds // 3600) % 24, (seconds // 60) % 60, seconds % 60)
    if isinstance(value, time):
        return value

    text = str(value)
    for pattern in ("%H:%M:%S", "%H:%M"):
        try:
            return datetime.strptime(text, pattern).time()
        except ValueError:
            pass
    return None


def time_text(value):
    # 8:30 AM  (for the tables)
    t = as_time(value)
    if t is None:
        return ""
    return t.strftime("%I:%M %p").lstrip("0")


def time_input(value):
    # 08:30  (for the time boxes of the form)
    t = as_time(value)
    if t is None:
        return ""
    return t.strftime("%H:%M")


def parse_time_text(text):
    # "08:30" -> time, or None when it is not a time
    for pattern in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(text, pattern).time()
        except ValueError:
            pass
    return None


def parse_date_text(text):
    # "2026-12-23" -> date, or None when it is not a date
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None


def pick_date(text):
    # the date to show: today when nothing (or something wrong, or a future date) was asked
    chosen = parse_date_text(text)
    if chosen is None or chosen > date.today():
        return date.today()
    return chosen


def night_text(night_shift, night_minutes):
    # what the Night column shows
    if night_shift != "Yes":
        return "—"
    if night_minutes is None:
        return "Yes"
    return "Yes · " + str(night_minutes) + " min"


def break_text(break_minutes):
    if break_minutes is None:
        return ""
    return str(break_minutes) + " min"


def record_own_attendance(emp_id):
    # Called when a Timekeeper logs in: his own in time for today is saved by itself
    today = date.today().isoformat()
    now = datetime.now().strftime("%H:%M:%S")

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT 1 FROM attendance WHERE emp_id = %s AND att_date = %s",
                [emp_id, today],
            )
            if cursor.fetchone() is None:
                # marked_by stays empty: the system marked it
                cursor.execute(
                    "INSERT INTO attendance (emp_id, marked_by, att_date, in_time) "
                    "VALUES (%s, NULL, %s, %s)",
                    [emp_id, today, now],
                )
    except IntegrityError:
        pass


def load_attendance(att_date):
    # Everybody who has an attendance record on one date: the staffs and the workers
    day = att_date.isoformat()

    staff_rows = []
    worker_rows = []

    with connection.cursor() as cursor:
        # staffs. Columns: 0 id, 1 name, 2 department, 3 designation,
        # 4 in, 5 out, 6 break, 7 night shift, 8 night minutes
        cursor.execute(
            "SELECT e.emp_id, e.name, e.department, e.designation, "
            "a.in_time, a.out_time, a.break_minutes, a.night_shift, a.night_minutes "
            "FROM attendance a "
            "JOIN employee e ON e.emp_id = a.emp_id "
            "JOIN staff s ON s.emp_id = e.emp_id "
            "WHERE a.att_date = %s ORDER BY a.in_time, e.name",
            [day],
        )
        for row in cursor.fetchall():
            staff_rows.append({
                "id": row[0],
                "name": row[1],
                "dept": row[2],
                "designation": row[3],
                "in_time": time_text(row[4]),
                "out_time": time_text(row[5]),
                "break_text": break_text(row[6]),
                "night": night_text(row[7], row[8]),
                "date": day,
            })

        # workers. Same columns, but the 4th one is the worker type
        cursor.execute(
            "SELECT e.emp_id, e.name, e.department, w.worker_type, "
            "a.in_time, a.out_time, a.break_minutes, a.night_shift, a.night_minutes "
            "FROM attendance a "
            "JOIN employee e ON e.emp_id = a.emp_id "
            "JOIN worker w ON w.emp_id = e.emp_id "
            "WHERE a.att_date = %s ORDER BY a.in_time, e.name",
            [day],
        )
        for row in cursor.fetchall():
            worker_rows.append({
                "id": row[0],
                "name": row[1],
                "dept": row[2],
                "worker_type": row[3],
                "in_time": time_text(row[4]),
                "out_time": time_text(row[5]),
                "break_text": break_text(row[6]),
                "night": night_text(row[7], row[8]),
                "date": day,
            })

    return staff_rows, worker_rows


def load_people(table_name, my_id):
    # The names for the dropdown: active staffs or active workers (never the Timekeeper himself)
    if table_name == "staff":
        sql = ("SELECT e.emp_id, e.name, e.department FROM employee e "
               "JOIN staff s ON s.emp_id = e.emp_id "
               "WHERE e.status = 'Active' AND e.emp_id <> %s ORDER BY e.name")
    else:
        sql = ("SELECT e.emp_id, e.name, e.department FROM employee e "
               "JOIN worker w ON w.emp_id = e.emp_id "
               "WHERE e.status = 'Active' AND e.emp_id <> %s ORDER BY e.name")

    people = []
    with connection.cursor() as cursor:
        cursor.execute(sql, [my_id])
        for row in cursor.fetchall():
            people.append({"id": row[0], "name": row[1], "dept": row[2]})
    return people


# ===============================================================
# Timekeeper: the dashboard, the Add popup
# ===============================================================

@never_cache
def timekeeperdashboard(request):
    if not is_timekeeper(request):
        return redirect("home")

    att_date = pick_date(request.GET.get("date", ""))
    staff_rows, worker_rows = load_attendance(att_date)
    my_id = request.session["staff_id"]

    context = {
        "att_date": att_date.isoformat(),
        "today": date.today().isoformat(),
        "staff_rows": staff_rows,
        "worker_rows": worker_rows,
        "staff_options": load_people("staff", my_id),
        "worker_options": load_people("worker", my_id),
    }
    return render(request, "timekeeperdashboard.html", context)


@never_cache
def attendancelookup(request):
    # The Add popup asks: is there already a record for this person on this date?
    if not is_timekeeper(request):
        return JsonResponse({"error": "not allowed"}, status=403)

    emp_text = request.GET.get("emp_id", "")
    chosen = parse_date_text(request.GET.get("date", ""))
    if not emp_text.isdigit() or chosen is None:
        return JsonResponse({"exists": False})

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT in_time, out_time, break_minutes, night_shift, night_minutes "
            "FROM attendance WHERE emp_id = %s AND att_date = %s",
            [int(emp_text), chosen.isoformat()],
        )
        row = cursor.fetchone()

    if row is None:
        return JsonResponse({"exists": False})

    return JsonResponse({
        "exists": True,
        "in_time": time_input(row[0]),
        "out_time": time_input(row[1]),
        "break_minutes": "" if row[2] is None else row[2],
        "night_shift": row[3],
        "night_minutes": "" if row[4] is None else row[4],
    })


def whole_number(text, biggest):
    # "60" -> 60. Returns None when it is empty, -1 when it is not a good number
    if text == "":
        return None
    if not re.fullmatch(r"[0-9]{1,5}", text):
        return -1
    number = int(text)
    if number > biggest:
        return -1
    return number


@never_cache
def markattendance(request):
    if not is_timekeeper(request):
        return redirect("home")
    if request.method != "POST":
        return redirect("timekeeperdashboard")

    my_id = request.session["staff_id"]

    # read the form
    emp_text = request.POST.get("emp_id", "").strip()
    date_text = request.POST.get("att_date", "").strip()
    in_text = request.POST.get("in_time", "").strip()
    out_text = request.POST.get("out_time", "").strip()
    break_text_in = request.POST.get("break_minutes", "").strip()
    night_shift = request.POST.get("night_shift", "No").strip()
    night_text_in = request.POST.get("night_minutes", "").strip()

    back = "timekeeperdashboard"

    # who and when
    if not emp_text.isdigit():
        messages.error(request, "Please choose a name.")
        return redirect(back)
    emp_id = int(emp_text)

    att_date = parse_date_text(date_text)
    if att_date is None:
        messages.error(request, "Please choose a date.")
        return redirect(back)
    if att_date > date.today():
        messages.error(request, "You cannot mark attendance for a future date.")
        return redirect(back)
    day = att_date.isoformat()
    go_to = reverse("timekeeperdashboard") + "?date=" + day

    if night_shift != "Yes" and night_shift != "No":
        messages.error(request, "Night shift must be Yes or No.")
        return redirect(back)

    # the times and the numbers
    out_time = None
    if out_text != "":
        out_time = parse_time_text(out_text)
        if out_time is None:
            messages.error(request, "The out time is not a valid time.")
            return redirect(back)

    break_minutes = whole_number(break_text_in, 1440)
    if break_minutes == -1:
        messages.error(request, "Break time must be a whole number of minutes (0 to 1440).")
        return redirect(back)

    night_minutes = whole_number(night_text_in, 1440)
    if night_minutes == -1:
        messages.error(request, "Night minutes must be a whole number (0 to 1440).")
        return redirect(back)
    if night_shift == "No":
        night_minutes = None

    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                # the person must exist, be active, and not be the Timekeeper himself
                cursor.execute("SELECT status FROM employee WHERE emp_id = %s", [emp_id])
                person = cursor.fetchone()
                if person is None or person[0] != "Active" or emp_id == my_id:
                    messages.error(request, "You cannot mark attendance for this person.")
                    return redirect(back)

                # is there already a record for this person on this date?
                cursor.execute(
                    "SELECT in_time, out_time FROM attendance WHERE emp_id = %s AND att_date = %s",
                    [emp_id, day],
                )
                old = cursor.fetchone()

                if old is None:
                    # ---------- a new record: the in time is needed ----------
                    in_time = parse_time_text(in_text)
                    if in_time is None:
                        messages.error(request, "Please write the in time.")
                        return redirect(back)

                    problem = check_out(in_time, out_time, night_shift, break_minutes, night_minutes)
                    if problem is not None:
                        messages.error(request, problem)
                        return redirect(back)

                    cursor.execute(
                        "INSERT INTO attendance (emp_id, marked_by, att_date, in_time, out_time, "
                        "break_minutes, night_shift, night_minutes) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                        [emp_id, my_id, day, in_time.strftime("%H:%M:%S"),
                         None if out_time is None else out_time.strftime("%H:%M:%S"),
                         break_minutes, night_shift, night_minutes],
                    )
                    message = "Attendance saved."

                elif old[1] is None:
                    # ---------- the in time is saved: add the out time ----------
                    in_time = as_time(old[0])
                    if out_time is None:
                        messages.error(request, "Please write the out time.")
                        return redirect(back)

                    problem = check_out(in_time, out_time, night_shift, break_minutes, night_minutes)
                    if problem is not None:
                        messages.error(request, problem)
                        return redirect(back)

                    cursor.execute(
                        "UPDATE attendance SET out_time = %s, break_minutes = %s, "
                        "night_shift = %s, night_minutes = %s, marked_by = %s "
                        "WHERE emp_id = %s AND att_date = %s",
                        [out_time.strftime("%H:%M:%S"), break_minutes, night_shift,
                         night_minutes, my_id, emp_id, day],
                    )
                    message = "Out time saved."

                else:
                    # ---------- complete: nothing can change ----------
                    messages.error(request, "This record is already complete and cannot be changed.")
                    return redirect(go_to)
    except IntegrityError:
        messages.error(request, "The times are not valid. Please check them.")
        return redirect(back)
    except DataError:
        messages.error(request, "One of the values is not valid.")
        return redirect(back)

    messages.success(request, message)
    return redirect(go_to)


def check_out(in_time, out_time, night_shift, break_minutes, night_minutes):
    # Checks the out time, the break and the night minutes. Returns a problem text, or None
    if out_time is None:
        # no out time yet: break and night minutes have nothing to belong to
        return None

    if night_shift == "No" and out_time <= in_time:
        return "The out time must be later than the in time. For a night shift choose Night shift: Yes."

    if break_minutes is None:
        return "Please write the break time in minutes (write 0 if there was none)."

    if night_shift == "Yes" and night_minutes is None:
        return "Please write the night working minutes."

    return None


# ===============================================================
# Authority: the Attendance page (view only)
# ===============================================================

@never_cache
def attendance(request):
    if "authority_mobile" not in request.session:
        return redirect("home")

    att_date = pick_date(request.GET.get("date", ""))
    staff_rows, worker_rows = load_attendance(att_date)

    context = {
        "att_date": att_date.isoformat(),
        "today": date.today().isoformat(),
        "staff_rows": staff_rows,
        "worker_rows": worker_rows,
    }
    return render(request, "attendance.html", context)