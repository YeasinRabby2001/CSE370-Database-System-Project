from datetime import date

from django.contrib import messages
from django.db import connection, transaction, IntegrityError, DataError
from django.shortcuts import render, redirect
from django.urls import reverse
from django.views.decorators.cache import never_cache

from .views_attendance import pick_date


# ===============================================================
# The processes the supervisor can choose from (group name, steps)
# ===============================================================

PROCESS_GROUPS = [
    ("Collar", [
        "Collar run stitch",
        "Collar turning & point pressing",
        "Collar topstitch",
        "Collar band join",
        "Collar band topstitch",
        "Collar notch/trim",
    ]),
    ("Cuff", [
        "Cuff run stitch",
        "Cuff turning & pressing",
        "Cuff topstitch",
        "Cuff hem/mark",
    ]),
    ("Front & Pocket", [
        "Front placket (box/fused) fold & stitch",
        "Pocket rolling/hemming",
        "Pocket creasing",
        "Pocket attach/set",
        "Brand/main label attach",
    ]),
    ("Back & Sleeve", [
        "Back pleat/box pleat tack",
        "Back yoke attach & topstitch",
        "Sleeve placket (gauntlet) making & attach",
        "Sleeve cuff pleat tack",
    ]),
    ("Shoulder Join (Kandi Join)", [
        "Shoulder join (plain + overlock or safety stitch)",
        "Shoulder topstitch",
    ]),
    ("Collar Attach", [
        "Collar band attach to neckline",
        "Collar band closing/topstitch",
    ]),
    ("Sleeve Attach (Mora Join)", [
        "Sleeve set into armhole",
        "Armhole topstitch",
    ]),
    ("Side Seam Join", [
        "Side seam and underarm join",
    ]),
    ("Cuff Attach", [
        "Cuff attach to sleeve end",
        "Cuff closing topstitch",
    ]),
    ("Bottom Hem", [
        "Bottom hem (rolled hem folder)",
    ]),
    ("Buttonhole & Button Attach", [
        "Buttonhole making",
        "Button attach",
        "Button wrapping/shank",
    ]),
]

# the same steps as one plain list, used to check what the supervisor chose
PROCESSES = []
for group_name, steps in PROCESS_GROUPS:
    for step in steps:
        PROCESSES.append(step)


# ===============================================================
# Small helpers
# ===============================================================

def is_supervisor_person(department, designation):
    # Production department + Supervisor designation (spaces and capital letters do not matter)
    if department is None or designation is None:
        return False
    dept_ok = department.strip().lower() == "production"
    desig_ok = designation.replace(" ", "").lower() == "supervisor"
    return dept_ok and desig_ok


def is_supervisor(request):
    # Is the person using this page a Production Supervisor right now?
    if "staff_id" not in request.session:
        return False

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT department, designation, status FROM employee WHERE emp_id = %s",
            [request.session["staff_id"]],
        )
        row = cursor.fetchone()

    if row is None:
        return False

    department = row[0]
    designation = row[1]
    status = row[2]

    if status != "Active":
        return False
    return is_supervisor_person(department, designation)


def hour_text(hour):
    # 0..24 as text: 8 -> "8 AM", 13 -> "1 PM", 24 -> "12 AM"
    if hour == 24:
        hour = 0
    if hour == 0:
        return "12 AM"
    if hour < 12:
        return str(hour) + " AM"
    if hour == 12:
        return "12 PM"
    return str(hour - 12) + " PM"


def to_24_hour(hour_12, am_pm):
    # 8 + AM -> 8, 8 + PM -> 20, 12 + AM -> 0, 12 + PM -> 12. Wrong input -> None
    if not (hour_12.isascii() and hour_12.isdigit()):
        return None
    hour = int(hour_12)
    if hour < 1 or hour > 12:
        return None
    if am_pm != "AM" and am_pm != "PM":
        return None
    hour = hour % 12
    if am_pm == "PM":
        hour = hour + 12
    return hour


def is_whole_number(text):
    return text.isascii() and text.isdigit()


# ===============================================================
# Loading data
# ===============================================================

def load_line_numbers():
    # [1, 2, 3, 4]
    line_numbers = []
    with connection.cursor() as cursor:
        cursor.execute("SELECT line_no FROM production_line ORDER BY line_no")
        for row in cursor.fetchall():
            line_numbers.append(row[0])
    return line_numbers


