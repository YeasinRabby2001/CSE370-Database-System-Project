from datetime import datetime
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db import connection, transaction, DataError
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache


# ===============================================================
# Small helper functions used by the views below
# ===============================================================

def can_manage_finance(request):
    # True only for a logged-in, active employee of the Finance or Admin department
    if "staff_id" not in request.session:
        return False

    # "with ... as cursor" opens the database connection and closes it for us at the end
    with connection.cursor() as cursor:
        # %s is a blank. Python fills it with the value from the list after the SQL
        cursor.execute(
            "SELECT department, status FROM employee WHERE emp_id = %s",
            [request.session["staff_id"]],
        )
        row = cursor.fetchone()

    if row is None:
        return False

    department = row[0]
    status = row[1]

    if status != "Active":
        return False

    department = department.strip().title()
    if department == "Finance" or department == "Admin":
        return True
    return False


def load_books(type_name):
    # All records of one type that count right now (in_books = 1).
    # Each row is: id, description, amount, record date, attachment, added by
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT f.fin_id, f.description, f.amount, f.record_date, f.attachment, e.name
            FROM finance f
            LEFT JOIN employee e ON e.emp_id = f.created_by
            WHERE f.in_books = 1 AND f.type = %s
            ORDER BY f.record_date DESC, f.fin_id DESC
            """,
            [type_name],
        )
        return cursor.fetchall()


def sum_of(rows):
    # Add up the amount of every record. The amount is the 3rd value, so index 2
    total = 0
    for row in rows:
        total = total + row[2]
    return total


# ===============================================================
# Finance / Admin staff: the dashboard and the Add request
# ===============================================================

def load_finance_page(request):
    # Everything the finance dashboard needs, packed in one dictionary
    staff_id = request.session["staff_id"]

    with connection.cursor() as cursor:
        # The logged-in person's own records, each with its latest request.
        # The first 7 columns come from the finance table (the saved record),
        # the last 8 come from the latest finance_request of that record.
        cursor.execute(
            """
            SELECT f.fin_id, f.type, f.description, f.amount, f.record_date, f.attachment, f.status,
                   r.req_id, r.operation, r.type, r.description, r.amount, r.record_date,
                   r.attachment, r.request_date
            FROM finance f
            LEFT JOIN finance_request r
                   ON r.req_id = (SELECT MAX(req_id) FROM finance_request WHERE fin_id = f.fin_id)
            WHERE f.created_by = %s
            ORDER BY f.fin_id DESC
            """,
            [staff_id],
        )
        rows = cursor.fetchall()

        requests_list = []
        for row in rows:
            # the saved record
            fin_id = row[0]
            saved_type = row[1]
            saved_description = row[2]
            saved_amount = row[3]
            saved_date = row[4]
            saved_attachment = row[5]
            status = row[6]

            # its latest request
            req_id = row[7]
            operation = row[8]
            new_type = row[9]
            new_description = row[10]
            new_amount = row[11]
            new_date = row[12]
            new_attachment = row[13]
            requested_on = row[14]

            # normally show the saved record. A waiting Edit shows the NEW values
            if status == "Pending" and operation == "Edit":
                show_type = new_type
                show_description = new_description
                show_amount = new_amount
                show_date = new_date
                show_attachment = new_attachment
            else:
                show_type = saved_type
                show_description = saved_description
                show_amount = saved_amount
                show_date = saved_date
                show_attachment = saved_attachment

            # which authorities have not decided yet (Pending),
            # or which authorities said no (Rejected)
            pending_by = []
            rejected_by = []

            if req_id is not None and status == "Pending":
                cursor.execute(
                    "SELECT authority FROM request_approval "
                    "WHERE req_id = %s AND decision = 'Pending' ORDER BY authority",
                    [req_id],
                )
                for a in cursor.fetchall():
                    pending_by.append(a[0])

            if req_id is not None and status == "Rejected":
                cursor.execute(
                    "SELECT authority FROM request_approval "
                    "WHERE req_id = %s AND decision = 'Rejected' ORDER BY authority",
                    [req_id],
                )
                for a in cursor.fetchall():
                    rejected_by.append(a[0])

            # one row of the Requests table
            item = {
                "fin_id": fin_id,
                "operation": operation,
                "type": show_type,
                "description": show_description,
                "amount": show_amount,
                "record_date": show_date,
                "attachment": show_attachment,
                "requested_on": requested_on,
                "submitted_by": request.session["name"],
                "status": status,
                "show_buttons": (status == "Accepted"),
                "pending_by": pending_by,
                "rejected_by": rejected_by,
            }
            requests_list.append(item)

    context = {
        "requests": requests_list,
        "incomes": load_books("Income"),
        "expenses": load_books("Expense"),
        "assets": load_books("Assets"),
    }
    return context


@never_cache
def financeadmindashboard(request):
    if not can_manage_finance(request):
        return redirect("home")
    return render(request, "financeadmindashboard.html", load_finance_page(request))


@never_cache
def newrequest(request):
    if not can_manage_finance(request):
        return redirect("home")

    # the Add form sends a POST. Anything else goes back to the dashboard
    if request.method != "POST":
        return redirect("financeadmindashboard")

    # read the form
    fields = ["type", "description", "amount", "record_date"]
    form = {}
    for f in fields:
        value = request.POST.get(f, "")
        form[f] = value.strip()

    some_empty = False
    for f in fields:
        if form[f] == "":
            some_empty = True

    # check the values
    error = None
    amount = None
    if some_empty:
        error = "Please fill in every field."
    elif form["type"] not in ("Income", "Expense", "Assets"):
        error = "Type must be Income, Expense or Assets."
    else:
        try:
            amount = Decimal(form["amount"])
            if amount <= 0:
                raise InvalidOperation
        except InvalidOperation:
            error = "Amount must be a number greater than zero."

    # save: the record (Pending), the Add request, and one Pending row for every authority
    if error is None:
        try:
            # atomic = all the saves below happen together, or none of them
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "INSERT INTO finance (created_by, type, description, amount, record_date, status, in_books) "
                        "VALUES (%s, %s, %s, %s, %s, 'Pending', 0)",
                        [request.session["staff_id"], form["type"], form["description"],
                         amount, form["record_date"]],
                    )
                    # lastrowid = the id MySQL just gave to the new row
                    fin_id = cursor.lastrowid

                    cursor.execute(
                        "INSERT INTO finance_request (fin_id, submitted_by, operation, type, description, amount, record_date) "
                        "VALUES (%s, %s, 'Add', %s, %s, %s, %s)",
                        [fin_id, request.session["staff_id"], form["type"], form["description"],
                         amount, form["record_date"]],
                    )
                    req_id = cursor.lastrowid

                    add_approval_rows(cursor, req_id)

            messages.success(request, "Request sent to the authorities.")
            return redirect("financeadmindashboard")
        except DataError:
            error = "One of the values is not valid. Please check the date and the amount."

    # something went wrong: show the dashboard again with the Add popup open
    context = load_finance_page(request)
    context["error"] = error
    context["form"] = form
    context["show_add"] = True
    return render(request, "financeadmindashboard.html", context)


# ===============================================================
# Finance / Admin staff: Edit and Delete requests
# ===============================================================

def check_my_record(cursor, fin_id, staff_id):
    # Returns a problem text, or None when this staff member may change the record
    cursor.execute("SELECT created_by, status FROM finance WHERE fin_id = %s", [fin_id])
    row = cursor.fetchone()

    if row is None:
        return "This record was not found."

    created_by = row[0]
    status = row[1]

    if created_by != staff_id:
        return "You can only change your own records."
    if status != "Accepted":
        return "This record cannot be changed right now."
    return None


def add_approval_rows(cursor, req_id):
    # One Pending row for every authority: each of them has to decide
    cursor.execute("SELECT designation FROM authority")
    authorities = cursor.fetchall()
    for a in authorities:
        designation = a[0]
        cursor.execute(
            "INSERT INTO request_approval (req_id, authority) VALUES (%s, %s)",
            [req_id, designation],
        )


@never_cache
def editrequest(request, fin_id):
    if not can_manage_finance(request):
        return redirect("home")
    if request.method != "POST":
        return redirect("financeadmindashboard")

    # read the form (the type is not here: a record never changes its type)
    fields = ["description", "amount", "record_date"]
    form = {}
    for f in fields:
        value = request.POST.get(f, "")
        form[f] = value.strip()

    some_empty = False
    for f in fields:
        if form[f] == "":
            some_empty = True

    # check the values
    error = None
    amount = None
    if some_empty:
        error = "Please fill in every field."
    else:
        try:
            amount = Decimal(form["amount"])
            if amount <= 0:
                raise InvalidOperation
        except InvalidOperation:
            error = "Amount must be a number greater than zero."

    if error is not None:
        messages.error(request, "Edit not sent. " + error)
        return redirect("financeadmindashboard")

    staff_id = request.session["staff_id"]
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                problem = check_my_record(cursor, fin_id, staff_id)
                if problem is not None:
                    messages.error(request, problem)
                    return redirect("financeadmindashboard")

                # the type is taken from the saved record
                cursor.execute("SELECT type FROM finance WHERE fin_id = %s", [fin_id])
                record_type = cursor.fetchone()[0]

                # the Edit request holds the NEW values
                cursor.execute(
                    "INSERT INTO finance_request (fin_id, submitted_by, operation, type, description, amount, record_date) "
                    "VALUES (%s, %s, 'Edit', %s, %s, %s, %s)",
                    [fin_id, staff_id, record_type, form["description"], amount, form["record_date"]],
                )
                req_id = cursor.lastrowid
                add_approval_rows(cursor, req_id)

                # the record waits. Its old values stay in the books until everybody accepts
                cursor.execute("UPDATE finance SET status = 'Pending' WHERE fin_id = %s", [fin_id])
    except DataError:
        messages.error(request, "Edit not sent. Please check the date and the amount.")
        return redirect("financeadmindashboard")

    messages.success(request, "Edit request sent to the authorities.")
    return redirect("financeadmindashboard")


@never_cache
def deleterequest(request, fin_id):
    if not can_manage_finance(request):
        return redirect("home")
    if request.method != "POST":
        return redirect("financeadmindashboard")

    reason = request.POST.get("reason", "").strip()
    if reason == "":
        messages.error(request, "Delete not sent. Please write the reason.")
        return redirect("financeadmindashboard")

    # the database column holds 255 characters at most
    reason = reason[:255]

    staff_id = request.session["staff_id"]
    with transaction.atomic():
        with connection.cursor() as cursor:
            problem = check_my_record(cursor, fin_id, staff_id)
            if problem is not None:
                messages.error(request, problem)
                return redirect("financeadmindashboard")

            cursor.execute(
                "INSERT INTO finance_request (fin_id, submitted_by, operation, reason) "
                "VALUES (%s, %s, 'Delete', %s)",
                [fin_id, staff_id, reason],
            )
            req_id = cursor.lastrowid
            add_approval_rows(cursor, req_id)

            cursor.execute("UPDATE finance SET status = 'Pending' WHERE fin_id = %s", [fin_id])

    messages.success(request, "Delete request sent to the authorities.")
    return redirect("financeadmindashboard")


# ===============================================================
# Authority: the Finance Requests page (approve or reject)
# ===============================================================

@never_cache
def financerequests(request):
    # only a logged-in authority can open this page
    if "authority_mobile" not in request.session:
        return redirect("home")

    my_designation = request.session["designation"]

    with connection.cursor() as cursor:
        # Every request, newest first.
        # r.* = what the request says, f.* = the record as it is now in the books
        cursor.execute(
            "SELECT r.req_id, r.fin_id, r.operation, r.type, r.description, r.amount, "
            "r.record_date, r.request_date, r.status, r.reason, e.name, "
            "f.type, f.description, f.amount, f.record_date "
            "FROM finance_request r "
            "JOIN finance f ON f.fin_id = r.fin_id "
            "LEFT JOIN employee e ON e.emp_id = r.submitted_by "
            "ORDER BY r.req_id DESC"
        )
        rows = cursor.fetchall()

        # the decision of every authority on every request
        cursor.execute(
            "SELECT req_id, authority, decision FROM request_approval ORDER BY authority"
        )
        approval_rows = cursor.fetchall()

    # Group the decisions by request id, like this:
    # {5: [{"authority": "MD", "decision": "Approved"}, {...}], 6: [...]}
    decisions = {}
    for a in approval_rows:
        req_id = a[0]
        if req_id not in decisions:
            decisions[req_id] = []
        decisions[req_id].append({"authority": a[1], "decision": a[2]})

    requests_list = []
    for row in rows:
        # what the request says
        req_id = row[0]
        fin_id = row[1]
        operation = row[2]
        request_type = row[3]
        request_description = row[4]
        request_amount = row[5]
        request_date = row[6]
        requested_on = row[7]
        status = row[8]
        reason = row[9]
        submitted_by = row[10]

        # the record as it is now in the books
        old_type = row[11]
        old_description = row[12]
        old_amount = row[13]
        old_date = row[14]

        # the decisions on this request, and my own decision
        request_decisions = decisions.get(req_id, [])
        my_decision = ""
        for d in request_decisions:
            if d["authority"] == my_designation:
                my_decision = d["decision"]

        item = {
            "req_id": req_id,
            "fin_id": fin_id,
            "operation": operation,
            "status": status,
            "reason": reason,
            "submitted_by": submitted_by,
            "requested_on": requested_on,
            "approvals": request_decisions,
            "can_decide": (my_decision == "Pending"),
            "is_edit": (operation == "Edit"),
            "old_type": old_type,
            "old_description": old_description,
            "old_amount": old_amount,
            "old_record_date": old_date,
        }

        if operation == "Delete":
            # a Delete request has no new values, so show the record that will be deleted
            item["type"] = old_type
            item["description"] = old_description
            item["amount"] = old_amount
            item["record_date"] = old_date
        else:
            # Add and Edit: show the values the staff member asked for
            item["type"] = request_type
            item["description"] = request_description
            item["amount"] = request_amount
            item["record_date"] = request_date

        requests_list.append(item)

    return render(request, "financerequests.html", {"requests_list": requests_list})


def finish_request(cursor, req_id, fin_id, operation, approved):
    # Called when a request is decided: everybody approved, or somebody rejected.
    # approved = True  -> the request is done, apply it to the finance record
    # approved = False -> the request is refused, the record goes back
    if approved:
        cursor.execute("UPDATE finance_request SET status = 'Approved' WHERE req_id = %s", [req_id])

        if operation == "Add":
            # the new record now counts in the books
            cursor.execute(
                "UPDATE finance SET status = 'Accepted', in_books = 1 WHERE fin_id = %s", [fin_id]
            )

        elif operation == "Edit":
            # copy the new values from the request into the finance record
            cursor.execute(
                "SELECT type, description, amount, record_date, attachment "
                "FROM finance_request WHERE req_id = %s",
                [req_id],
            )
            new = cursor.fetchone()
            new_type = new[0]
            new_description = new[1]
            new_amount = new[2]
            new_date = new[3]
            new_attachment = new[4]

            # COALESCE keeps the old attachment when the request has none
            cursor.execute(
                "UPDATE finance SET type = %s, description = %s, amount = %s, record_date = %s, "
                "attachment = COALESCE(%s, attachment), status = 'Accepted', in_books = 1 "
                "WHERE fin_id = %s",
                [new_type, new_description, new_amount, new_date, new_attachment, fin_id],
            )

        else:
            # Delete: the record leaves the books. The row stays in the table as "Deleted"
            cursor.execute(
                "UPDATE finance SET status = 'Deleted', in_books = 0 WHERE fin_id = %s", [fin_id]
            )

    else:
        cursor.execute("UPDATE finance_request SET status = 'Rejected' WHERE req_id = %s", [req_id])

        if operation == "Add":
            # the new record was never accepted
            cursor.execute(
                "UPDATE finance SET status = 'Rejected', in_books = 0 WHERE fin_id = %s", [fin_id]
            )
        else:
            # a rejected Edit or Delete: the record goes back to Accepted with its old values
            cursor.execute(
                "UPDATE finance SET status = 'Accepted', in_books = 1 WHERE fin_id = %s", [fin_id]
            )


def decidefinancerequest(request, req_id):
    if "authority_mobile" not in request.session:
        return redirect("home")

    # the Approve and Reject buttons send a POST. Anything else goes back to the list
    if request.method != "POST":
        return redirect("financerequests")

    my_designation = request.session["designation"]
    decision = request.POST.get("decision", "")

    if decision != "Approved" and decision != "Rejected":
        messages.error(request, "Please press Approve or Reject.")
        return redirect("financerequests")

    with transaction.atomic():
        with connection.cursor() as cursor:
            # can this authority still decide on this request?
            cursor.execute(
                "SELECT 1 FROM request_approval "
                "WHERE req_id = %s AND authority = %s AND decision = 'Pending'",
                [req_id, my_designation],
            )
            if cursor.fetchone() is None:
                messages.error(request, "You have already decided on this request.")
                return redirect("financerequests")

            # save my decision
            cursor.execute(
                "UPDATE request_approval SET decision = %s, decision_date = %s "
                "WHERE req_id = %s AND authority = %s",
                [decision, datetime.now(), req_id, my_designation],
            )

            # is the whole request decided now?
            cursor.execute(
                "SELECT fin_id, operation, status FROM finance_request WHERE req_id = %s", [req_id]
            )
            req = cursor.fetchone()
            fin_id = req[0]
            operation = req[1]
            request_status = req[2]

            # only a request that is still Pending can be finished
            if request_status == "Pending":
                cursor.execute(
                    "SELECT decision FROM request_approval WHERE req_id = %s", [req_id]
                )
                all_decisions = cursor.fetchall()

                somebody_rejected = False
                everybody_approved = True
                for d in all_decisions:
                    if d[0] == "Rejected":
                        somebody_rejected = True
                    if d[0] != "Approved":
                        everybody_approved = False

                if somebody_rejected:
                    finish_request(cursor, req_id, fin_id, operation, False)
                elif everybody_approved:
                    finish_request(cursor, req_id, fin_id, operation, True)

    if decision == "Approved":
        messages.success(request, "Request approved.")
    else:
        messages.success(request, "Request rejected.")
    return redirect("financerequests")


# ===============================================================
# Authority: the Finance Records page
# ===============================================================

@never_cache
def financerecords(request):
    # only a logged-in authority can open this page
    if "authority_mobile" not in request.session:
        return redirect("home")

    incomes = load_books("Income")
    expenses = load_books("Expense")
    assets = load_books("Assets")

    context = {
        "incomes": incomes,
        "expenses": expenses,
        "assets": assets,
        "total_income": sum_of(incomes),
        "total_expense": sum_of(expenses),
        "total_assets": sum_of(assets),
    }
    return render(request, "financerecords.html", context)