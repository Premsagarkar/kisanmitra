"""
Management command: clear_default_locations

Clears all FarmerProfile records where district, state, village, or primary_crop
was set to the literal string 'Default' by the old registration form hidden inputs.

Usage:
    python manage.py clear_default_locations
    python manage.py clear_default_locations --dry-run
"""

from django.core.management.base import BaseCommand

from agro.models import FarmerProfile


class Command(BaseCommand):
    help = "Clear FarmerProfile fields containing literal 'Default' from old registration form"

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Preview what would be changed without writing to the database.",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        sentinel = "Default"

        if dry_run:
            self.stdout.write(
                self.style.WARNING("DRY RUN - no changes will be written.\n")
            )

        d_before = FarmerProfile.objects.filter(district=sentinel).count()
        s_before = FarmerProfile.objects.filter(state=sentinel).count()
        v_before = FarmerProfile.objects.filter(village=sentinel).count()
        c_before = FarmerProfile.objects.filter(primary_crop=sentinel).count()

        self.stdout.write(f'Found {d_before} profile(s) with district="Default"')
        self.stdout.write(f'Found {s_before} profile(s) with state="Default"')
        self.stdout.write(f'Found {v_before} profile(s) with village="Default"')
        self.stdout.write(f'Found {c_before} profile(s) with primary_crop="Default"')
        self.stdout.write("")

        if not dry_run:
            d = FarmerProfile.objects.filter(district=sentinel).update(district="")
            s = FarmerProfile.objects.filter(state=sentinel).update(state="")
            v = FarmerProfile.objects.filter(village=sentinel).update(village="")
            c = FarmerProfile.objects.filter(primary_crop=sentinel).update(
                primary_crop=""
            )

            self.stdout.write(self.style.SUCCESS(f"Cleared district on {d} record(s)"))
            self.stdout.write(self.style.SUCCESS(f"Cleared state    on {s} record(s)"))
            self.stdout.write(self.style.SUCCESS(f"Cleared village  on {v} record(s)"))
            self.stdout.write(self.style.SUCCESS(f"Cleared crop     on {c} record(s)"))

            remaining = FarmerProfile.objects.filter(district=sentinel).count()
            if remaining == 0:
                self.stdout.write(
                    self.style.SUCCESS(
                        '\nVerification PASSED - 0 records have district="Default"'
                    )
                )
            else:
                self.stdout.write(
                    self.style.ERROR(
                        f'\nVerification FAILED - {remaining} records still have district="Default"'
                    )
                )
        else:
            self.stdout.write(
                self.style.WARNING("Dry run done. Remove --dry-run to apply changes.")
            )
