from django.core.management.base import BaseCommand
from django.conf import settings
import os
from qm_app.services.aba_v2.aba_tests_pattern.reporter import generate_unconsolidated_report


class Command(BaseCommand):
    help = "Generate QE consolidation update report (summary + charts) from qm_app_aba_etl_table"

    def add_arguments(self, parser):
        parser.add_argument("--out", dest="out", default=os.path.join(getattr(settings, "BASE_DIR", "."), "reports", "aba_qe_consolidation"))
        parser.add_argument("--top", dest="top", type=int, default=20)

    def handle(self, *args, **options):
        out_dir = options["out"]
        top_n = options["top"]
        os.makedirs(out_dir, exist_ok=True)

        result = generate_unconsolidated_report(out_dir, top_n=top_n)

        summary_path = os.path.join(out_dir, "summary.txt")
        with open(summary_path, "w", encoding="utf-8") as f:
            f.write(result["summary"])  # type: ignore[index]

        self.stdout.write(self.style.SUCCESS(f"Summary saved to: {summary_path}"))
        self.stdout.write(self.style.SUCCESS(f"Bar chart: {result['bar_chart']}"))
        self.stdout.write(self.style.SUCCESS(f"Heatmap: {result['heatmap']}"))
