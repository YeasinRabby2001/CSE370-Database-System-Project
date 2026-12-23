from datetime import date

from django.db import connection
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache

from .views_finance import load_books, sum_of


@never_cache
def authoritydashboard(request):
    if "authority_mobile" not in request.session:
        return redirect("home")

    with connection.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM employee")
        total_employees = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM staff")
        staff_count = cursor.fetchone()[0]

        cursor.execute("SELECT department, COUNT(*) FROM employee GROUP BY department")
        dept_rows = cursor.fetchall()

        # how many people have an attendance record today
        cursor.execute("SELECT COUNT(*) FROM attendance WHERE att_date = %s", [date.today().isoformat()])
        present_today = cursor.fetchone()[0]

        # finance requests that are still waiting for decisions
        cursor.execute("SELECT COUNT(*) FROM finance_request WHERE status = 'Pending'")
        pending_count = cursor.fetchone()[0]

    worker_count = total_employees - staff_count

    #count employees in each department
    counts = {}
    for row in dept_rows:
        dept_name = row[0]
        how_many = row[1]
        dept_name = dept_name.strip().title()
        if dept_name in counts:
            counts[dept_name] = counts[dept_name] + how_many
        else:
            counts[dept_name] = how_many

    #the list of departments to show
    names = ["Sewing", "Cutting", "Finishing", "Quality", "Admin", "Finance"]
    for dept_name in counts:
        if dept_name not in names:
            names.append(dept_name)

    # find biggest department
    biggest = 0
    for number in counts.values():
        if number > biggest:
            biggest = number

    # make one bar for each department
    dept_bars = []
    for name in names:
        if name in counts:
            n = counts[name]
        else:
            n = 0

        if biggest > 0:
            percent = n * 100 // biggest
        else:
            percent = 0

        bar = {"name": name, "count": n, "percent": percent}
        dept_bars.append(bar)

    # production lines (0 for now)
    production_lines = []
    for i in range(1, 5):
        line = {"name": "Line " + str(i), "qty": 0, "percent": 0}
        production_lines.append(line)

    context = {
        "total_income": sum_of(load_books("Income")),
        "total_expense": sum_of(load_books("Expense")),
        "total_assets": sum_of(load_books("Assets")),
        "pending_count": pending_count,
        "present_today": present_today,
        "absent_today": total_employees - present_today,
        "total_employees": total_employees,
        "staff_count": staff_count,
        "worker_count": worker_count,
        "dept_bars": dept_bars,
        "production_lines": production_lines,
    }
    return render(request, "authoritydashboard.html", context)