def load_line_workers(line_numbers):
    # {1: [workers of line 1], 2: [...], ...}  (active workers only)
    workers_by_line = {}
    for line_no in line_numbers:
        workers_by_line[line_no] = []

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT w.line_no, e.emp_id, e.name, e.designation, w.worker_type "
            "FROM worker w JOIN employee e ON e.emp_id = w.emp_id "
            "WHERE e.status = 'Active' AND w.line_no IS NOT NULL "
            "ORDER BY w.line_no, e.emp_id"
        )
        for row in cursor.fetchall():
            line_no = row[0]
            if line_no in workers_by_line:
                workers_by_line[line_no].append({
                    "id": row[1],
                    "name": row[2],
                    "designation": row[3],
                    "worker_type": row[4],
                })
    return workers_by_line


def load_slots(prod_date):
    # All production saved for one date.
    # updates: a list of rows (update_id, line_no, start_hour, end_hour, total_pieces)
    # entries: {update_id: [one dict for each worker]}
    day = prod_date.isoformat()
    updates = []
    entries = {}

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT update_id, line_no, start_hour, end_hour, total_pieces "
            "FROM production_update WHERE prod_date = %s "
            "ORDER BY line_no, start_hour",
            [day],
        )
        updates = cursor.fetchall()

        cursor.execute(
            "SELECT pe.update_id, e.emp_id, e.name, pe.process, pe.pieces "
            "FROM production_entry pe "
            "JOIN employee e ON e.emp_id = pe.emp_id "
            "JOIN production_update pu ON pu.update_id = pe.update_id "
            "WHERE pu.prod_date = %s ORDER BY e.emp_id",
            [day],
        )
        for row in cursor.fetchall():
            update_id = row[0]
            if update_id not in entries:
                entries[update_id] = []
            entries[update_id].append({
                "id": row[1],
                "name": row[2],
                "process": row[3],
                "pieces": row[4],
            })
    return updates, entries


def build_lines(line_numbers, updates, entries):
    # What the page shows: for each line, its day total and its hour rows
    lines = []
    for line_no in line_numbers:
        day_total = 0
        slots = []

        for u in updates:
            if u[1] != line_no:
                continue

            update_id = u[0]
            start_hour = u[2]
            end_hour = u[3]
            total_pieces = u[4]
            day_total = day_total + total_pieces

            workers = []
            for e in entries.get(update_id, []):
                if e["process"] is None or e["process"] == "":
                    process_text = "-"
                else:
                    process_text = e["process"]
                if e["pieces"] is None:
                    pieces_text = "-"
                else:
                    pieces_text = str(e["pieces"])
                workers.append({
                    "id": e["id"],
                    "name": e["name"],
                    "process": process_text,
                    "pieces": pieces_text,
                })

            slots.append({
                "label": hour_text(start_hour) + " - " + hour_text(end_hour),
                "total": total_pieces,
                "workers": workers,
            })

        lines.append({"line_no": line_no, "day_total": day_total, "slots": slots})
    return lines


def make_saved_today(updates, entries):
    # Today's saved entries, so the Add popup can show them again:
    # {line_no: {start_hour: {"total": 1750, "process": {emp_id: "..."}, "pieces": {emp_id: 12}}}}
    saved = {}
    for u in updates:
        update_id = u[0]
        line_no = u[1]
        start_hour = u[2]
        total_pieces = u[4]

        process = {}
        pieces = {}
        for e in entries.get(update_id, []):
            if e["process"] is not None:
                process[e["id"]] = e["process"]
            if e["pieces"] is not None:
                pieces[e["id"]] = e["pieces"]

        if line_no not in saved:
            saved[line_no] = {}
        saved[line_no][start_hour] = {"total": total_pieces, "process": process, "pieces": pieces}
    return saved


def page_context(att_date):
    # what both pages (supervisor and authority) need
    line_numbers = load_line_numbers()
    updates, entries = load_slots(att_date)
    return {
        "att_date": att_date.isoformat(),
        "today": date.today().isoformat(),
        "lines": build_lines(line_numbers, updates, entries),
    }


def supervisor_context(att_date):
    # the page context plus what the Add Production popup needs
    context = page_context(att_date)

    line_numbers = load_line_numbers()
    today_updates, today_entries = load_slots(date.today())

    context["line_numbers"] = line_numbers
    context["workers_by_line"] = load_line_workers(line_numbers)
    context["saved_today"] = make_saved_today(today_updates, today_entries)
    context["process_groups"] = PROCESS_GROUPS
    context["hour_options"] = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]
    return context


# ===============================================================
# Supervisor: the dashboard
# ===============================================================

@never_cache
def productiondashboard(request):
    if not is_supervisor(request):
        return redirect("home")

    att_date = pick_date(request.GET.get("date", ""))
    return render(request, "productiondashboard.html", supervisor_context(att_date))


# ===============================================================
# Supervisor: the Add Production popup is saved here
# ===============================================================

