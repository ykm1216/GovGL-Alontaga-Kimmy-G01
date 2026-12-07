import uuid
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.db import models
from django.utils import timezone


def _random_upload_path(folder, filename):
    """Store uploads under a random name so personal details in the original
    filename are never part of the storage path."""
    extension = Path(filename).suffix.lower()
    return f"{folder}/{timezone.now():%Y/%m}/{uuid.uuid4().hex}{extension}"


def document_upload_path(instance, filename):
    return _random_upload_path("applications", filename)


def quotation_upload_path(instance, filename):
    return _random_upload_path("quotations", filename)


class GuaranteeApplication(models.Model):
    class Program(models.TextChoices):
        PCSO = "PCSO", "PCSO Medical Assistance Program"
        DSWD = "DSWD", "DSWD Assistance to Individuals in Crisis Situations"
        DOH = "DOH", "DOH Medical Assistance"
        SENATE = "SENATE", "Senate Guarantee Letter"
        OP = "OP", "Office for Facilitation of Presidential Assistance"

    class AssistanceType(models.TextChoices):
        CHEMOTHERAPY = "CHEMOTHERAPY", "Chemotherapy drugs and immunotherapy"
        RADIATION = "RADIATION", "Radiation therapy"
        IMPLANTS = "IMPLANTS", "Implants and devices"
        HOSPITAL_BILL = "HOSPITAL_BILL", "Hospital bill"
        MEDICINES = "MEDICINES", "Medicines and treatment"
        OTHER = "OTHER", "Other medical assistance"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SUBMITTED = "SUBMITTED", "Submitted"
        UNDER_REVIEW = "UNDER_REVIEW", "Under review"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="guarantee_applications",
    )
    program = models.CharField(max_length=20, choices=Program.choices)
    assistance_type = models.CharField(max_length=30, choices=AssistanceType.choices)
    patient_name = models.CharField(max_length=150)
    hospital = models.CharField(max_length=200)
    city = models.CharField(max_length=100)
    diagnosis = models.CharField(max_length=250)
    amount_requested = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    admin_note = models.TextField(blank=True)
    submitted_at = models.DateTimeField(blank=True, null=True)
    reviewed_at = models.DateTimeField(blank=True, null=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        blank=True,
        null=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_guarantee_applications",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount_requested__gt=0),
                name="application_amount_positive",
            ),
        ]

    def __str__(self):
        return f"Application #{self.pk} - {self.patient_name}"


class ApplicationDocument(models.Model):
    class Kind(models.TextChoices):
        MAP_FORM = "MAP_FORM", "MAP application form"
        PATIENT_ID = "PATIENT_ID", "Valid ID of the patient"
        CLINICAL_ABSTRACT = "CLINICAL_ABSTRACT", "Clinical abstract"
        PRESCRIPTION = "PRESCRIPTION", "Updated original prescription"
        TREATMENT_PROTOCOL = "TREATMENT_PROTOCOL", "Treatment protocol"
        AUTHORIZATION = "AUTHORIZATION", "Authorization letter"

    class ReviewStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"

    application = models.ForeignKey(
        GuaranteeApplication,
        on_delete=models.CASCADE,
        related_name="documents",
    )
    kind = models.CharField(max_length=30, choices=Kind.choices)
    file = models.FileField(upload_to=document_upload_path)
    review_status = models.CharField(
        max_length=12,
        choices=ReviewStatus.choices,
        default=ReviewStatus.PENDING,
    )
    review_note = models.CharField(max_length=300, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        blank=True,
        null=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_application_documents",
    )
    uploaded_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("application", "kind"),
                name="unique_application_document_kind",
            )
        ]
        ordering = ("kind",)

    def __str__(self):
        return f"{self.get_kind_display()} for application #{self.application_id}"


class ApplicationQuotation(models.Model):
    class Status(models.TextChoices):
        REQUESTED = "REQUESTED", "Requested"
        RECEIVED = "RECEIVED", "Received"

    application = models.ForeignKey(
        GuaranteeApplication,
        on_delete=models.CASCADE,
        related_name="quotations",
    )
    supplier = models.CharField(max_length=200)
    items = models.CharField(max_length=300)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REQUESTED)
    amount = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    file = models.FileField(upload_to=quotation_upload_path, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at",)
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__isnull=True) | models.Q(amount__gte=0),
                name="quotation_amount_not_negative",
            ),
            models.CheckConstraint(
                condition=(
                    ~models.Q(status="RECEIVED")
                    # NULL > 0 is "unknown" in SQL, which a CHECK lets through,
                    # so the amount must be explicitly non-null as well.
                    | models.Q(amount__isnull=False, amount__gt=0)
                ),
                name="received_quotation_has_amount",
            ),
        ]

    def __str__(self):
        return f"{self.supplier} quote for application #{self.application_id}"


REQUIRED_DOCUMENTS = {
    GuaranteeApplication.AssistanceType.CHEMOTHERAPY: (
        ApplicationDocument.Kind.MAP_FORM,
        ApplicationDocument.Kind.PATIENT_ID,
        ApplicationDocument.Kind.CLINICAL_ABSTRACT,
        ApplicationDocument.Kind.PRESCRIPTION,
        ApplicationDocument.Kind.TREATMENT_PROTOCOL,
    ),
    GuaranteeApplication.AssistanceType.RADIATION: (
        ApplicationDocument.Kind.MAP_FORM,
        ApplicationDocument.Kind.PATIENT_ID,
        ApplicationDocument.Kind.CLINICAL_ABSTRACT,
        ApplicationDocument.Kind.PRESCRIPTION,
    ),
    GuaranteeApplication.AssistanceType.IMPLANTS: (
        ApplicationDocument.Kind.MAP_FORM,
        ApplicationDocument.Kind.PATIENT_ID,
        ApplicationDocument.Kind.CLINICAL_ABSTRACT,
        ApplicationDocument.Kind.PRESCRIPTION,
    ),
}

