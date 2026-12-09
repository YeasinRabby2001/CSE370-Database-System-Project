import re
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db import connection, transaction, IntegrityError, DataError
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache


@never_cache
def index(request):
    request.session.flush()
    return render(request, "index.html")


@never_cache
def login_view(request):
    error = None
    if request.method == "GET":
        request.session.flush()
    if request.method == "POST":
        mobile = request.POST.get("mobile", "").strip()
        password = request.POST.get("password", "")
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
        error = "Wrong mobile number or password."
    return render(request, "login.html", {"error": error})


@never_cache
def authoritydashboard(request):
    if "authority_mobile" not in request.session:
        return redirect("home")

    with connection.cursor() as cursor:
        # total employees = every row in the employee table
        cursor.execute("SELECT COUNT(*) FROM employee")
        total_employees = cursor.fetchone()[0]

        # staff = rows in the staff table; workers = everyone else
        cursor.execute("SELECT COUNT(*) FROM staff")
        staff_count = cursor.fetchone()[0]

        # how many employees in each department
        cursor.execute("SELECT department, COUNT(*) FROM employee GROUP BY department")
        dept_rows = cursor.fetchall()

    worker_count = total_employees - staff_count

    # normalise names (admin / Admin -> Admin) and add up the counts
    counts = {}
    for dept, n in dept_rows:
        key = dept.strip().title()
        counts[key] = counts.get(key, 0) + n

    # always show these departments (0 if nobody), then any other department found
    names = ["Sewing", "Cutting", "Finishing", "Quality", "Admin", "Finance"]
    for key in counts:
        if key not in names:
            names.append(key)

    biggest = max(counts.values()) if counts else 0
    dept_bars = []
    for name in names:
        n = counts.get(name, 0)
        percent = int(n * 100 / biggest) if biggest else 0
        dept_bars.append({"name": name, "count": n, "percent": percent})

    context = {
        # finance, attendance and production tables are not built yet -> 0
        "total_income": 0,
        "total_expense": 0,
        "total_assets": 0,
        "pending_count": 0,
        "present_today": 0,
        "absent_today": 0,
        "total_employees": total_employees,
        "staff_count": staff_count,
        "worker_count": worker_count,
        "dept_bars": dept_bars,
        "production_lines": [{"name": "Line %d" % i, "qty": 0, "percent": 0} for i in range(1, 5)],
    }
    return render(request, "authoritydashboard.html", context)


