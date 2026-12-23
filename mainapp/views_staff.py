from django.shortcuts import render, redirect
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache


@never_cache
def staffdashboard(request):
    if "staff_id" not in request.session:
        return redirect("home")
    return render(request, "staffdashboard.html")
