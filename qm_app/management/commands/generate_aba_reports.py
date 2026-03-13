from django.core.management.base import BaseCommand, CommandError
from qm_app.services.aba_v2.aba_analyze.prepare_report_data import PrepareReportData
from qm_app.views.aba_report_views import prepare_report_context, get_level_name
from django.template.loader import render_to_string
import asyncio
import os
from pathlib import Path


class Command(BaseCommand):
    help = 'Generate ABA test summary reports'

    def add_arguments(self, parser):
        parser.add_argument(
            'build_number',
            type=str,
            help='Build number to generate reports for'
        )
        parser.add_argument(
            '--consolidate-status',
            type=int,
            default=0,
            choices=[0, 1],
            help='Consolidate status (0 for not consolidated, 1 for consolidated)'
        )
        parser.add_argument(
            '--output-dir',
            type=str,
            help='Output directory for generated reports'
        )
        parser.add_argument(
            '--level-ids',
            type=str,
            help='Comma-separated list of level IDs to generate (default: all)'
        )

    def handle(self, *args, **options):
        build_number = options['build_number']
        consolidate_status = options['consolidate_status']
        output_dir = options.get('output_dir')
        level_ids_str = options.get('level_ids')

        self.stdout.write(f'Generating ABA reports for build {build_number}...')

        try:
            # Prepare report data
            prepare_report_data = PrepareReportData(build_number, consolidate_status)

            # Run async function in sync context
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                build_summary, analysis_result = loop.run_until_complete(prepare_report_data.prepare())
            finally:
                loop.close()

            if not analysis_result:
                raise CommandError("No analysis result found")

            # Determine which level IDs to process
            if level_ids_str:
                level_ids = [int(lid.strip()) for lid in level_ids_str.split(',')]
                # Validate level IDs exist
                invalid_levels = [lid for lid in level_ids if lid not in analysis_result]
                if invalid_levels:
                    available_levels = list(analysis_result.keys())
                    raise CommandError(f"Invalid level IDs: {invalid_levels}. Available: {available_levels}")
            else:
                level_ids = list(analysis_result.keys())

            # Set up output directory
            if output_dir is None:
                output_dir = os.path.join(Path(__file__).parent.parent.parent.parent, "reports")

            os.makedirs(output_dir, exist_ok=True)

            # Generate reports for each level
            generated_files = []
            for level_id in level_ids:
                level_name = get_level_name(level_id)

                self.stdout.write(f'Generating report for Level {level_id} ({level_name})...')

                # Prepare context
                context = prepare_report_context(build_summary, analysis_result, level_id, consolidate_status)

                # Render template
                html_content = render_to_string('aba/aba_report_template_final.html', context)

                # Save file
                filename = f"aba_summary_{build_number}_{level_name}.html"
                file_path = os.path.join(output_dir, filename)

                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(html_content)

                generated_files.append(file_path)
                self.stdout.write(
                    self.style.SUCCESS(f'✓ Generated: {file_path}')
                )

            self.stdout.write(
                self.style.SUCCESS(f'Successfully generated {len(generated_files)} reports in {output_dir}')
            )

        except Exception as e:
            raise CommandError(f'Error generating reports: {str(e)}')