def load_employees():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT e.emp_id, e.name, e.mobile, e.department, e.designation,
                   e.salary, e.status, e.joining_date,
                   CASE WHEN s.emp_id IS NOT NULL THEN 'Staff' ELSE 'Worker' END,
                   e.can_signup
            FROM employee e
            LEFT JOIN staff s ON s.emp_id = e.emp_id
            ORDER BY e.emp_id
            """
        )
        return cursor.fetchall()


@never_cache
def employees(request):
    if "authority_mobile" not in request.session:
        return redirect("home")
    return render(request, "employees.html", {"employees": load_employees()})


@never_cache
def addemployee(request):
    if "authority_mobile" not in request.session:
        return redirect("home")
    if request.method != "POST":
        return redirect("employees")

    fields = ["name", "nid", "mobile", "joining_date", "department",
              "designation", "salary", "can_signup"]
    form = {f: request.POST.get(f, "").strip() for f in fields}

    error = None
    salary = None
    if not all(form.values()):
        error = "Please fill in every field."
    elif not re.fullmatch(r"01[0-9]{9}", form["mobile"]):
        error = "Mobile number must be exactly 11 digits and start with 01."
    elif not re.fullmatch(r"[0-9]{10}|[0-9]{13}|[0-9]{17}", form["nid"]):
        error = "NID must be 10, 13 or 17 digits."
    elif form["can_signup"] not in ("Yes", "No"):
        error = "Allowed to sign up must be Yes or No."
    else:
        try:
            salary = Decimal(form["salary"])
            if salary < 0:
                raise InvalidOperation
        except InvalidOperation:
            error = "Salary must be a number that is not negative."

    if error is None:
        try:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "INSERT INTO employee (nid, name, mobile, joining_date, salary, department, designation, can_signup) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                        [form["nid"], form["name"], form["mobile"], form["joining_date"],
                         salary, form["department"], form["designation"], form["can_signup"]],
                    )
                    emp_id = cursor.lastrowid
                    cursor.execute("INSERT INTO staff (emp_id) VALUES (%s)", [emp_id])
                    cursor.execute(
                        "INSERT INTO staff_change (emp_id, changed_by, operation, new_salary, new_dept, new_designation) "
                        "VALUES (%s, %s, 'Add', %s, %s, %s)",
                        [emp_id, request.session["designation"], salary,
                         form["department"], form["designation"]],
                    )
            messages.success(request, "Employee added.")
            return redirect("employees")
        except IntegrityError:
            error = "An employee with that mobile number or NID already exists."
        except DataError:
            error = "One of the values is not valid. Please check the date and the numbers."

    # something went wrong: show the Employees page again with the pop-up open
    return render(request, "employees.html", {
        "employees": load_employees(), "error": error, "form": form, "show_modal": True,
    })


@never_cache
def updateemployee(request, emp_id):
    if "authority_mobile" not in request.session:
        return redirect("home")
    if request.method != "POST":
        return redirect("employees")

    fields = ["name", "designation", "department", "salary"]
    form = {f: request.POST.get(f, "").strip() for f in fields}
    form["emp_id"] = emp_id

    error = None
    salary = None
    if not all(form[f] for f in fields):
        error = "Please fill in every field."
    else:
        try:
            salary = Decimal(form["salary"])
            if salary < 0:
                raise InvalidOperation
        except InvalidOperation:
            error = "Salary must be a number that is not negative."

    if error is None:
        try:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT name, designation, department, salary FROM employee WHERE emp_id = %s",
                        [emp_id],
                    )
                    old = cursor.fetchone()
                    if old is None:
                        messages.error(request, "That employee no longer exists.")
                        return redirect("employees")

                    new = (form["name"], form["designation"], form["department"], salary)
                    if tuple(old) == new:
                        messages.success(request, "No changes were made.")
                        return redirect("employees")

                    # the new values replace the old ones in the employee table
                    cursor.execute(
                        "UPDATE employee SET name = %s, designation = %s, department = %s, salary = %s "
                        "WHERE emp_id = %s",
                        list(new) + [emp_id],
                    )
                    # the old values are kept in the staff_change log (only staff have a history)
                    cursor.execute("SELECT 1 FROM staff WHERE emp_id = %s", [emp_id])
                    if cursor.fetchone():
                        cursor.execute(
                            "INSERT INTO staff_change (emp_id, changed_by, operation, "
                            "old_salary, new_salary, old_dept, new_dept, old_designation, new_designation) "
                            "VALUES (%s, %s, 'Edit', %s, %s, %s, %s, %s, %s)",
                            [emp_id, request.session["designation"],
                             old[3], salary, old[2], form["department"], old[1], form["designation"]],
                        )
            messages.success(request, "Employee " + form["name"] + " updated.")
            return redirect("employees")
        except DataError:
            error = "One of the values is not valid. Please check the numbers."

    # something went wrong: show the Employees page again with the update pop-up open
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT name, designation, department, salary FROM employee WHERE emp_id = %s",
            [emp_id],
        )
        current = cursor.fetchone()
    return render(request, "employees.html", {
        "employees": load_employees(), "update_error": error,
        "uform": form, "ucur": current, "show_update": True,
    })


@never_cache
def deleteemployee(request, emp_id):
    if "authority_mobile" not in request.session:
        return redirect("home")
    if request.method != "POST":
        return redirect("employees")

    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT name, salary, department, designation FROM employee WHERE emp_id = %s",
                [emp_id],
            )
            row = cursor.fetchone()
            if row is None:
                messages.error(request, "That employee no longer exists.")
                return redirect("employees")
            # write the log first, then remove the employee (staff row goes with it)
            cursor.execute(
                "INSERT INTO staff_change (emp_id, changed_by, operation, old_salary, old_dept, old_designation) "
                "VALUES (%s, %s, 'Delete', %s, %s, %s)",
                [emp_id, request.session["designation"], row[1], row[2], row[3]],
            )
            cursor.execute("DELETE FROM employee WHERE emp_id = %s", [emp_id])
    messages.success(request, "Employee " + row[0] + " deleted.")
    return redirect("employees")


def logout_view(request):
    request.session.flush()
    return redirect("home")