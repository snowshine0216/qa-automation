"""
ABA ETL - Main Entry Point for Table Generation

This module serves as the main entry point for ABA ETL table generation.
It imports and orchestrates the generation of both build number and analysis ETL tables.

Author: System Generated
Created: 2025-01-03
"""

import sys
from pathlib import Path
from typing import Dict

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

from qm_app.services.aba_v2.aba_etl.analysis_etl_generator import ABAAnalysisTableGenerator


def generate_aba_analysis_table() -> Dict:
    """
    Convenience function to generate the ABA analysis temporary table.

    Returns:
        Dictionary with generation results
    """
    generator = ABAAnalysisTableGenerator()
    return generator.generate_analysis_table()


if __name__ == "__main__":
    # Command line execution
    result = generate_aba_analysis_table()

    if result['success']:
        print(f"✅ {result['message']}")
        if 'build_number_records' in result:
            print(f"\n📋 Build Number ETL Table: {result['build_number_records']:,} records")
        if 'statistics' in result:
            print("\n📊 Main ETL Table Statistics:")
            for key, value in result['statistics'].items():
                print(f"  • {key.replace('_', ' ').title()}: {value:,}")
    else:
        print(f"❌ {result['message']}")
        sys.exit(1)
