"""
Customer Defect Owner Update Service

This module provides functionality to update the proposed owner for customer defects
in both JSON and Excel report files.
"""

import json
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
from datetime import datetime
from django.conf import settings

from qm_app.utils.logger import app_logger as logger


class OwnerUpdateService:
    """Service for updating defect owners in report files."""

    def __init__(self):
        """Initialize the service with reports directory."""
        self.reports_dir = Path(settings.BASE_DIR) / 'reports' / 'customer_defects'
        self.reports_dir.mkdir(parents=True, exist_ok=True)

    def find_report_files(self, report_id: str) -> Tuple[Optional[Path], Optional[Path]]:
        """
        Find JSON and Excel report files by report_id.

        Args:
            report_id: The report ID (filename without extension)

        Returns:
            Tuple of (json_path, excel_path), either can be None if not found
        """
        json_path = None
        excel_path = None

        # Look for files with this report_id
        for file_path in self.reports_dir.iterdir():
            if file_path.stem == report_id:
                if file_path.suffix == '.json':
                    json_path = file_path
                elif file_path.suffix in ['.xlsx', '.xls']:
                    excel_path = file_path

        return json_path, excel_path

    def find_latest_report_files(self) -> Tuple[Optional[Path], Optional[Path]]:
        """
        Find the most recent JSON and Excel report files.

        Returns:
            Tuple of (json_path, excel_path), either can be None if not found
        """
        json_files = sorted(
            [f for f in self.reports_dir.glob('*.json')],
            key=lambda x: x.stat().st_mtime,
            reverse=True
        )

        excel_files = sorted(
            [f for f in self.reports_dir.glob('*.xlsx')],
            key=lambda x: x.stat().st_mtime,
            reverse=True
        )

        json_path = json_files[0] if json_files else None
        excel_path = excel_files[0] if excel_files else None

        return json_path, excel_path

    def update_owner_in_json(
        self,
        issue_key: str,
        new_owner: str,
        report_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Update the proposed owner for an issue in the JSON report file.

        Args:
            issue_key: The JIRA issue key (e.g., 'PROJ-123')
            new_owner: The new owner name
            report_id: Optional report ID. If None, uses the latest report

        Returns:
            Dictionary with update results

        Raises:
            FileNotFoundError: If report file not found
            ValueError: If issue not found in report
        """
        # Find the report files
        if report_id:
            json_path, excel_path = self.find_report_files(report_id)
        else:
            json_path, excel_path = self.find_latest_report_files()

        if not json_path or not json_path.exists():
            raise FileNotFoundError(f"JSON report file not found for report_id: {report_id or 'latest'}")

        logger.info(f"Updating owner for {issue_key} to {new_owner} in {json_path.name}")

        # Read the JSON file
        with open(json_path, 'r', encoding='utf-8') as f:
            report_data = json.load(f)

        # Track if we found and updated the issue
        found = False
        old_owner = None

        # Search through all categories
        for category_name, category_data in report_data.get('categories', {}).items():
            if isinstance(category_data, dict) and 'defects' in category_data:
                for defect in category_data['defects']:
                    if defect.get('key') == issue_key or defect.get('issue_key') == issue_key:
                        old_owner = defect.get('proposed_owner', 'Not Assigned')
                        defect['proposed_owner'] = new_owner

                        # Update metadata
                        defect['last_updated'] = datetime.now().isoformat()
                        defect['updated_by'] = 'manual_update'

                        found = True
                        logger.info(f"Updated {issue_key}: {old_owner} -> {new_owner}")
                        break

            if found:
                break

        if not found:
            raise ValueError(f"Issue {issue_key} not found in report")

        # Save the updated JSON file
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, indent=2, ensure_ascii=False)

        logger.info(f"Successfully saved updated JSON report to {json_path.name}")

        # Try to update Excel file if it exists
        excel_updated = False
        excel_path_str = None
        if excel_path and excel_path.exists():
            try:
                excel_updated = self._update_excel_file(excel_path, issue_key, new_owner)
                excel_path_str = str(excel_path.name)
            except Exception as e:
                logger.warning(f"Failed to update Excel file: {e}")

        return {
            'success': True,
            'issue_key': issue_key,
            'old_owner': old_owner,
            'new_owner': new_owner,
            'json_file': json_path.name,
            'excel_file': excel_path_str,
            'excel_updated': excel_updated,
            'updated_at': datetime.now().isoformat()
        }

    def _update_excel_file(self, excel_path: Path, issue_key: str, new_owner: str) -> bool:
        """
        Update the proposed owner in the Excel file.

        Args:
            excel_path: Path to the Excel file
            issue_key: The JIRA issue key
            new_owner: The new owner name

        Returns:
            True if updated successfully, False otherwise
        """
        try:
            import openpyxl
        except ImportError:
            logger.warning("openpyxl not installed, cannot update Excel file")
            return False

        try:
            # Load the workbook
            wb = openpyxl.load_workbook(excel_path)

            updated = False

            # Search through all sheets
            for sheet_name in wb.sheetnames:
                sheet = wb[sheet_name]

                # Find the Issue Key column (usually first column)
                # And Proposed Owner column
                issue_key_col = None
                owner_col = None

                # Check header row (row 1)
                for col_idx, cell in enumerate(sheet[1], start=1):
                    header_value = str(cell.value).lower() if cell.value else ''
                    if 'issue' in header_value and 'key' in header_value:
                        issue_key_col = col_idx
                    elif 'proposed' in header_value and 'owner' in header_value:
                        owner_col = col_idx

                if not issue_key_col or not owner_col:
                    logger.warning(f"Could not find required columns in sheet {sheet_name}")
                    continue

                # Search for the issue key and update the owner
                for row_idx in range(2, sheet.max_row + 1):
                    cell_value = sheet.cell(row=row_idx, column=issue_key_col).value
                    if str(cell_value) == issue_key:
                        sheet.cell(row=row_idx, column=owner_col).value = new_owner
                        updated = True
                        logger.info(f"Updated {issue_key} in Excel sheet {sheet_name}")
                        break

                if updated:
                    break

            if updated:
                # Save the workbook
                wb.save(excel_path)
                logger.info(f"Successfully saved updated Excel report to {excel_path.name}")
                return True
            else:
                logger.warning(f"Issue {issue_key} not found in Excel file")
                return False

        except Exception as e:
            logger.error(f"Error updating Excel file: {e}", exc_info=True)
            return False

    def get_defect_info(self, issue_key: str, report_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Get current defect information from the JSON report.

        Args:
            issue_key: The JIRA issue key
            report_id: Optional report ID. If None, uses the latest report

        Returns:
            Dictionary with defect information or None if not found
        """
        # Find the report files
        if report_id:
            json_path, _ = self.find_report_files(report_id)
        else:
            json_path, _ = self.find_latest_report_files()

        if not json_path or not json_path.exists():
            return None

        # Read the JSON file
        with open(json_path, 'r', encoding='utf-8') as f:
            report_data = json.load(f)

        # Search through all categories
        for category_name, category_data in report_data.get('categories', {}).items():
            if isinstance(category_data, dict) and 'defects' in category_data:
                for defect in category_data['defects']:
                    if defect.get('key') == issue_key or defect.get('issue_key') == issue_key:
                        return {
                            **defect,
                            'category': category_name,
                            'report_file': json_path.name
                        }

        return None
