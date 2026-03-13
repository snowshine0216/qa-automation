"""
Debug Playground for QA Defects Service Models

Manual verification script for testing the data models in real-world scenarios.
Run this script to verify model instantiation and validation.

Usage:
    source .venv/bin/activate
    python qm_app/services/qa_service/qa_defects_service/debug_playground.py
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from qm_app.services.qa_service.qa_defects_service.models import (
    # Configuration Models
    QADefectsLLMConfig,
    QADefectsBatchConfig,
    QADefectsJiraConfig,
    QADefectsReportConfig,
    # LLM Models
    UserIntent,
    PRQualitySignal,
    DefectSummary,
    # Orchestration Models
    IssueCategoryBucket,
    IssueCategoryPlan,
    CategoryAnalysisResult,
    # Report Models
    RiskAssessment,
    RiskDistribution,
    RiskArea,
    TestPhase,
    FeatureReport,
    RiskMatrixRow,
)


def demo_configuration_models() -> None:
    """Demonstrate configuration model loading."""
    print("\n" + "=" * 60)
    print("Configuration Models Demo")
    print("=" * 60)

    from qm_app.services.configuration_service import get_config_service
    config_service = get_config_service()

    # Load configurations
    llm_config = QADefectsLLMConfig.from_config(config_service)
    batch_config = QADefectsBatchConfig.from_config(config_service)
    jira_config = QADefectsJiraConfig.from_config(config_service)
    report_config = QADefectsReportConfig.from_config(config_service)

    print(f"\nLLM Config:")
    print(f"  Intent Model: {llm_config.intent_model}")
    print(f"  Synthesize Model: {llm_config.synthesize_model}")

    print(f"\nBatch Config:")
    print(f"  Categorize Threshold: {batch_config.categorize_threshold}")
    print(f"  Batch Size: {batch_config.batch_size}")

    print(f"\nJira Config:")
    print(f"  Max Issues: {jira_config.max_issues}")
    print(f"  Allowed Domains: {jira_config.allowed_domains}")
    print(f"  Is strategyagile.atlassian.net allowed? {jira_config.is_domain_allowed('strategyagile.atlassian.net')}")

    print(f"\nReport Config:")
    print(f"  Output Format: {report_config.output_format}")
    print(f"  Risk Emoji for HIGH: {report_config.get_risk_emoji('HIGH')}")


def demo_user_intent() -> None:
    """Demonstrate UserIntent model."""
    print("\n" + "=" * 60)
    print("UserIntent Demo")
    print("=" * 60)

    # Feature analysis intent
    intent = UserIntent(
        intent_type="FEATURE_ANALYSIS",
        scenario="SCENARIO_1_FEATURE_LINK",
        jira_url="https://strategyagile.atlassian.net/browse/BCDA-7522",
        issue_key="BCDA-7522",
        defect_scope="OPEN",
        focus_tags=["performance", "mobile"],
        focus_context="Focus on performance regressions and mobile UX risks"
    )

    print(f"\nIntent Type: {intent.intent_type}")
    print(f"Scenario: {intent.scenario}")
    print(f"Issue Keys: {intent.issue_keys}")
    print(f"Focus Tags: {intent.focus_tags}")
    print(f"Is Valid: {intent.is_valid_intent()}")


def demo_defect_analysis() -> None:
    """Demonstrate defect analysis models."""
    print("\n" + "=" * 60)
    print("Defect Analysis Demo")
    print("=" * 60)

    # Create sample defects using DefectSummary
    defects = [
        DefectSummary(
            issue_key="BCDA-7997",
            issue_link="https://strategyagile.atlassian.net/browse/BCDA-7997",
            title="Data export fails for large datasets",
            status="In Progress",
            priority="P1",
            risk_level="HIGH",
            risk_reasoning="Systematic issue affecting core functionality",
            issue_summary="Export crashes for datasets over 10k rows",
            code_change_summary="PR #456 adds chunked processing",
            areas_to_explore=["Test export with various dataset sizes", "Memory limits"],
            test_suggestions=["Test with 10k+ rows", "Test memory usage"],
        ),
        DefectSummary(
            issue_key="BCDA-7998",
            issue_link="https://strategyagile.atlassian.net/browse/BCDA-7998",
            title="UI component rendering delay",
            status="Open",
            priority="P2",
            risk_level="MEDIUM",
            risk_reasoning="Impacts user experience but has workaround",
            issue_summary="Dashboard loads slowly",
            code_change_summary="N/A",
            areas_to_explore=["Performance profiling of dashboard"],
            test_suggestions=["Test dashboard load times"],
        ),
    ]

    # Count risk levels
    high_count = sum(1 for d in defects if d.is_high_risk())
    medium_count = sum(1 for d in defects if d.is_medium_risk())
    low_count = sum(1 for d in defects if d.is_low_risk())

    print(f"\nTotal Defects: {len(defects)}")
    print(f"High Risk: {high_count}")
    print(f"Medium Risk: {medium_count}")
    print(f"Low Risk: {low_count}")

    # Show risk matrix rows
    print("\nRisk Matrix Rows:")
    for defect in defects:
        row = RiskMatrixRow.from_defect_summary(defect)
        print(row.to_table_row())


def demo_feature_report() -> None:
    """Demonstrate feature report generation."""
    print("\n" + "=" * 60)
    print("Feature Report Demo")
    print("=" * 60)

    # Create sample report using DefectSummary
    defects = [
        DefectSummary(
            issue_key="BCDA-7997",
            issue_link="https://example.com/BCDA-7997",
            title="Critical export failure",
            status="In Progress",
            priority="P1",
            risk_level="HIGH",
            risk_reasoning="Core functionality affected",
            issue_summary="Export fails for large data",
            code_change_summary="PR in progress",
            areas_to_explore=["Data export testing"],
            test_suggestions=["Test large datasets", "Test memory limits"],
        ),
    ]

    report = FeatureReport(
        feature_id="BCDA-7522",
        feature_summary="Feature X Enhancement",
        current_status="In Progress",
        overall_risk=RiskAssessment(
            level="HIGH",
            reasoning="Multiple high-priority defects affecting core functionality"
        ),
        defects=defects,
        critical_risk_areas=[
            RiskArea(
                area_name="Data Export",
                risk_level="High",
                details="Export functionality has systematic issues",
                related_defects=["BCDA-7997"],
                test_scenarios=["Test large datasets", "Test memory limits"]
            )
        ],
        recommended_strategy_phases=[
            TestPhase(
                phase_number=1,
                name="Critical Path Testing",
                tasks=["Test core export functionality", "Verify data integrity"]
            )
        ]
    ).with_timestamp()

    print(f"\nFeature ID: {report.feature_id}")
    print(f"Status: {report.current_status}")
    print(f"Overall Risk: {report.overall_risk.to_display_string()}")
    print(f"Total Defects: {report.total_defect_count}")
    print(f"Generated At: {report.generated_at}")

    # Compute and display risk distribution
    dist = report.compute_risk_distribution()
    print(f"\nRisk Distribution:")
    print(dist.to_markdown_table())


def main() -> None:
    """Run all demos."""
    print("=" * 60)
    print("QA Defects Service - Data Models Debug Playground")
    print("=" * 60)

    try:
        demo_configuration_models()
        demo_user_intent()
        demo_defect_analysis()
        demo_feature_report()

        print("\n" + "=" * 60)
        print("✅ All demos completed successfully!")
        print("=" * 60)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
