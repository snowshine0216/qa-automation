"""
Customer Defect Report Generation Service.

Service for generating comprehensive reports (Excel and JSON) for customer defect processing results.

Usage:
    report_service = CustomerDefectReportGenerationService()
    report = await report_service.generate_processing_report_async(
        job_id="job_123",
        batch_result=batch_result,
        save_to_file=True
    )
"""

import json
import sys
from pathlib import Path
from datetime import datetime

# Excel generation
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
from qm_app.services.jira_service.customer_defect_service.customer_defect_processing_models import (
    DefectCategory,
    DefectProcessingResult,
    BatchProcessingResult,
    ProcessingReport
)
from qm_app.utils.logger import app_logger as logger


class CustomerDefectReportGenerationService:
    """
    Service for generating reports for customer defect processing results.
    Supports Excel and JSON report formats.
    """

    def __init__(self):
        """Initialize the report generation service."""
        self.logger = logger

    async def generate_processing_report_async(
        self,
        job_id: str,
        batch_result: BatchProcessingResult,
        output_dir: str = None,
        generate_excel: bool = True,
        generate_json: bool = True,
        category: str = "all",
        progress_callback: callable = None,
        save_to_file: bool = False
    ) -> ProcessingReport:
        """
        Generate comprehensive report for a processing job.

        Args:
            job_id: Unique job identifier
            batch_result: Batch processing result to report on
            output_dir: Directory to save reports (uses config default if None)
            generate_excel: Whether to generate Excel report
            generate_json: Whether to generate JSON report
            category: Category name for report filename (default: "all")
            progress_callback: Optional callback function(status, progress, message) for tracking progress
            save_to_file: Whether to save reports to files (default: False)

        Returns:
            ProcessingReport with file paths (empty if save_to_file=False)
        """
        report = ProcessingReport(
            job_id=job_id,
            batch_result=batch_result,
            report_generated_at=datetime.now().isoformat()
        )

        # Only generate files if save_to_file is True
        if not save_to_file:
            self.logger.info("save_to_file=False, skipping file generation")
            if progress_callback:
                progress_callback('running', 95, 'Skipping file generation (save_to_file=False)')
            return report

        if output_dir is None:
            # Use project root / reports / customer_defects
            project_root = Path(__file__).parent.parent.parent.parent.parent
            output_dir = project_root / "reports" / "customer_defects"

        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        try:
            if progress_callback:
                progress_callback('running', 80, 'Generating reports...')

            # Generate Excel report
            if generate_excel:
                if progress_callback:
                    progress_callback('running', 82, 'Generating Excel report...')
                excel_path = await self._generate_excel_report(
                    batch_result=batch_result,
                    output_dir=output_path,
                    job_id=job_id,
                    category=category
                )
                report.excel_file_path = str(excel_path)
                self.logger.info(f"Excel report generated: {excel_path}")

                if progress_callback:
                    progress_callback('running', 88, 'Excel report generated')

            # Generate JSON report
            if generate_json:
                if progress_callback:
                    progress_callback('running', 90, 'Generating JSON report...')
                json_path = await self._generate_json_report(
                    batch_result=batch_result,
                    output_dir=output_path,
                    job_id=job_id,
                    category=category
                )
                report.json_file_path = str(json_path)
                self.logger.info(f"JSON report generated: {json_path}")

                if progress_callback:
                    progress_callback('running', 95, 'JSON report generated')

        except Exception as e:
            error_msg = f"Report generation failed: {str(e)}"
            self.logger.error(error_msg)
            raise

        return report

    async def _generate_excel_report(
        self,
        batch_result: BatchProcessingResult,
        output_dir: Path,
        job_id: str,
        category: str = "all"
    ) -> Path:
        """
        Generate Excel report with separate sheets for each category.

        Args:
            batch_result: Batch processing result
            output_dir: Output directory
            job_id: Job identifier
            category: Category name for filename (default: "all")

        Returns:
            Path to generated Excel file
        """
        date_str = datetime.now().strftime("%Y%m%d")
        filename = f"customer_defects_{category}_{date_str}.xlsx"
        filepath = output_dir / filename

        # Create Excel workbook
        wb = Workbook()
        wb.remove(wb.active)  # Remove default sheet

        # Create summary sheet
        self._create_summary_sheet(wb, batch_result)

        # Create sheet for each category
        for category, result in batch_result.results_by_category.items():
            self._create_category_sheet(wb, category, result)

        # Save workbook
        wb.save(filepath)
        return filepath

    def _create_summary_sheet(self, workbook: Workbook, batch_result: BatchProcessingResult):
        """Create summary sheet with overall statistics."""
        ws = workbook.create_sheet("Summary", 0)

        # Title
        ws['A1'] = "Customer Defect Processing Report"
        ws['A1'].font = Font(size=16, bold=True)

        # Metadata
        row = 3
        ws[f'A{row}'] = "Job ID:"
        ws[f'B{row}'] = batch_result.start_time or "N/A"
        row += 1

        ws[f'A{row}'] = "Generated At:"
        ws[f'B{row}'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        row += 1

        ws[f'A{row}'] = "Processing Time:"
        ws[f'B{row}'] = f"{batch_result.total_processing_time_seconds:.2f}s"
        row += 2

        # Summary statistics
        ws[f'A{row}'] = "Summary Statistics"
        ws[f'A{row}'].font = Font(size=14, bold=True)
        row += 1

        stats = [
            ("Categories Processed", batch_result.categories_processed),
            ("Total Defects", batch_result.total_defects),
            ("Assigned", batch_result.total_assigned),
            ("Unassigned", batch_result.total_unassigned),
        ]

        for label, value in stats:
            ws[f'A{row}'] = label
            ws[f'B{row}'] = value
            row += 1

        row += 1

        # Category breakdown
        ws[f'A{row}'] = "Category Breakdown"
        ws[f'A{row}'].font = Font(size=14, bold=True)
        row += 1

        # Header
        headers = ["Category", "Total", "Assigned", "Unassigned", "Processing Time (s)"]
        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=row, column=col, value=header)
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="CCCCCC", end_color="CCCCCC", fill_type="solid")

        row += 1

        # Data
        for category, result in batch_result.results_by_category.items():
            ws.cell(row=row, column=1, value=category.value)
            ws.cell(row=row, column=2, value=result.total_count)
            ws.cell(row=row, column=3, value=result.assigned_count)
            ws.cell(row=row, column=4, value=result.unassigned_count)
            ws.cell(row=row, column=5, value=f"{result.processing_time_seconds:.2f}")
            row += 1

        # Auto-adjust column widths
        for col in range(1, 6):
            ws.column_dimensions[chr(64 + col)].width = 20

    def _create_category_sheet(
        self,
        workbook: Workbook,
        category: DefectCategory,
        result: DefectProcessingResult
    ):
        """Create detailed sheet for a specific category."""
        sheet_name = category.value.replace("_", " ").title()[:31]  # Excel sheet name limit
        ws = workbook.create_sheet(sheet_name)

        # Title
        ws['A1'] = f"Category: {category.value}"
        ws['A1'].font = Font(size=14, bold=True)

        # Statistics
        row = 3
        ws[f'A{row}'] = f"Total Defects: {result.total_count}"
        row += 1
        ws[f'A{row}'] = f"Assigned: {result.assigned_count}"
        row += 1
        ws[f'A{row}'] = f"Unassigned: {result.unassigned_count}"
        row += 2

        # Defect table
        if result.defects:
            # Headers
            headers = [
                "Key", "Summary", "Status", "Priority", "Assignee",
                "Proposed Owner", "Reporter", "Created", "Updated", "URL"
            ]
            for col, header in enumerate(headers, start=1):
                cell = ws.cell(row=row, column=col, value=header)
                cell.font = Font(bold=True)
                cell.fill = PatternFill(start_color="CCCCCC", end_color="CCCCCC", fill_type="solid")

            row += 1

            # Data rows
            for defect in result.defects:
                ws.cell(row=row, column=1, value=defect.key)
                ws.cell(row=row, column=2, value=defect.summary)
                ws.cell(row=row, column=3, value=defect.status or "")
                ws.cell(row=row, column=4, value=defect.priority or "")
                ws.cell(row=row, column=5, value=defect.assignee or "")
                ws.cell(row=row, column=6, value=defect.proposed_owner or "Not Assigned")
                ws.cell(row=row, column=7, value=defect.reporter or "")
                ws.cell(row=row, column=8, value=defect.created or "")
                ws.cell(row=row, column=9, value=defect.updated or "")
                ws.cell(row=row, column=10, value=defect.url or "")
                row += 1

            # Auto-adjust column widths
            for col in range(1, 11):
                ws.column_dimensions[chr(64 + col)].width = 15

            # Make URL column wider
            ws.column_dimensions['J'].width = 50
            # Make summary column wider
            ws.column_dimensions['B'].width = 50

    async def _generate_json_report(
        self,
        batch_result: BatchProcessingResult,
        output_dir: Path,
        job_id: str,
        category: str = "all"
    ) -> Path:
        """
        Generate JSON report with all processing data.

        Args:
            batch_result: Batch processing result
            output_dir: Output directory
            job_id: Job identifier
            category: Category name for filename (default: "all")

        Returns:
            Path to generated JSON file
        """
        date_str = datetime.now().strftime("%Y%m%d")
        filename = f"customer_defects_{category}_{date_str}.json"
        filepath = output_dir / filename

        # Convert batch result to dictionary
        report_data = {
            'job_id': job_id,
            'generated_at': datetime.now().isoformat(),
            'batch_result': batch_result.to_dict()
        }

        # Write JSON file
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, indent=2, ensure_ascii=False)

        return filepath
