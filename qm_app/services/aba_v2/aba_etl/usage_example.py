"""
Usage Example for ABA ETL Temporary Table Generator

This script demonstrates how to use the ABA analysis temporary table generator.
"""

import sys
import os
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

from qm_app.services.aba_v2.aba_etl import generate_aba_analysis_table, ABAAnalysisTableGenerator


def example_basic_usage():
    """
    Example of basic usage with the convenience function.
    """
    print("🚀 Generating ABA analysis temporary table...")

    result = generate_aba_analysis_table()

    if result['success']:
        print(f"✅ {result['message']}")
        print(f"📊 Records inserted: {result['records_inserted']:,}")

        if 'statistics' in result:
            print("\n📈 Detailed Statistics:")
            stats = result['statistics']
            print(f"  • Total Records: {stats.get('total_records', 0):,}")
            print(f"  • Unique Test Results: {stats.get('unique_test_results', 0):,}")
            print(f"  • Unique Notes: {stats.get('unique_notes', 0):,}")
            print(f"  • Records with Analysis: {stats.get('records_with_analysis', 0):,}")
            print(f"  • Records without Analysis: {stats.get('records_without_analysis', 0):,}")

        print(f"\n💡 You can now query the table: {result['table_name']}")
    else:
        print(f"❌ Error: {result['message']}")


def example_advanced_usage():
    """
    Example of advanced usage with the class directly.
    """
    print("🔧 Advanced usage with ABAAnalysisTableGenerator class...")

    generator = ABAAnalysisTableGenerator()

    try:
        # You can customize the temp table name if needed
        # generator.temp_table_name = "custom_tmp_table_name"

        # Generate the table
        result = generator.generate_analysis_table()

        if result['success']:
            print(f"✅ {result['message']}")

            # Get additional statistics
            stats = generator.get_table_statistics()
            print(f"\n📊 Table Statistics:")
            for key, value in stats.items():
                print(f"  • {key.replace('_', ' ').title()}: {value:,}")

        else:
            print(f"❌ Error: {result['message']}")

    except Exception as e:
        print(f"❌ Unexpected error: {str(e)}")


def example_query_temp_table():
    """
    Example of how to query the generated temporary table.
    """
    from django.db import connection

    print("🔍 Example queries for the temporary table...")

    queries = {
        "Sample Records": """
            SELECT 
                test_result_id, 
                individual_note_id, 
                note_title, 
                category_type,
                build_number
            FROM qm_app_aba_etl_table 
            WHERE individual_note_id IS NOT NULL 
            LIMIT 5
        """,

        "Category Distribution": """
            SELECT 
                category_type, 
                COUNT(*) as count 
            FROM qm_app_aba_etl_table 
            WHERE category_type IS NOT NULL 
            GROUP BY category_type 
            ORDER BY count DESC
        """,

        "Top Build Numbers": """
            SELECT 
                build_number, 
                COUNT(DISTINCT test_result_id) as test_count,
                COUNT(*) as total_records
            FROM qm_app_aba_etl_table 
            GROUP BY build_number 
            ORDER BY build_number DESC 
            LIMIT 10
        """
    }

    try:
        with connection.cursor() as cursor:
            for query_name, query in queries.items():
                print(f"\n📋 {query_name}:")
                cursor.execute(query)
                results = cursor.fetchall()

                if results:
                    # Print column headers
                    columns = [desc[0] for desc in cursor.description]
                    print(f"  {' | '.join(columns)}")
                    print(f"  {'-' * (len(' | '.join(columns)))}")

                    # Print first few rows
                    for row in results[:5]:  # Limit to first 5 rows for display
                        formatted_row = []
                        for value in row:
                            if value is None:
                                formatted_row.append('NULL')
                            elif isinstance(value, str) and len(value) > 30:
                                formatted_row.append(value[:27] + '...')
                            else:
                                formatted_row.append(str(value))
                        print(f"  {' | '.join(formatted_row)}")

                    if len(results) > 5:
                        print(f"  ... and {len(results) - 5} more rows")
                else:
                    print("  No results found")

    except Exception as e:
        print(f"❌ Error querying temporary table: {str(e)}")
        print("💡 Make sure to run the table generation first!")


if __name__ == "__main__":
    print("🎯 ABA ETL Temporary Table Generator - Usage Examples\n")

    # Example 1: Basic usage
    example_basic_usage()
    print("\n" + "=" * 60 + "\n")

    # Example 2: Advanced usage
    example_advanced_usage()
    print("\n" + "=" * 60 + "\n")

    # Example 3: Query examples
    example_query_temp_table()
