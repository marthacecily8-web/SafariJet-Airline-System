from django.contrib import messages
from django.contrib.auth import login
from django.shortcuts import redirect, render

from .forms import RegisterForm


def register(request):
    if request.user.is_authenticated:
        return redirect("flights:home")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f"Karibu, {user.first_name}! Your SafariJet account is ready.")
        return redirect(request.GET.get("next") or "flights:home")
    return render(request, "registration/register.html", {"form": form})
