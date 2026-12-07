from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.db.models import Count, Q
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .decorators import admin_required, patient_required
from .forms import ProfileForm, RegistrationForm
from .models import CustomUser
from applications.models import (
    GuaranteeApplication,
    application_timeline,
    missing_requirements,
)


def register_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Your account was created successfully. Please log in.")
            return redirect("login")
        messages.error(request, "Please correct the errors below.")
    else:
        form = RegistrationForm()

    return render(request, "accounts/register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    next_url = request.GET.get("next", "")

    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Welcome back, {user.first_name or user.username}.")
            # Only follow "next" links to this site, and never drop from HTTPS to HTTP.
            safe_next = url_has_allowed_host_and_scheme(
                next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            )
            if next_url and safe_next:
                return redirect(next_url)
            return redirect("dashboard")
        messages.error(request, "Invalid username or password. Please try again.")
    else:
        form = AuthenticationForm()
        if next_url:
            messages.error(request, "Please log in to open that page.")

    return render(request, "accounts/login.html", {"form": form})


@require_POST
def logout_view(request):
    logout(request)
    messages.success(request, "You have been logged out.")
    return redirect("login")


@login_required
def dashboard_view(request):
    """Send each user to the dashboard that fits their role."""
    if request.user.role == CustomUser.Role.ADMIN:
        return redirect("admin_dashboard")
    return redirect("patient_dashboard")


@patient_required
def patient_dashboard_view(request):
    applications = list(
        GuaranteeApplication.objects.filter(user=request.user).prefetch_related(
            "documents", "quotations"
        )
    )
    Status = GuaranteeApplication.Status
    counts = {status: 0 for status in Status.values}
    for application in applications:
        counts[application.status] += 1

    today = timezone.localdate()
    # Drafts that still need documents or quotations before they can be submitted.
    drafts = []
    for application in applications:
        if application.status == Status.DRAFT:
            application.missing = missing_requirements(application)
            drafts.append(application)
    # Applications waiting for a decision, with how long they have waited.
    pending = []
    for application in applications:
        if application.status in (Status.SUBMITTED, Status.UNDER_REVIEW):
            application.timeline = application_timeline(application, today)
            pending.append(application)
    pending.sort(key=lambda application: application.timeline["days_left"])
    rejected_documents = [
        document
        for application in applications
        for document in application.documents.all()
        if document.review_status == document.ReviewStatus.REJECTED
    ]

    context = {
        "total": len(applications),
        "draft_count": counts[Status.DRAFT],
        "pending_count": counts[Status.SUBMITTED] + counts[Status.UNDER_REVIEW],
        "approved_count": counts[Status.APPROVED],
        "rejected_count": counts[Status.REJECTED],
        "drafts": drafts,
        "pending": pending,
        "rejected_documents": rejected_documents,
        # Applications are ordered newest first by default; show the latest changes.
        "recent": sorted(applications, key=lambda application: application.updated_at, reverse=True)[:5],
    }
    return render(request, "accounts/patient_dashboard.html", context)


@admin_required
def admin_dashboard_view(request):
    # One query for all three totals instead of three separate counts.
    totals = CustomUser.objects.aggregate(
        total_users=Count("pk"),
        total_patients=Count("pk", filter=Q(role=CustomUser.Role.PATIENT)),
        total_admins=Count("pk", filter=Q(role=CustomUser.Role.ADMIN)),
    )
    context = {
        **totals,
        "recent_users": CustomUser.objects.order_by("-date_joined")[:10],
    }
    return render(request, "accounts/admin_dashboard.html", context)


@login_required
def profile_view(request):
    # Always uses request.user, so people can only view and edit their own profile.
    if request.method == "POST":
        form = ProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile was updated successfully.")
            return redirect("profile")
        messages.error(request, "Please correct the errors below.")
    else:
        form = ProfileForm(instance=request.user)

    return render(request, "accounts/profile.html", {"form": form})