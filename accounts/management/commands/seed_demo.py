"""Create the test accounts and sample applications for the deployed demo.

Safe to run more than once: existing accounts and sample records are reused.
Passwords can be changed with DEMO_ADMIN_PASSWORD / DEMO_PATIENT_PASSWORD.
"""
import os
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import CustomUser
from applications.models import ApplicationQuotation, GuaranteeApplication


class Command(BaseCommand):
    help = "Create one test account per role and sample Guarantee Letter applications."

    def account(self, username, email, password, role, first_name, last_name):
        user, created = CustomUser.objects.get_or_create(
            username=username,
            defaults={
                "email": email,
                "role": role,
                "first_name": first_name,
                "last_name": last_name,
                "contact_number": "09171234567",
            },
        )
        if created:
            user.set_password(password)
            user.save(update_fields=["password"])
        elif user.role != role:
            # An older account with this name may have been made with the wrong
            # role; fix the role but keep its existing password.
            user.role = role
            user.save(update_fields=["role"])
        self.stdout.write(f"{'Created' if created else 'Kept'} {role.lower()} account: {username}")
        return user

    @transaction.atomic
    def handle(self, *args, **options):
        admin = self.account(
            "admin",
            "admin@gmail.com",
            os.getenv("DEMO_ADMIN_PASSWORD", "admin"),
            CustomUser.Role.ADMIN,
            "GovGL",
            "Reviewer",
        )
        patient = self.account(
            "user",
            "user@govgl.test",
            os.getenv("DEMO_PATIENT_PASSWORD", "yousir@2026"),
            CustomUser.Role.PATIENT,
            "Juan",
            "Dela Cruz",
        )

        samples = [
            {
                "program": GuaranteeApplication.Program.PCSO,
                "assistance_type": GuaranteeApplication.AssistanceType.CHEMOTHERAPY,
                "patient_name": "Maria Dela Cruz",
                "hospital": "Vicente Sotto Memorial Medical Center",
                "city": "Cebu City",
                "diagnosis": "Breast cancer, stage II",
                "amount_requested": Decimal("85000.00"),
                "status": GuaranteeApplication.Status.DRAFT,
                "quotations": [
                    ("Sample Pharmacy A", "Chemotherapy drugs, cycle 1", "RECEIVED", Decimal("42500.00")),
                    ("Sample Pharmacy B", "Chemotherapy drugs, cycle 1", "RECEIVED", Decimal("45200.00")),
                    ("Sample Pharmacy C", "Chemotherapy drugs, cycle 1", "RECEIVED", Decimal("39800.00")),
                ],
            },
            {
                "program": GuaranteeApplication.Program.DSWD,
                "assistance_type": GuaranteeApplication.AssistanceType.HOSPITAL_BILL,
                "patient_name": "Pedro Dela Cruz",
                "hospital": "Cebu City Medical Center",
                "city": "Cebu City",
                "diagnosis": "Community-acquired pneumonia",
                "amount_requested": Decimal("30000.00"),
                "status": GuaranteeApplication.Status.SUBMITTED,
                "quotations": [
                    ("Sample Pharmacy A", "Antibiotics and IV fluids", "RECEIVED", Decimal("28500.00")),
                    ("Sample Pharmacy B", "Antibiotics and IV fluids", "RECEIVED", Decimal("26900.00")),
                ],
            },
            {
                "program": GuaranteeApplication.Program.DOH,
                "assistance_type": GuaranteeApplication.AssistanceType.MEDICINES,
                "patient_name": "Ana Dela Cruz",
                "hospital": "Perpetual Succour Hospital",
                "city": "Cebu City",
                "diagnosis": "Type 2 diabetes with complications",
                "amount_requested": Decimal("12000.00"),
                "status": GuaranteeApplication.Status.APPROVED,
                "quotations": [],
            },
        ]

        for sample in samples:
            quotations = sample.pop("quotations")
            status = sample.pop("status")
            application, created = GuaranteeApplication.objects.get_or_create(
                user=patient,
                patient_name=sample["patient_name"],
                defaults={**sample, "status": status},
            )
            if created and status != GuaranteeApplication.Status.DRAFT:
                application.submitted_at = timezone.now()
                if status == GuaranteeApplication.Status.APPROVED:
                    application.reviewed_at = timezone.now()
                    application.reviewed_by = admin
                    application.admin_note = "Sample record: approved for demonstration."
                application.save()
            # Add any missing sample quotations, but only while the sample is still
            # in its sample status, so records changed during testing are left alone.
            if application.status == status:
                for supplier, items, q_status, amount in quotations:
                    ApplicationQuotation.objects.get_or_create(
                        application=application,
                        supplier=supplier,
                        defaults={"items": items, "status": q_status, "amount": amount},
                    )
            self.stdout.write(
                f"{'Created' if created else 'Kept'} sample application: {application.patient_name}"
            )

        self.stdout.write(self.style.SUCCESS("Demo data is ready."))
