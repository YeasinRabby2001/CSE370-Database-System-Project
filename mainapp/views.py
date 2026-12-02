from django.shortcuts import render, redirect
from .models import Authority


# Create your views here.

def index(request):
    return render(request, 'index.html')

def login_view(request):
    error = None
    if request.method == "POST":
        mobile = request.POST.get("mobile", "").strip()
        password = request.POST.get("password", "")
        authority = Authority.objects.filter(mobile=mobile).first()
        if authority and authority.password == password:
            request.session["authority_mobile"] = authority.mobile
            request.session["name"] = authority.name
            request.session["designation"] = authority.designation
            return redirect("authoritydashboard")
        error = "Wrong mobile number or password."
    return render(request, "login.html", {"error": error})


def authoritydashboard(request):
    if "authority_mobile" not in request.session:
        return redirect("login")
    return render(request, "authoritydashboard.html")


def logout_view(request):
    request.session.flush()
    return redirect("login")