def read_production_form(request, workers_by_line, line_numbers):
    # Reads and checks the popup. Returns (data, raw, error).
    # raw = what was typed (to fill the popup again if something is wrong)
    post = request.POST

    raw = {
        "start_hour": post.get("start_hour", "").strip(),
        "start_ampm": post.get("start_ampm", "").strip(),
        "line_no": post.get("line_no", "").strip(),
        "total": post.get("total_pieces", "").strip(),
        "process": {},
        "pieces": {},
    }
    error = None
    data = {}

    # the date: only today
    if post.get("prod_date", "").strip() != date.today().isoformat():
        error = "Production can only be added for today."

    # start time (hours only); the end time is always one hour later
    start_hour = to_24_hour(raw["start_hour"], raw["start_ampm"])
    if error is None and start_hour is None:
        error = "Choose the start time."
    if start_hour is not None:
        data["start_hour"] = start_hour
        data["end_hour"] = start_hour + 1

    # the line
    line_no = None
    if is_whole_number(raw["line_no"]):
        line_no = int(raw["line_no"])
    if error is None and line_no not in line_numbers:
        error = "Choose a line."
    data["line_no"] = line_no

    # the total production of that hour
    total = None
    if is_whole_number(raw["total"]) and int(raw["total"]) <= 1000000:
        total = int(raw["total"])
    if error is None and total is None:
        error = "Enter the total production as a whole number (0 to 1000000)."
    data["total"] = total

    # each worker of that line: process and pieces (both may stay empty)
    entries = []
    workers = workers_by_line.get(line_no, [])
    for worker in workers:
        worker_id = worker["id"]
        process = post.get("process_" + str(worker_id), "").strip()
        pieces_text = post.get("pieces_" + str(worker_id), "").strip()
        raw["process"][worker_id] = process
        raw["pieces"][worker_id] = pieces_text

        pieces = None
        if pieces_text != "":
            if is_whole_number(pieces_text) and int(pieces_text) <= 100000:
                pieces = int(pieces_text)
            elif error is None:
                error = "Pieces for " + worker["name"] + " must be a whole number (0 to 100000)."

        if process != "" and process not in PROCESSES and error is None:
            error = "Choose a process from the list for " + worker["name"] + "."
        if pieces is not None and process == "" and error is None:
            error = "Choose a process for " + worker["name"] + "."

        if process == "":
            process = None
        entries.append((worker_id, process, pieces))
    data["entries"] = entries

    return data, raw, error


@never_cache
def addproduction(request):
    if not is_supervisor(request):
        return redirect("home")
    if request.method != "POST":
        return redirect("productiondashboard")

    line_numbers = load_line_numbers()
    workers_by_line = load_line_workers(line_numbers)
    data, raw, error = read_production_form(request, workers_by_line, line_numbers)

    replaced = False
    if error is None:
        try:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    # is there already an entry for this line, this date and these hours?
                    cursor.execute(
                        "SELECT update_id FROM production_update "
                        "WHERE line_no = %s AND prod_date = %s AND start_hour = %s AND end_hour = %s",
                        [data["line_no"], date.today().isoformat(), data["start_hour"], data["end_hour"]],
                    )
                    old = cursor.fetchone()
                    if old is not None:
                        replaced = True
                        # its worker rows are removed with it
                        cursor.execute("DELETE FROM production_update WHERE update_id = %s", [old[0]])

                    cursor.execute(
                        "INSERT INTO production_update "
                        "(line_no, prod_date, start_hour, end_hour, total_pieces, entered_by) "
                        "VALUES (%s, %s, %s, %s, %s, %s)",
                        [data["line_no"], date.today().isoformat(), data["start_hour"],
                         data["end_hour"], data["total"], request.session["staff_id"]],
                    )
                    update_id = cursor.lastrowid

                    for worker_id, process, pieces in data["entries"]:
                        cursor.execute(
                            "INSERT INTO production_entry (update_id, emp_id, process, pieces) "
                            "VALUES (%s, %s, %s, %s)",
                            [update_id, worker_id, process, pieces],
                        )
        except (IntegrityError, DataError):
            error = "The production could not be saved. Please check the numbers."

    if error is None:
        if replaced:
            messages.success(request, "Production updated. The old entry for these hours was replaced.")
        else:
            messages.success(request, "Production saved.")
        return redirect(reverse("productiondashboard") + "?date=" + date.today().isoformat())

    # something went wrong: show the page again with the popup open and what was typed
    context = supervisor_context(date.today())
    context["error"] = error
    context["reopen"] = raw
    return render(request, "productiondashboard.html", context)


# ===============================================================
# Authority: view only
# ===============================================================

@never_cache
def production(request):
    if "authority_mobile" not in request.session:
        return redirect("home")

    att_date = pick_date(request.GET.get("date", ""))
    return render(request, "production.html", page_context(att_date))