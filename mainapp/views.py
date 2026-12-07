from django.shortcuts import render, redirect
from django.db import connection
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
    return render(request, "authoritydashboard.html")


def logout_view(request):
    request.session.flush()
    return redirect("home")