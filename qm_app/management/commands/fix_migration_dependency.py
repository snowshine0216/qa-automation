"""
Django management command to fix migration dependency issues.

Usage:
    python manage.py fix_migration_dependency

This command fixes the InconsistentMigrationHistory error where migration 0015 
was applied before its dependency 0014.
"""
from django.core.management.base import BaseCommand
from django.db import connection
from django.db.migrations.recorder import MigrationRecorder


class Command(BaseCommand):
    help = 'Fix migration dependency issue by marking migration 0014 as applied'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without making changes',
        )

    def handle(self, *args, **options):
        """Fix the migration dependency issue."""
        recorder = MigrationRecorder(connection)

        # Check current status
        applied_migrations = recorder.applied_migrations()

        migration_0014 = ('qm_app', '0014_testresult')
        migration_0015 = ('qm_app', '0015_abareviewdetail_abareviewsummary')

        self.stdout.write("Current migration status:")
        self.stdout.write(f"  0014_testresult applied: {migration_0014 in applied_migrations}")
        self.stdout.write(f"  0015_abareviewdetail_abareviewsummary applied: {migration_0015 in applied_migrations}")

        if migration_0015 in applied_migrations and migration_0014 not in applied_migrations:
            self.stdout.write("\nDependency issue detected!")
            self.stdout.write("Migration 0015 is applied but its dependency 0014 is not.")

            if options['dry_run']:
                self.stdout.write(self.style.WARNING("DRY RUN: Would mark 0014_testresult as applied"))
                return

            self.stdout.write("Fixing dependency issue by marking 0014 as applied...")

            try:
                # Mark migration as applied
                recorder.record_applied(migration_0014[0], migration_0014[1])

                self.stdout.write(self.style.SUCCESS("✅ Migration 0014_testresult marked as applied"))
                self.stdout.write(self.style.SUCCESS("✅ Migration dependency issue fixed"))

                # Verify the fix
                applied_migrations_after = recorder.applied_migrations()
                is_fixed = migration_0014 in applied_migrations_after

                if is_fixed:
                    self.stdout.write(f"\nVerification: 0014_testresult now applied: {is_fixed}")
                    self.stdout.write(self.style.SUCCESS("You can now run 'python manage.py migrate' safely"))
                else:
                    self.stdout.write(self.style.ERROR("❌ Fix verification failed"))

            except Exception as e:
                self.stdout.write(self.style.ERROR(f"❌ Error fixing migration: {e}"))
                raise

        elif migration_0014 in applied_migrations and migration_0015 in applied_migrations:
            self.stdout.write(self.style.SUCCESS("✅ No action needed - both migrations are properly applied"))

        elif migration_0014 not in applied_migrations and migration_0015 not in applied_migrations:
            self.stdout.write(self.style.SUCCESS("✅ No action needed - neither migration is applied yet"))
            self.stdout.write("You can run 'python manage.py migrate' to apply them in order")

        else:
            self.stdout.write(self.style.WARNING("⚠️  Unusual state detected - please check manually"))
