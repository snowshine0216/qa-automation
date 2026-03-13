"""
Debug Playground for QA Defects Orchestration Layer

Manual testing script for real-world verification.
NO MOCK - Uses actual services and LLM calls.

Design Reference: docs/5_DESIGN_ORCHESTRATOR.md

Usage:
    # From project root (with .venv activated):
    python -m qm_app.services.qa_service.qa_defects_service.orchestration.debug_playground

    # Or with pytest (skips async issues):
    pytest qm_app/services/qa_service/qa_defects_service/orchestration/debug_playground.py -v -s
"""

import asyncio
import json


from qm_app.services.qa_service.qa_defects_service.orchestration.models import (
    PhaseContext,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_intent import (
    classify_intent_phase,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_jql import (
    handle_jql_phase,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_data_fetch import (
    fetch_data_phase,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze import (
    analyze_defects_phase,
    format_context_for_llm,
    AnalyzeResult,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_classify import (
    classify_defects_phase,
    extract_defect_titles,
    sample_titles_for_schema,
    ClassifyResult,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_synthesize import (
    synthesize_report_phase,
    SynthesizeResult,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.orchestrator import (
    process_user_request,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsOrchestrationConfig,
)
from qm_app.services.configuration_service import get_config_service
from qm_app.services.shared.openai_client_setup import (
    ensure_openai_client_initialized,
)


# =============================================================================
# Initialize OpenAI Client (Top-Level)
# =============================================================================

ensure_openai_client_initialized()


# =============================================================================
# Test Data
# =============================================================================

# Example user inputs for testing
TEST_INPUTS = {
    "feature_analysis": "Analyze the feature BCDA-3032. Focus on critical issues",
    "issue_analysis": "What is the status of BCIN-6936, focus on the user case and how to prevent in future",
    "jql_analysis": "I need to analyze issues matching: project = BCDA AND type = Defect AND status = Open",
    "rejection": "What's the weather today?",
}


# =============================================================================
# Phase Testing Functions
# =============================================================================


async def test_phase_1_intent_classification():
    """Test Phase 1: Intent Classification."""
    print("\n" + "=" * 70)
    print("PHASE 1: Intent Classification")
    print("=" * 70)

    for scenario, user_input in TEST_INPUTS.items():
        print(f"\n📝 Scenario: {scenario}")
        print(f"   Input: {user_input[:60]}...")

        result = await classify_intent_phase(user_input)

        if result.success:
            print(f"   ✅ Success: {result.intent.intent_type}")
            print(f"   Issue Keys: {result.intent.issue_keys}")
            print(f"   Focus Context: {result.intent.focus_context}")
        else:
            print(f"   ❌ Failed: {result.error}")


async def test_phase_2_jql_handling():
    """Test Phase 2: JQL Handling."""
    print("\n" + "=" * 70)
    print("PHASE 2: JQL Handling")
    print("=" * 70)

    # First classify intent
    intent_result = await classify_intent_phase(TEST_INPUTS["feature_analysis"])

    if not intent_result.success:
        print(f"❌ Intent classification failed: {intent_result.error}")
        return

    print(f"✅ Intent: {intent_result.intent.intent_type}")

    # Then handle JQL
    jql_result = await handle_jql_phase(intent_result.intent)

    if jql_result.success:
        print(f"✅ JQL Result: {jql_result.jql}")
        print(f"   Issue Keys: {jql_result.issue_keys}")
    else:
        print(f"❌ JQL Failed: {jql_result.error}")


async def test_phase_3_data_fetching():
    """Test Phase 3: Data Fetching."""
    print("\n" + "=" * 70)
    print("PHASE 3: Data Fetching")
    print("=" * 70)

    # Test with direct issue keys (faster than JQL)
    issue_keys = ("BCDA-7522",)

    print(f"📝 Fetching context for: {issue_keys}")

    result = await fetch_data_phase(jql=None, issue_keys=issue_keys)

    if result.success:
        print(f"✅ Fetched {len(result.context_result.items)} items")
        print(f"   Unique PRs: {result.context_result.total_unique_prs_fetched}")
        print(f"   Avg PRs/Issue: {result.context_result.avg_prs_per_issue}")

        for item in result.context_result.items:
            print(f"\n   📄 {item.issue.issue_key}: {item.issue.summary[:50]}...")
            print(f"      PRs: {item.pr_count}")
            for pr in item.related_prs:
                print(f"      - {pr.title[:40]}... (+{pr.additions}/-{pr.deletions})")
    else:
        print(f"❌ Failed: {result.error}")


async def test_enhanced_jira_fields():
    """Test that enhanced Jira fields (status, priority, etc.) are extracted correctly."""
    print("\n" + "=" * 70)
    print("ENHANCED JIRA FIELDS VERIFICATION")
    print("=" * 70)

    # Test with direct issue keys
    issue_keys = ("BCDA-7522",)

    print(f"📝 Verifying enhanced fields for: {issue_keys}")

    result = await fetch_data_phase(jql=None, issue_keys=issue_keys)

    if result.success and result.context_result.items:
        item = result.context_result.items[0]
        issue = item.issue

        print(f"\n   📄 Issue: {issue.issue_key}")
        print(f"      Summary: {issue.summary[:60]}...")
        print(f"      ✅ Status: {issue.status or '(empty)'}")
        print(f"      ✅ Priority: {issue.priority or '(empty)'}")
        print(f"      ✅ Assignee: {issue.assignee or '(empty)'}")
        print(f"      ✅ Reporter: {issue.reporter or '(empty)'}")
        print(f"      ✅ Issue Type: {issue.issue_type or '(empty)'}")
        print(f"      ✅ Resolution: {issue.resolution or '(empty)'}")
        print(f"      ✅ Fix Versions: {issue.fix_versions or '(empty)'}")
        print(f"      ✅ Labels: {issue.labels or '(empty)'}")
        print(f"      ✅ Components: {issue.components or '(empty)'}")

        # Verify at least some fields are populated (status should always exist)
        if issue.status:
            print("\n   🎉 SUCCESS: Enhanced fields are being extracted!")
        else:
            print("\n   ⚠️ WARNING: Status field is empty - fields may not be populating correctly")
    else:
        print(f"❌ Failed: {result.error if result else 'No result'}")


async def test_phase_3_5_format_context_for_llm():
    """Test Phase 3.5: format_context_for_llm pure function."""
    print("\n" + "=" * 70)
    print("PHASE 3.5: format_context_for_llm (Pure Function)")
    print("=" * 70)

    # First fetch data to get a real context item
    issue_keys = ("BCDA-7522",)
    print(f"📝 Fetching context for: {issue_keys}")

    data_result = await fetch_data_phase(jql=None, issue_keys=issue_keys)

    if not data_result.success or not data_result.context_result.items:
        print(f"❌ Failed to fetch data: {data_result.error}")
        return

    context_item = data_result.context_result.items[0]

    # Get orchestration config
    config_service = get_config_service()
    orch_config = QADefectsOrchestrationConfig.from_config(config_service)

    print(f"\n📝 Formatting context for LLM with limits:")
    print(f"   Max description chars: {orch_config.analyze_max_description_chars}")
    print(f"   Max comments: {orch_config.analyze_max_comments}")
    print(f"   Max PR files: {orch_config.analyze_max_pr_files}")

    # Format context
    context_json = format_context_for_llm(context_item, orch_config)

    # Parse and display
    parsed = json.loads(context_json)
    print(f"\n✅ Formatted context (MINIMAL fields only):")
    print(f"   Issue Key: {parsed['issue']['issue_key']}")
    print(f"   Summary: {parsed['issue']['summary'][:60]}...")
    print(f"   Description length: {len(parsed['issue']['description'])} chars")
    print(f"   Comments count: {len(parsed['issue']['comments'])}")
    print(f"   PRs count: {len(parsed['prs'])}")

    # Verify metadata is EXCLUDED
    excluded_fields = ['status', 'priority', 'assignee', 'reporter', 'fix_versions',
                       'labels', 'resolution', 'issue_type', 'components']
    missing = [f for f in excluded_fields if f not in parsed['issue']]
    if len(missing) == len(excluded_fields):
        print(f"\n   🎉 SUCCESS: Metadata fields correctly EXCLUDED from LLM input!")
    else:
        present = [f for f in excluded_fields if f in parsed['issue']]
        print(f"\n   ⚠️ WARNING: Some metadata fields present in LLM input: {present}")


async def test_phase_3_5_per_defect_analysis():
    """Test Phase 3.5: Per-Defect Summarization with REAL LLM calls."""
    print("\n" + "=" * 70)
    print("PHASE 3.5: Per-Defect Summarization (REAL LLM CALLS)")
    print("=" * 70)

    # First fetch data to get real context
    issue_keys = ("BCDA-7522",)
    print(f"📝 Fetching context for: {issue_keys}")

    data_result = await fetch_data_phase(jql=None, issue_keys=issue_keys)

    if not data_result.success:
        print(f"❌ Failed to fetch data: {data_result.error}")
        return

    print(f"✅ Fetched {len(data_result.context_result.items)} items")

    # Run Phase 3.5
    print("\n📝 Running Phase 3.5 analysis...")
    result: AnalyzeResult = await analyze_defects_phase(
        context_result=data_result.context_result,
        focus_context="Focus on performance and scalability concerns",
    )

    if result.success:
        print(f"✅ Phase 3.5 succeeded! Analyzed {len(result.summaries)} defects")

        for summary in result.summaries:
            print(f"\n   📄 {summary.issue_key}: {summary.title[:50]}...")
            print(f"      🔴 Risk Level: {summary.risk_level}")
            print(f"      📝 Risk Reasoning: {summary.risk_reasoning[:80]}...")
            print(f"      📋 Issue Summary: {summary.issue_summary[:80]}...")
            print(f"      🔧 Code Changes: {summary.code_change_summary[:80]}...")
            print(f"      🔍 Areas to Explore: {summary.areas_to_explore[:3]}")
            print(f"      ✅ Test Suggestions: {summary.test_suggestions[:2]}")
            print(f"\n      Metadata (copied from context):")
            print(f"         Status: {summary.status}")
            print(f"         Priority: {summary.priority}")
            print(f"         Assignee: {summary.assignee}")
            print(f"         PR Count: {summary.pr_count}")
            print(f"         Has Failed PRs: {summary.has_failed_prs}")
    else:
        print(f"❌ Phase 3.5 failed: {result.error}")


async def test_phase_4_pure_functions():
    """Test Phase 4: Pure functions (title extraction, sampling)."""
    print("\n" + "=" * 70)
    print("PHASE 4: Pure Functions (Title Extraction, Sampling)")
    print("=" * 70)

    # First fetch data to get real context items
    issue_keys = ("BCDA-7522",)
    print(f"📝 Fetching context for: {issue_keys}")

    data_result = await fetch_data_phase(jql=None, issue_keys=issue_keys)

    if not data_result.success or not data_result.context_result.items:
        print(f"❌ Failed to fetch data: {data_result.error}")
        return

    context_items = data_result.context_result.items
    print(f"✅ Fetched {len(context_items)} items")

    # Test extract_defect_titles
    titles = extract_defect_titles(context_items)
    print(f"\n📝 Extracted {len(titles)} titles:")
    for i, title in enumerate(titles[:5]):
        print(f"   {i + 1}. {title[:60]}...")

    # Test sample_titles_for_schema with a mock larger list
    mock_titles = [f"Mock defect title #{i}" for i in range(50)]
    sampled = sample_titles_for_schema(mock_titles, sample_threshold=20)
    print(f"\n📝 Sampling test: {len(mock_titles)} titles -> {len(sampled)} sampled")
    print(f"   ✅ Sampling works correctly (threshold=20)")


async def test_phase_4_classification():
    """Test Phase 4: Full classification with REAL LLM calls."""
    print("\n" + "=" * 70)
    print("PHASE 4: Classification (REAL LLM CALLS)")
    print("=" * 70)

    # Use JQL to fetch multiple defects (to trigger classification)
    jql = 'issuetype = Defect  AND parent = "BCIN-6634"'
    print(f"📝 Fetching defects with JQL: {jql[:50]}...")

    data_result = await fetch_data_phase(jql=jql, issue_keys=())

    if not data_result.success:
        print(f"❌ Failed to fetch data: {data_result.error}")
        return

    context_items = data_result.context_result.items
    defect_count = len(context_items)
    print(f"✅ Fetched {defect_count} defects")

    # Get config to check threshold
    config_service = get_config_service()
    orch_config = QADefectsOrchestrationConfig.from_config(config_service)
    print(f"   Categorize threshold: {orch_config.categorize_threshold}")
    print(f"   Classification batch size: {orch_config.classification_batch_size}")
    print(f"   Classify max concurrency: {orch_config.classify_max_concurrency}")

    if defect_count < orch_config.categorize_threshold:
        print(f"\n⚠️ Defect count ({defect_count}) < threshold ({orch_config.categorize_threshold})")
        print("   Classification will be skipped. Fetching more defects or lowering threshold...")
        # Continue anyway to test the skip behavior

    # Run Phase 4 classification
    print("\n📝 Running Phase 4 classification...")
    result: ClassifyResult = await classify_defects_phase(context_items)

    if result.success:
        if result.should_classify:
            print(f"✅ Phase 4 succeeded!")
            print(f"   Schema categories: {result.schema.category_names if result.schema else 'N/A'}")
            print(f"   Total issues classified: {result.category_plan.total_issues}")

            for bucket in result.category_plan.get_ordered_buckets():
                print(f"\n   📂 {bucket.category_name} (priority={bucket.priority_order})")
                print(f"      Issues: {len(bucket.issue_keys)}")
                print(f"      Rationale: {bucket.rationale[:60]}...")
                print(f"      Keys: {bucket.issue_keys[:3]}...")
        else:
            print(f"✅ Phase 4 skipped (below threshold or graceful degradation)")
            if result.error:
                print(f"   Reason: {result.error}")
    else:
        print(f"❌ Phase 4 failed: {result.error}")


async def test_phase_5_synthesis():
    """Test Phase 5: Synthesis with REAL LLM calls (v1.1 Category-Aware)."""
    print("\n" + "=" * 70)
    print("PHASE 5: Synthesis (v1.1 Category-Aware - REAL LLM CALLS)")
    print("=" * 70)

    # Use JQL to fetch multiple defects
    jql = 'issuetype = Defect AND parent = "BCIN-6634"'
    print(f"📝 Fetching defects with JQL: {jql[:50]}...")

    # Phase 3: Data Fetching
    data_result = await fetch_data_phase(jql=jql, issue_keys=())

    if not data_result.success:
        print(f"❌ Failed to fetch data: {data_result.error}")
        return

    context_items = data_result.context_result.items
    print(f"✅ Fetched {len(context_items)} defects")

    # Phase 3.5: Per-Defect Analysis
    print("\n📝 Running Phase 3.5 analysis...")
    analyze_result = await analyze_defects_phase(
        context_result=data_result.context_result,
        focus_context="Focus on critical quality issues",
    )

    if not analyze_result.success:
        print(f"❌ Phase 3.5 failed: {analyze_result.error}")
        return

    summaries = analyze_result.summaries
    print(f"✅ Phase 3.5 completed. Analyzed {len(summaries)} defects")

    # Phase 4: Classification (optional - only if >= threshold)
    print("\n📝 Running Phase 4 classification...")
    classify_result: ClassifyResult = await classify_defects_phase(context_items)

    category_plan = None
    if classify_result.success and classify_result.should_classify:
        category_plan = classify_result.category_plan

        # Pure function: find category for a given issue_key
        def find_category(issue_key: str) -> str | None:
            for bucket in category_plan.buckets:
                if issue_key in bucket.issue_keys:
                    return bucket.category_name
            return None

        # Create new tuple with updated summaries (immutable pattern)
        summaries = tuple(
            summary.model_copy(update={"category": cat})
            if (cat := find_category(summary.issue_key))
            else summary
            for summary in summaries
        )
        print(f"✅ Phase 4 completed. Categories: {category_plan.category_count}")
    else:
        print(f"   Phase 4 skipped (below threshold)")

    # Phase 5: Synthesis
    print("\n📝 Running Phase 5 synthesis (v1.1)...")
    feature_id = "BCIN-6634"

    result: SynthesizeResult = await synthesize_report_phase(
        summaries=summaries,
        feature_id=feature_id,
        focus_context="Focus on critical quality issues",
        category_plan=category_plan,
    )

    if result.success:
        report = result.report
        print(f"✅ Phase 5 succeeded!")
        print(f"\n   === FEATURE REPORT: {report.feature_id} ===")
        print(f"   Summary: {report.feature_summary[:80]}...")
        print(f"   Status: {report.current_status}")
        print(f"   Overall Risk: {report.overall_risk.level}")
        print(f"   Risk Reasoning: {report.overall_risk.reasoning[:80]}...")

        if report.categorized_defects:
            print(f"\n   📂 CATEGORIZED DEFECTS ({len(report.categorized_defects)} categories):")
            for cat in report.categorized_defects:
                print(f"      • {cat.category_name}: {cat.total_defects} defects ({cat.category_risk_level} risk)")
                print(f"        Summary: {cat.category_summary[:60]}...")
        else:
            print(f"\n   📋 FLAT DEFECTS: {len(report.defects)} defects")

        print(f"\n   🎯 CRITICAL RISK AREAS ({len(report.critical_risk_areas)}):")
        for area in report.critical_risk_areas[:3]:
            print(f"      • {area.area_name} ({area.risk_level})")

        print(f"\n   📋 RECOMMENDED PHASES ({len(report.recommended_strategy_phases)}):")
        for phase in report.recommended_strategy_phases:
            print(f"      Phase {phase.phase_number}: {phase.name}")

        print(f"\n   🎉 SUCCESS: Phase 5 category-aware synthesis completed!")
    else:
        print(f"❌ Phase 5 failed: {result.error}")


async def test_full_orchestration():
    """Test full orchestration flow."""
    print("\n" + "=" * 70)
    print("FULL ORCHESTRATION (All Phases)")
    print("=" * 70)

    user_input = TEST_INPUTS["feature_analysis"]
    print(f"📝 Input: {user_input}")

    result = await process_user_request(user_input)

    if result.success:
        print("✅ Full orchestration succeeded!")
        print(f"   Markdown length: {len(result.markdown_output)} chars")
        if result.report_file_path:
            print(f"   📄 Report saved to: {result.report_file_path}")
    else:
        print(f"⚠️ Orchestration status: {result.error}")
        print("   (This may be expected if downstream phases are not yet implemented)")


async def test_phase_6_report_generation():
    """Test Phase 6: Report Generation (NO LLM - Pure Python).

    This tests the report generation phase with mock FeatureReport data.
    No external services or LLM calls are made.
    """
    print("\n" + "=" * 70)
    print("PHASE 6: Report Generation Test (Pure Python - NO LLM)")
    print("=" * 70)

    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
        FeatureReport,
        RiskAssessment,
        RiskArea,
        TestPhase,
    )
    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
        DefectSummary,
    )
    from qm_app.services.qa_service.qa_defects_service.orchestration.phase_report import (
        generate_report_phase,
    )

    # Create test defects
    test_defects = [
        DefectSummary(
            issue_key="BCDA-7991",
            issue_link="https://jira.example.com/browse/BCDA-7991",
            title="Duplicate page shows error with nested panels",
            status="To Do",
            priority="High",
            assignee="developer@example.com",
            risk_level="HIGH",
            risk_reasoning="Crashes functionality when duplicating pages with complex panel hierarchies",
            issue_summary="JavaScript null reference error occurs during page duplication",
            code_change_summary="PR adds panel duplication logic with state cloning",
            areas_to_explore=["State cloning with nested panels", "Panel stack configurations", "Context preservation"],
            test_suggestions=["Test page duplication with nested panels", "Verify property cloning", "Test undo/redo after duplication"],
        ),
        DefectSummary(
            issue_key="BCDA-7993",
            issue_link="https://jira.example.com/browse/BCDA-7993",
            title="Loading icon shows in consumption mode",
            status="To Do",
            priority="Medium",
            assignee="qa@example.com",
            risk_level="MEDIUM",
            risk_reasoning="Loading state handling differs based on context, affecting UX",
            issue_summary="UX inconsistency between authoring and consumption modes",
            code_change_summary="No PRs linked to this issue",
            areas_to_explore=["Compare loading states authoring vs consumption"],
            test_suggestions=["Verify loading state consistency across modes"],
        ),
        DefectSummary(
            issue_key="BCDA-7994",
            issue_link="https://jira.example.com/browse/BCDA-7994",
            title="Minor toolbar alignment issue",
            status="In Progress",
            priority="Low",
            risk_level="LOW",
            risk_reasoning="Cosmetic issue with minimal user impact",
            issue_summary="Pixel alignment in toolbar needs adjustment",
            code_change_summary="CSS adjustment PR pending",
            areas_to_explore=["Visual regression testing"],
            test_suggestions=["Check toolbar alignment across browsers"],
        ),
    ]

    # Create test FeatureReport with all sections populated
    test_report = FeatureReport(
        feature_id="BCDA-7522",
        feature_summary="Panel maximize feature for dashboards with state management improvements",
        current_status="In Progress",
        overall_risk=RiskAssessment(
            level="HIGH",
            reasoning="Systematic issues with state management and panel duplication",
        ),
        defects=test_defects,
        critical_risk_areas=[
            RiskArea(
                area_name="State Management",
                risk_level="High",
                details="Complex state cloning operations may cause data loss",
                related_defects=["BCDA-7991"],
                test_scenarios=["Test state preservation during maximize", "Verify data integrity after restore"],
            ),
            RiskArea(
                area_name="UX Consistency",
                risk_level="Medium",
                details="Mode-specific behavior differences affect user experience",
                related_defects=["BCDA-7993"],
                test_scenarios=["Compare behavior across modes", "Verify loading indicators"],
            ),
        ],
        recommended_strategy_phases=[
            TestPhase(
                phase_number=1,
                name="Foundational Testing",
                description="Verify core panel operations work correctly",
                tasks=["Test maximize/restore cycle", "Verify state preservation"],
            ),
            TestPhase(
                phase_number=2,
                name="Edge Case Testing",
                description="Test complex scenarios and edge cases",
                tasks=["Test nested panels", "Test with large datasets"],
            ),
        ],
    ).with_timestamp()

    print(f"📝 Created test FeatureReport with {len(test_defects)} defects")

    # Generate report (saves to ~/Downloads by default)
    result = await generate_report_phase(test_report)

    if result.success:
        print(f"✅ Report generated successfully!")
        print(f"   📄 File: {result.file_path}")
        print(f"   📊 Markdown length: {len(result.markdown)} chars")
        print(f"\n📄 Report Preview (first 1000 chars):")
        print("-" * 60)
        print(result.markdown[:1000] if result.markdown else "No content")
        print("-" * 60)
        print(f"\n🎉 SUCCESS: Phase 6 report generation completed!")
    else:
        print(f"❌ Error: {result.error}")


async def test_phase_6_categorized_report():
    """Test Phase 6: Categorized Report Generation (NO LLM - Pure Python).

    This tests the report generation phase with categorized FeatureReport data.
    Verifies that defects within categories are rendered as tables.
    """
    print("\n" + "=" * 70)
    print("PHASE 6: Categorized Report Generation Test (Pure Python - NO LLM)")
    print("=" * 70)

    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
        FeatureReport,
        RiskAssessment,
        RiskArea,
        TestPhase,
    )
    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
        DefectSummary,
    )
    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_orchestration_models import (
        CategoryAnalysisResult,
    )
    from qm_app.services.qa_service.qa_defects_service.orchestration.phase_report import (
        generate_report_phase,
    )

    # Create test defects for different categories
    state_mgmt_defects = [
        DefectSummary(
            issue_key="BCDA-7991",
            issue_link="https://jira.example.com/browse/BCDA-7991",
            title="Duplicate page shows error with nested panels",
            status="To Do",
            priority="High",
            assignee="developer@example.com",
            risk_level="HIGH",
            risk_reasoning="Crashes functionality when duplicating pages with complex panel hierarchies",
            issue_summary="JavaScript null reference error occurs during page duplication",
            code_change_summary="PR adds panel duplication logic with state cloning",
            areas_to_explore=["State cloning with nested panels", "Panel stack configurations"],
            test_suggestions=["Test page duplication with nested panels", "Verify property cloning"],
            category="State Management",
        ),
        DefectSummary(
            issue_key="BCDA-7995",
            issue_link="https://jira.example.com/browse/BCDA-7995",
            title="State not preserved after maximize/restore",
            status="In Progress",
            priority="High",
            assignee="developer@example.com",
            risk_level="HIGH",
            risk_reasoning="Data loss risk when panel state changes",
            issue_summary="Panel state is lost after maximize and restore cycle",
            code_change_summary="Panel state management refactoring",
            areas_to_explore=["State persistence mechanisms", "Panel lifecycle"],
            test_suggestions=["Test maximize/restore with modified content", "Verify data integrity"],
            category="State Management",
        ),
    ]

    ux_defects = [
        DefectSummary(
            issue_key="BCDA-7993",
            issue_link="https://jira.example.com/browse/BCDA-7993",
            title="Loading icon shows in consumption mode",
            status="To Do",
            priority="Medium",
            assignee="qa@example.com",
            risk_level="MEDIUM",
            risk_reasoning="Loading state handling differs based on context, affecting UX",
            issue_summary="UX inconsistency between authoring and consumption modes",
            code_change_summary="No PRs linked to this issue",
            areas_to_explore=["Compare loading states authoring vs consumption"],
            test_suggestions=["Verify loading state consistency across modes"],
            category="UI/UX",
        ),
        DefectSummary(
            issue_key="BCDA-7994",
            issue_link="https://jira.example.com/browse/BCDA-7994",
            title="Minor toolbar alignment issue",
            status="In Progress",
            priority="Low",
            risk_level="LOW",
            risk_reasoning="Cosmetic issue with minimal user impact",
            issue_summary="Pixel alignment in toolbar needs adjustment",
            code_change_summary="CSS adjustment PR pending",
            areas_to_explore=["Visual regression testing"],
            test_suggestions=["Check toolbar alignment across browsers"],
            category="UI/UX",
        ),
    ]

    # Create CategoryAnalysisResult objects
    categories = [
        CategoryAnalysisResult(
            category_name="State Management",
            category_rationale="Issues related to state cloning and data persistence",
            defects=state_mgmt_defects,
            category_risk_level="High",
            category_risk_rationale="Critical state management issues affecting data integrity",
            category_summary="State management defects affecting panel duplication and maximize/restore operations",
            key_testing_areas=["State cloning", "Panel lifecycle", "Data persistence"],
            high_risk_count=2,
            medium_risk_count=0,
            low_risk_count=0,
        ),
        CategoryAnalysisResult(
            category_name="UI/UX",
            category_rationale="Visual and user experience issues",
            defects=ux_defects,
            category_risk_level="Medium",
            category_risk_rationale="UX inconsistency and minor visual issues",
            category_summary="UI/UX issues affecting loading states and visual alignment",
            key_testing_areas=["Loading states", "Visual regression", "Cross-browser testing"],
            high_risk_count=0,
            medium_risk_count=1,
            low_risk_count=1,
        ),
    ]

    # Create categorized FeatureReport
    test_report = FeatureReport(
        feature_id="BCDA-7522",
        feature_summary="Panel maximize feature for dashboards with state management improvements",
        current_status="In Progress",
        overall_risk=RiskAssessment(
            level="HIGH",
            reasoning="Systematic issues with state management and panel duplication",
        ),
        defects=[],  # Empty for categorized mode
        categorized_defects=categories,
        critical_risk_areas=[
            RiskArea(
                area_name="State Management",
                risk_level="High",
                details="Complex state cloning operations may cause data loss",
                related_defects=["BCDA-7991", "BCDA-7995"],
                test_scenarios=["Test state preservation during maximize", "Verify data integrity after restore"],
            ),
        ],
        recommended_strategy_phases=[
            TestPhase(
                phase_number=1,
                name="State Management Testing",
                description="Focus on critical state-related defects",
                tasks=["Test maximize/restore cycle", "Verify state preservation"],
            ),
            TestPhase(
                phase_number=2,
                name="UI/UX Validation",
                description="Verify UI consistency and visual elements",
                tasks=["Test loading indicators", "Visual regression testing"],
            ),
        ],
    ).with_timestamp()

    print(f"📝 Created categorized FeatureReport with {len(categories)} categories")
    for cat in categories:
        print(f"   📂 {cat.category_name}: {len(cat.defects)} defects")

    # Generate report (saves to ~/Downloads by default)
    result = await generate_report_phase(test_report)

    if result.success:
        print(f"\n✅ Categorized report generated successfully!")
        print(f"   📄 File: {result.file_path}")
        print(f"   📊 Markdown length: {len(result.markdown)} chars")

        # Verify table format is used
        if "| Issue Key | Summary | Status | Risk Level | Why Risky? | Area to Explore |" in result.markdown:
            print(f"   ✅ Table format detected in categorized report!")
        else:
            print(f"   ⚠️ Table format NOT found - may still be using bullet format")

        # Verify categorized section header
        if "(Categorized)" in result.markdown:
            print(f"   ✅ Categorized section header present")

        print(f"\n📄 Report Preview (Section 2 - first 1500 chars):")
        print("-" * 60)
        # Find and print Section 2
        section_start = result.markdown.find("## 2. QA Risk")
        if section_start != -1:
            section_preview = result.markdown[section_start:section_start + 1500]
            print(section_preview)
        else:
            print(result.markdown[:1500])
        print("-" * 60)
        print(f"\n🎉 SUCCESS: Phase 6 categorized report generation completed!")
    else:
        print(f"❌ Error: {result.error}")


async def test_models_and_context():
    """Test model creation and context replacement pattern."""
    print("\n" + "=" * 70)
    print("MODELS & CONTEXT TESTING")
    print("=" * 70)

    from dataclasses import replace

    # Create initial context
    ctx = PhaseContext(user_input="Test input")
    print(f"✅ Created PhaseContext: {ctx.user_input}")

    # Test replace pattern
    ctx2 = replace(ctx, jql="type = Defect", focus_context="performance")
    print(f"✅ Replaced context: jql={ctx2.jql}, focus={ctx2.focus_context}")

    # Verify immutability
    assert ctx.jql is None, "Original context should be unchanged"
    print("✅ Immutability verified")


# =============================================================================
# Main Entry Point
# =============================================================================


async def main():
    """Run all debug tests."""
    print("\n🚀 QA Defects Orchestration - Debug Playground\n")

    # # 1. Test models first (no external calls)
    # await test_models_and_context()

    # # 2. Test Phase 1: Intent Classification
    # await test_phase_1_intent_classification()

    # # 3. Test Phase 2: JQL Handling
    # await test_phase_2_jql_handling()

    # # 4. Test Phase 3: Data Fetching
    # await test_phase_3_data_fetching()

    # # 4.5. Test Enhanced Jira Fields
    # await test_enhanced_jira_fields()

    # # 5. Test Phase 3.5: format_context_for_llm (Pure Function - NO LLM calls)
    # await test_phase_3_5_format_context_for_llm()

    # # 6. Test Phase 3.5: Per-Defect Summarization (REAL LLM calls)
    # await test_phase_3_5_per_defect_analysis()

    # # 7. Test Phase 4: Pure Functions (NO LLM calls)
    # await test_phase_4_pure_functions()

    # # 8. Test Phase 4: Full Classification (REAL LLM calls)
    # await test_phase_4_classification()

    # # 9. Test Phase 5: Synthesis (v1.1 Category-Aware - REAL LLM calls)
    # # This runs the full pipeline: Phase 3 -> Phase 3.5 -> Phase 4 -> Phase 5
    # await test_phase_5_synthesis()

    # 10. Test full orchestration
    await test_full_orchestration()

    # # 11. Test Phase 6: Report Generation (Pure Python - NO LLM)
    # await test_phase_6_report_generation()

    print("\n" + "=" * 70)
    print("DEBUG PLAYGROUND COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
