import re
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db import connection, transaction, IntegrityError, DataError
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache


def load_employees():
    # Every employee. A person is either Staff (a row in the staff table)
    # or a Worker (a row in the worker table).
    # Columns: 0 id, 1 name, 2 mobile, 3 department, 4 designation, 5 salary,
    #          6 status, 7 joining date, 8 type, 9 can sign up,
    #          10 worker type, 11 line no
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT e.emp_id, e.name, e.mobile, e.department, e.designation,
                   e.salary, e.status, e.joining_date,
                   CASE WHEN s.emp_id IS NOT NULL THEN 'Staff'
                        WHEN w.emp_id IS NOT NULL THEN 'Worker'
                        ELSE 'Unknown' END,
                   e.can_signup, w.worker_type, w.line_no
            FROM employee e
            LEFT JOIN staff s ON s.emp_id = e.emp_id
            LEFT JOIN worker w ON w.emp_id = e.emp_id
            ORDER BY e.emp_id
            """
        )
        return cursor.fetchall()


def employee_lists():
    # split everybody into two lists: the staffs and the workers
    staffs = []
    workers = []
    for row in load_employees():
        if row[8] == "Worker":
            workers.append(row)
        else:
            staffs.append(row)
    return {"staffs": staffs, "workers": workers}


@never_cache
def employees(request):
    if "authority_mobile" not in request.session:
        return redirect("home")
    return render(request, "employees.html", employee_lists())


@never_cache
def addemployee(request):
    if "authority_mobile" not in request.session:
        return redirect("home")
    if request.method != "POST":
        return redirect("employees")

    # read the form
    fields = ["name", "nid", "mobile", "joining_date", "department",
              "designation", "salary", "can_signup", "emp_type",
              "worker_type", "line_no"]
    form = {}
    for f in fields:
        value = request.POST.get(f, "")
        value = value.strip()
        form[f] = value

    # no type chosen means Staff
    if form["emp_type"] == "":
        form["emp_type"] = "Staff"

    # a worker never logs in, so a worker can never sign up
    if form["emp_type"] == "Worker":
        form["can_signup"] = "No"

    # these fields must always be filled
    must_fill = ["name", "nid", "mobile", "joining_date", "department",
                 "designation", "salary", "can_signup"]
    some_empty = False
    for f in must_fill:
        if form[f] == "":
            some_empty = True

    # check the values
    error = None
    salary = None
    line_no = None
    if some_empty:
        error = "Please fill in every field."
    elif not re.fullmatch(r"01[0-9]{9}", form["mobile"]):
        error = "Mobile number must be exactly 11 digits and start with 01."
    elif not re.fullmatch(r"[0-9]{10}|[0-9]{13}|[0-9]{17}", form["nid"]):
        error = "NID must be 10, 13 or 17 digits."
    elif form["can_signup"] not in ("Yes", "No"):
        error = "Allowed to sign up must be Yes or No."
    elif form["emp_type"] not in ("Staff", "Worker"):
        error = "Type must be Staff or Worker."
    elif form["emp_type"] == "Worker" and form["worker_type"] == "":
        error = "Please write the worker type."
    elif form["emp_type"] == "Worker" and len(form["worker_type"]) > 30:
        error = "Worker type can have 30 characters at most."
    elif form["emp_type"] == "Worker" and form["line_no"] != "" and not re.fullmatch(r"[0-9]{1,5}", form["line_no"]):
        error = "Line no must be a whole number."
    else:
        try:
            salary = Decimal(form["salary"])
            if salary < 0:
                raise InvalidOperation
        except InvalidOperation:
            error = "Salary must be a number that is not negative."

    if error is None and form["line_no"] != "":
        line_no = int(form["line_no"])

    # save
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

                    if form["emp_type"] == "Staff":
                        # a staff member: a row in staff, and the change is logged
                        cursor.execute("INSERT INTO staff (emp_id) VALUES (%s)", [emp_id])
                        cursor.execute(
                            "INSERT INTO staff_change (emp_id, changed_by, operation, new_salary, new_dept, new_designation) "
                            "VALUES (%s, %s, 'Add', %s, %s, %s)",
                            [emp_id, request.session["designation"], salary,
                             form["department"], form["designation"]],
                        )
                    else:
                        # a worker: a row in worker
                        cursor.execute(
                            "INSERT INTO worker (emp_id, worker_type, line_no) VALUES (%s, %s, %s)",
                            [emp_id, form["worker_type"], line_no],
                        )
            messages.success(request, "Employee added.")
            return redirect("employees")
        except IntegrityError:
            error = "An employee with that mobile number or NID already exists."
        except DataError:
            error = "One of the values is not valid. Please check the date and the numbers."

    # something went wrong: show the Employees page again with the pop-up open
    context = employee_lists()
    context["error"] = error
    context["form"] = form
    context["show_modal"] = True
    return render(request, "employees.html", context)


@never_cache
def updateemployee(request, emp_id):
    if "authority_mobile" not in request.session:
        return redirect("home")
    if request.method != "POST":
        return redirect("employees")

    fields = ["name", "designation", "department", "salary"]
    form = {}
    for f in fields:
        value = request.POST.get(f, "")
        value = value.strip()
        form[f] = value
    form["emp_id"] = emp_id

    some_empty = False
    for f in fields:
        if form[f] == "":
            some_empty = True

    error = None
    salary = None
    if some_empty:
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

                    # nothing changed?
                    new = (form["name"], form["designation"], form["department"], salary)
                    if tuple(old) == new:
                        messages.success(request, "No changes were made.")
                        return redirect("employees")

                    cursor.execute(
                        "UPDATE employee SET name = %s, designation = %s, department = %s, salary = %s "
                        "WHERE emp_id = %s",
                        [form["name"], form["designation"], form["department"], salary, emp_id],
                    )

                    # only a staff member's change goes to the staff_change log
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

    # show the Employees page again with the update pop-up open
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT name, designation, department, salary FROM employee WHERE emp_id = %s",
            [emp_id],
        )
        current = cursor.fetchone()
    context = employee_lists()
    context["update_error"] = error
    context["uform"] = form
    context["ucur"] = current
    context["show_update"] = True
    return render(request, "employees.html", context)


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

            # only a staff member's delete goes to the staff_change log
            cursor.execute("SELECT 1 FROM staff WHERE emp_id = %s", [emp_id])
            if cursor.fetchone():
                cursor.execute(
                    "INSERT INTO staff_change (emp_id, changed_by, operation, old_salary, old_dept, old_designation) "
                    "VALUES (%s, %s, 'Delete', %s, %s, %s)",
                    [emp_id, request.session["designation"], row[1], row[2], row[3]],
                )

            # the staff or worker row is removed with the employee (ON DELETE CASCADE)
            cursor.execute("DELETE FROM employee WHERE emp_id = %s", [emp_id])
    messages.success(request, "Employee " + row[0] + " deleted.")
    return redirect("employees")