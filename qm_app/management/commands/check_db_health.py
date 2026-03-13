"""
Django management command to check database connection health
Usage: python manage.py check_db_health
"""

from django.core.management.base import BaseCommand
from django.db import connection, connections
import subprocess


class Command(BaseCommand):
    help = 'Check database connection health and Kerberos ticket status'

    def handle(self, *args, **options):
        self.stdout.write("=" * 60)
        self.stdout.write(self.style.SUCCESS("Database Connection Health Check"))
        self.stdout.write("=" * 60)
        self.stdout.write("")

        # Check Kerberos ticket
        self.check_kerberos_ticket()
        self.stdout.write("")

        # Check database connection
        self.check_database_connection()
        self.stdout.write("")

        # Check connection pool
        self.check_connection_pool()
        self.stdout.write("")

        # Show recommendations
        self.show_recommendations()

    def check_kerberos_ticket(self):
        """Check if Kerberos ticket is valid"""
        self.stdout.write(self.style.HTTP_INFO("1. Kerberos Ticket Status"))
        self.stdout.write("-" * 60)

        try:
            # Run klist to check ticket
            result = subprocess.run(
                ['klist', '-s'],
                capture_output=True,
                timeout=5
            )

            if result.returncode == 0:
                # Get detailed info
                klist_output = subprocess.run(
                    ['klist'],
                    capture_output=True,
                    text=True,
                    timeout=5
                )

                self.stdout.write(self.style.SUCCESS("✓ Kerberos ticket found"))

                # Show expiration info
                for line in klist_output.stdout.split('\n'):
                    if 'Expires' in line:
                        self.stdout.write(f"  {line.strip()}")
                        break
            else:
                self.stdout.write(self.style.ERROR("✗ No valid Kerberos ticket found"))
                self.stdout.write(self.style.WARNING(
                    "  Run: kinit <your_username>@<YOUR_REALM>"
                ))

        except subprocess.TimeoutExpired:
            self.stdout.write(self.style.WARNING("⚠ klist command timed out"))
        except FileNotFoundError:
            self.stdout.write(self.style.WARNING("⚠ klist command not found (Kerberos not installed?)"))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"✗ Error checking Kerberos: {str(e)}"))

    def check_database_connection(self):
        """Test database connection"""
        self.stdout.write(self.style.HTTP_INFO("2. Database Connection Test"))
        self.stdout.write("-" * 60)

        db_settings = connections.databases['default']
        self.stdout.write(f"  Host: {db_settings['HOST']}:{db_settings['PORT']}")
        self.stdout.write(f"  Database: {db_settings['NAME']}")
        self.stdout.write(f"  User: {db_settings['USER']}")
        self.stdout.write(f"  CONN_MAX_AGE: {db_settings.get('CONN_MAX_AGE', 'Not set')}")
        self.stdout.write("")

        try:
            # Close any existing connections
            connection.close()

            # Try to connect
            with connection.cursor() as cursor:
                cursor.execute("SELECT version();")
                version = cursor.fetchone()[0]
                self.stdout.write(self.style.SUCCESS("✓ Database connection successful"))
                self.stdout.write(f"  PostgreSQL version: {version.split(',')[0]}")

                # Check current connections
                cursor.execute("""
                    SELECT count(*)
                    FROM pg_stat_activity
                    WHERE usename = current_user;
                """)
                user_connections = cursor.fetchone()[0]
                self.stdout.write(f"  Your active connections: {user_connections}")

                # Check total connections
                cursor.execute("SELECT count(*) FROM pg_stat_activity;")
                total_connections = cursor.fetchone()[0]

                cursor.execute("SHOW max_connections;")
                max_connections = cursor.fetchone()[0]

                self.stdout.write(f"  Total connections: {total_connections}/{max_connections}")

                # Warn if approaching limit
                usage_percent = (int(total_connections) / int(max_connections)) * 100
                if usage_percent > 80:
                    self.stdout.write(self.style.WARNING(
                        f"  ⚠ Connection pool is {usage_percent:.1f}% full!"
                    ))

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"✗ Database connection failed: {str(e)}"))

            # Check for specific errors
            error_msg = str(e).lower()
            if 'gssapi' in error_msg or 'kerberos' in error_msg:
                self.stdout.write(self.style.WARNING(
                    "\n  This appears to be a Kerberos authentication issue."
                ))
                self.stdout.write(self.style.WARNING(
                    "  Try: kinit <your_username>@<YOUR_REALM>"
                ))
            elif 'too many clients' in error_msg:
                self.stdout.write(self.style.WARNING(
                    "\n  Database connection limit reached."
                ))
                self.stdout.write(self.style.WARNING(
                    "  Ask your DBA to check for idle connections or increase max_connections."
                ))

        finally:
            # Always close connection
            connection.close()

    def check_connection_pool(self):
        """Check Django connection pool settings"""
        self.stdout.write(self.style.HTTP_INFO("3. Connection Pool Configuration"))
        self.stdout.write("-" * 60)

        db_settings = connections.databases['default']

        conn_max_age = db_settings.get('CONN_MAX_AGE', 0)
        if conn_max_age == 0:
            self.stdout.write(self.style.SUCCESS(
                "✓ CONN_MAX_AGE = 0 (connections closed after each request)"
            ))
            self.stdout.write("  This is good for Kerberos authentication")
        elif conn_max_age < 60:
            self.stdout.write(self.style.WARNING(
                f"⚠ CONN_MAX_AGE = {conn_max_age} seconds"
            ))
            self.stdout.write("  Short timeout is OK for Kerberos")
        else:
            self.stdout.write(self.style.ERROR(
                f"✗ CONN_MAX_AGE = {conn_max_age} seconds (too long!)"
            ))
            self.stdout.write("  Long timeouts can hold expired Kerberos tickets")
            self.stdout.write("  Recommendation: Set to 0 or very low value")

        health_checks = db_settings.get('CONN_HEALTH_CHECKS', False)
        if health_checks:
            self.stdout.write(self.style.SUCCESS(
                "✓ CONN_HEALTH_CHECKS enabled"
            ))
        else:
            self.stdout.write(self.style.WARNING(
                "⚠ CONN_HEALTH_CHECKS disabled"
            ))

    def show_recommendations(self):
        """Show recommendations based on findings"""
        self.stdout.write(self.style.HTTP_INFO("4. Recommendations"))
        self.stdout.write("-" * 60)

        self.stdout.write("\n📋 Best Practices for Kerberos + Django:")
        self.stdout.write("  1. Set CONN_MAX_AGE = 0 in settings.py")
        self.stdout.write("  2. Enable CONN_HEALTH_CHECKS = True")
        self.stdout.write("  3. Always close connections in finally blocks")
        self.stdout.write("  4. Renew Kerberos tickets regularly (or use keytab)")
        self.stdout.write("")
        self.stdout.write("📋 Quick Fixes:")
        self.stdout.write("  • Renew Kerberos: kinit <username>@<REALM>")
        self.stdout.write("  • Check ticket: klist")
        self.stdout.write("  • Restart app after ticket renewal")
        self.stdout.write("")
        self.stdout.write("📋 Long-term Solutions:")
        self.stdout.write("  • Set up Kerberos keytab for automatic renewal")
        self.stdout.write("  • Use PgBouncer for connection pooling")
        self.stdout.write("  • Switch to password authentication if Kerberos not required")
        self.stdout.write("")

        self.stdout.write(self.style.SUCCESS("Health check complete!"))
        self.stdout.write("=" * 60)