BASE_REQUIRED_DOCUMENTS = (
    ApplicationDocument.Kind.PATIENT_ID,
    ApplicationDocument.Kind.CLINICAL_ABSTRACT,
    ApplicationDocument.Kind.PRESCRIPTION,
)

REQUIRED_QUOTATIONS = {
    GuaranteeApplication.AssistanceType.CHEMOTHERAPY: 1,
    GuaranteeApplication.AssistanceType.RADIATION: 1,
    GuaranteeApplication.AssistanceType.IMPLANTS: 3,
}


def required_document_kinds(assistance_type):
    return REQUIRED_DOCUMENTS.get(assistance_type, BASE_REQUIRED_DOCUMENTS)


def required_quotation_count(assistance_type):
    return REQUIRED_QUOTATIONS.get(assistance_type, 0)


# --- Application timeline -------------------------------------------------
# Estimated days from submission to a decision, per program. These are
# reference estimates for this academic project (the DSWD figure follows the
# 3-month processing timeline in the project proposal), not official figures.
PROCESSING_DAYS = {
    GuaranteeApplication.Program.PCSO: 30,
    GuaranteeApplication.Program.DSWD: 90,
    GuaranteeApplication.Program.DOH: 30,
    GuaranteeApplication.Program.SENATE: 30,
    GuaranteeApplication.Program.OP: 30,
}
DEFAULT_PROCESSING_DAYS = 30

PENDING_STATUSES = (
    GuaranteeApplication.Status.SUBMITTED,
    GuaranteeApplication.Status.UNDER_REVIEW,
)
DECIDED_STATUSES = (
    GuaranteeApplication.Status.APPROVED,
    GuaranteeApplication.Status.REJECTED,
)


def application_timeline(application, today=None):
    """How long an application has waited and when a decision is expected.

    Days count from the submission date. A draft has no timeline yet.
    """
    today = today or timezone.localdate()
    processing_days = PROCESSING_DAYS.get(application.program, DEFAULT_PROCESSING_DAYS)
    timeline = {
        "processing_days": processing_days,
        "submitted_on": None,
        "expected_on": None,
        "decided_on": None,
        "days_pending": None,
        "days_to_decision": None,
        "days_left": None,
        "overdue": False,
    }
    if not application.submitted_at:
        return timeline

    submitted_on = timezone.localdate(application.submitted_at)
    expected_on = submitted_on + timedelta(days=processing_days)
    timeline.update(submitted_on=submitted_on, expected_on=expected_on)

    if application.status in DECIDED_STATUSES and application.reviewed_at:
        decided_on = timezone.localdate(application.reviewed_at)
        timeline.update(
            decided_on=decided_on,
            days_to_decision=max((decided_on - submitted_on).days, 0),
        )
    elif application.status in PENDING_STATUSES:
        timeline.update(
            days_pending=max((today - submitted_on).days, 0),
            days_left=(expected_on - today).days,
            overdue=today > expected_on,
        )
    return timeline


# --- Quotation comparison -------------------------------------------------
def quotation_comparison(quotations, amount_requested=None):
    """Compare the received quotations of one application.

    Returns None when fewer than two received quotations have an amount,
    because there is nothing to compare.
    """
    received = [
        quotation
        for quotation in quotations
        if quotation.status == ApplicationQuotation.Status.RECEIVED
        and quotation.amount is not None
    ]
    if len(received) < 2:
        return None

    received.sort(key=lambda quotation: (quotation.amount, quotation.pk))
    lowest, highest = received[0], received[-1]
    total = sum(quotation.amount for quotation in received)
    gap = highest.amount - lowest.amount
    comparison = {
        "rows": [
            {
                "quotation": quotation,
                "is_lowest": quotation.amount == lowest.amount,
                "above_lowest": quotation.amount - lowest.amount,
            }
            for quotation in received
        ],
        "lowest": lowest,
        "highest": highest,
        "average": (total / len(received)).quantize(Decimal("0.01")),
        "gap": gap,
        "gap_percent": (
            (gap / highest.amount * 100).quantize(Decimal("0.1")) if highest.amount else Decimal("0")
        ),
        "lowest_vs_requested": None,
    }
    if amount_requested is not None:
        comparison["lowest_vs_requested"] = amount_requested - lowest.amount
    return comparison


# --- Missing requirements -------------------------------------------------
def missing_requirements(application):
    """Required documents and received quotations a draft still needs.

    Uses the application's (prefetched) documents and quotations.
    """
    uploaded = {document.kind for document in application.documents.all()}
    missing_documents = [
        ApplicationDocument.Kind(kind).label
        for kind in required_document_kinds(application.assistance_type)
        if kind not in uploaded
    ]
    received = sum(
        1
        for quotation in application.quotations.all()
        if quotation.status == ApplicationQuotation.Status.RECEIVED
    )
    quotations_needed = max(required_quotation_count(application.assistance_type) - received, 0)
    return {
        "documents": missing_documents,
        "quotations": quotations_needed,
        "count": len(missing_documents) + quotations_needed,
    }
