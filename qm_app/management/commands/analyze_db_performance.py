"""
Django management command to analyze database performance for ABA models.
This command helps identify potential performance bottlenecks and provides optimization suggestions.
"""

import time
from django.core.management.base import BaseCommand
from django.db import connection
from django.utils import timezone
from qm_app.models.aba_models import (
    ABATestResult, ABATestAnalysis, ABATestAnalysisSummary, ABALUAnalysis
)
from qm_app.services.db_service.db_query import get_build_results
from qm_app.services.db_service.db_operation import get_db_results_by_filters


class Command(BaseCommand):
    help = 'Analyze database performance for ABA models and suggest optimizations'

    def add_arguments(self, parser):
        parser.add_argument(
            '--build-number',
            type=str,
            default='11.5.0304.0321',
            help='Build number to test performance with (default: 11.5.0304.0321)'
        )
        parser.add_argument(
            '--consolidate-status',
            type=int,
            default=0,
            help='Consolidate status to filter by (default: 0)'
        )
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Enable verbose output with SQL queries'
        )

    def handle(self, *args, **options):
        build_number = options['build_number']
        consolidate_status = options['consolidate_status']
        verbose = options['verbose']

        self.stdout.write(
            self.style.SUCCESS(f"🔍 Analyzing database performance for build {build_number}...")
        )

        # Test 1: Build Summary Query Performance
        self.stdout.write("\n" + "=" * 50)
        self.stdout.write("TEST 1: Build Summary Query Performance")
        self.stdout.write("=" * 50)

        start_time = time.time()

        # Simulate the same query from get_build_summary
        queryset = get_db_results_by_filters(
            filters=get_build_results(build_number=build_number, consolidate_status=consolidate_status),
            base_query=ABATestAnalysisSummary.objects
        ).values()

        # Force query execution
        results = list(queryset)
        end_time = time.time()

        duration = end_time - start_time
        self.stdout.write(f"⏱️  Query Duration: {duration:.3f} seconds")
        self.stdout.write(f"📊 Results Count: {len(results)}")

        if duration > 2.0:
            self.stdout.write(
                self.style.ERROR(f"❌ SLOW QUERY DETECTED! Duration: {duration:.3f}s > 2.0s threshold")
            )
        elif duration > 1.0:
            self.stdout.write(
                self.style.WARNING(f"⚠️  Moderate performance: {duration:.3f}s")
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(f"✅ Good performance: {duration:.3f}s")
            )

        # Test 2: Test Analysis Results Query Performance
        self.stdout.write("\n" + "=" * 50)
        self.stdout.write("TEST 2: Test Analysis Results Query Performance")
        self.stdout.write("=" * 50)

        start_time = time.time()

        queryset = get_db_results_by_filters(
            filters=get_build_results(build_number=build_number, consolidate_status=consolidate_status),
            base_query=ABATestAnalysis.objects
        ).values(
            'test_id',
            'test_name',
            'test_result_id',
            'note_id',
            'note_title',
            'note_source',
            'failure_type',
            'note_build_number',
            'note_result_id',
            'level_id',
            'scenario',
            'scenario_groupname',
            'action',
            'chroma_entries'
        ).order_by('-test_name')

        results = list(queryset)
        end_time = time.time()

        duration = end_time - start_time
        self.stdout.write(f"⏱️  Query Duration: {duration:.3f} seconds")
        self.stdout.write(f"📊 Results Count: {len(results)}")

        if duration > 5.0:
            self.stdout.write(
                self.style.ERROR(f"❌ SLOW QUERY DETECTED! Duration: {duration:.3f}s > 5.0s threshold")
            )
        elif duration > 2.0:
            self.stdout.write(
                self.style.WARNING(f"⚠️  Moderate performance: {duration:.3f}s")
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(f"✅ Good performance: {duration:.3f}s")
            )

        # Test 3: Table Size Analysis
        self.stdout.write("\n" + "=" * 50)
        self.stdout.write("TEST 3: Table Size Analysis")
        self.stdout.write("=" * 50)

        tables_to_analyze = [
            ('ABATestResult', ABATestResult),
            ('ABATestAnalysis', ABATestAnalysis),
            ('ABATestAnalysisSummary', ABATestAnalysisSummary),
            ('ABALUAnalysis', ABALUAnalysis),
        ]

        for table_name, model in tables_to_analyze:
            count = model.objects.count()
            self.stdout.write(f"📊 {table_name}: {count:,} records")

            if count > 1000000:  # 1M+ records
                self.stdout.write(
                    self.style.WARNING(f"   ⚠️  Large table detected ({count:,} records)")
                )

        # Test 4: Index Usage Analysis (PostgreSQL specific)
        self.stdout.write("\n" + "=" * 50)
        self.stdout.write("TEST 4: Index Usage Analysis (PostgreSQL)")
        self.stdout.write("=" * 50)

        self.analyze_indexes(verbose)

        # Test 5: Query Plan Analysis
        if verbose:
            self.stdout.write("\n" + "=" * 50)
            self.stdout.write("TEST 5: Query Plan Analysis")
            self.stdout.write("=" * 50)
            self.analyze_query_plans(build_number, consolidate_status)

        # Recommendations
        self.stdout.write("\n" + "=" * 50)
        self.stdout.write("PERFORMANCE RECOMMENDATIONS")
        self.stdout.write("=" * 50)

        self.provide_recommendations()

    def analyze_indexes(self, verbose=False):
        """Analyze index usage and effectiveness"""
        try:
            with connection.cursor() as cursor:
                # Check if indexes exist
                cursor.execute("""
                    SELECT 
                        schemaname,
                        tablename,
                        indexname,
                        indexdef
                    FROM pg_indexes 
                    WHERE tablename LIKE 'qm_app_aba_%'
                    ORDER BY tablename, indexname;
                """)

                indexes = cursor.fetchall()

                if indexes:
                    self.stdout.write("📋 Existing Indexes:")
                    current_table = None
                    for schema, table, index_name, index_def in indexes:
                        if table != current_table:
                            self.stdout.write(f"\n🗂️  Table: {table}")
                            current_table = table
                        self.stdout.write(f"   📌 {index_name}")
                        if verbose:
                            self.stdout.write(f"      {index_def}")
                else:
                    self.stdout.write(
                        self.style.ERROR("❌ No indexes found! This explains the slow performance.")
                    )

                # Check index usage statistics
                cursor.execute("""
                    SELECT 
                        schemaname,
                        relname as tablename,
                        indexrelname as indexname,
                        idx_scan,
                        idx_tup_read,
                        idx_tup_fetch
                    FROM pg_stat_user_indexes 
                    WHERE relname LIKE 'qm_app_aba_%'
                    ORDER BY idx_scan DESC;
                """)

                index_stats = cursor.fetchall()
                if index_stats:
                    self.stdout.write("\n📈 Index Usage Statistics:")
                    for schema, table, index_name, scans, reads, fetches in index_stats:
                        self.stdout.write(
                            f"   {index_name}: {scans} scans, {reads} reads, {fetches} fetches"
                        )
                        if scans == 0:
                            self.stdout.write(
                                self.style.WARNING(f"      ⚠️  Unused index: {index_name}")
                            )

        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"❌ Error analyzing indexes: {str(e)}")
            )

    def analyze_query_plans(self, build_number, consolidate_status):
        """Analyze query execution plans"""
        try:
            with connection.cursor() as cursor:
                # Analyze the main build summary query
                query = """
                EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
                SELECT * FROM qm_app_aba_testanalysis_summary 
                WHERE build_number = %s 
                AND level_id IN (8, 3, 67, 66)
                AND consolidate_status = %s;
                """

                cursor.execute(query, [build_number, consolidate_status])
                plan = cursor.fetchone()[0]

                self.stdout.write("📋 Query Plan for Build Summary:")
                self.stdout.write(f"   Execution Time: {plan[0]['Execution Time']:.3f}ms")
                self.stdout.write(f"   Planning Time: {plan[0]['Planning Time']:.3f}ms")

                # Look for sequential scans (bad for performance)
                plan_str = str(plan)
                if 'Seq Scan' in plan_str:
                    self.stdout.write(
                        self.style.ERROR("   ❌ Sequential scan detected - missing indexes!")
                    )
                else:
                    self.stdout.write(
                        self.style.SUCCESS("   ✅ Using index scans")
                    )

        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"❌ Error analyzing query plans: {str(e)}")
            )

    def provide_recommendations(self):
        """Provide performance optimization recommendations"""
        recommendations = [
            "🚀 IMMEDIATE ACTIONS:",
            "   1. Run migrations to add database indexes: python manage.py migrate",
            "   2. Monitor query performance after index creation",
            "   3. Consider connection pooling for production",
            "",
            "📊 MONITORING:",
            "   1. Use Django Debug Toolbar in development",
            "   2. Enable slow query logging in PostgreSQL",
            "   3. Monitor database metrics (CPU, I/O, connections)",
            "",
            "🔧 OPTIMIZATION:",
            "   1. Use select_related() and prefetch_related() for joins",
            "   2. Implement database-level caching with Redis",
            "   3. Consider pagination for large result sets",
            "   4. Use database connection pooling (pgbouncer)",
            "",
            "📈 SCALING:",
            "   1. Consider read replicas for read-heavy workloads",
            "   2. Implement table partitioning for very large tables",
            "   3. Archive old data to reduce table size",
        ]

        for rec in recommendations:
            if rec.startswith("🚀") or rec.startswith("📊") or rec.startswith("🔧") or rec.startswith("📈"):
                self.stdout.write(self.style.SUCCESS(rec))
            else:
                self.stdout.write(rec)
