from django.db import connection
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache

from .views_attendance import is_timekeeper_designation, record_own_attendance
from .views_production import is_supervisor_person


@never_cache
def index(request):
    request.session.flush()
    context = {}

    # a failed login: reopen the login popup with an error
    if request.GET.get("login") == "failed":
        context["error"] = "Wrong mobile number or password."
        context["show_login"] = True

    # the result of a signup: reopen the signup popup with a message
    signup_messages = {
        "ok": "Congratulation! From now on you are an user of HFL",
        "exists": "This user already has an account.",
        "notfound": "You are not an employee of the Garment. Do not ever try to sign up again, otherwise your number and NID will be exposed to the police.",
        "notallowed": "You are not eligible to get access. Get permission from the authority first.",
        "empty": "Please fill in every field.",
        "mismatch": "The two passwords do not match.",
        "short": "Password must be at least 6 characters.",
    }
    code = request.GET.get("signup")
    if code in signup_messages:
        context["signup_message"] = signup_messages[code]
        context["signup_ok"] = (code == "ok")
        context["show_signup"] = True

    return render(request, "index.html", context)


@never_cache
def login_view(request):
    # opening /login/ directly (GET): log out and go to the home page
    if request.method != "POST":
        request.session.flush()
        return redirect("home")

    mobile = request.POST.get("mobile", "").strip()
    password = request.POST.get("password", "")

    # first check: is this an authority?
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT designation, name, mobile, password FROM authority WHERE mobile = %s",
            [mobile],
        )
        row = cursor.fetchone()

    if row and row[3] == password:
        request.session["authority_mobile"] = row[2]
        request.session["name"] = row[1]
        request.session["designation"] = row[0]
        return redirect("authoritydashboard")

    # second check: is this a staff member who has signed up?
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT emp_id, name, department, designation, status FROM employee "
            "WHERE mobile = %s AND password = %s",
            [mobile, password],
        )
        emp = cursor.fetchone()

    if emp is not None and emp[4] == "Active":
        request.session["staff_id"] = emp[0]
        request.session["name"] = emp[1]
        request.session["department"] = emp[2]
        request.session["designation"] = emp[3]

        # a Timekeeper: his own in time is saved by itself, then his own dashboard
        if is_timekeeper_designation(emp[3]):
            record_own_attendance(emp[0])
            return redirect("timekeeperdashboard")

        # a Production Supervisor: his own production dashboard
        if is_supervisor_person(emp[2], emp[3]):
            return redirect("productiondashboard")

        # Finance and Admin staff share one dashboard
        department = emp[2].strip().title()
        if department == "Finance" or department == "Admin":
            return redirect("financeadmindashboard")
        return redirect("staffdashboard")

    # wrong login: go back to the home page, which reopens the popup with the error
    return redirect("/?login=failed")


@never_cache
def signup_view(request):
    if request.method != "POST":
        return redirect("home")

    mobile = request.POST.get("mobile", "").strip()
    nid = request.POST.get("nid", "").strip()
    password = request.POST.get("password", "")
    confirm = request.POST.get("confirm", "")

    code = "ok"
    if mobile == "" or nid == "" or password == "" or confirm == "":
        code = "empty"
    elif password != confirm:
        code = "mismatch"
    elif len(password) < 6:
        code = "short"
    else:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT emp_id, password, can_signup FROM employee WHERE mobile = %s AND nid = %s",
                [mobile, nid],
            )
            row = cursor.fetchone()

            if row is None:
                code = "notfound"
            elif row[2] != "Yes":
                code = "notallowed"
            elif row[1] is not None:
                code = "exists"
            else:
                cursor.execute(
                    "UPDATE employee SET password = %s WHERE emp_id = %s",
                    [password, row[0]],
                )

    return redirect("/?signup=" + code)


def logout_view(request):
    request.session.flush()
    return redirect("home")