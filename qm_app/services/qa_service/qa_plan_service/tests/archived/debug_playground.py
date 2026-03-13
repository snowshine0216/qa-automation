"""
Debug Playground for QA Plan Service

This is a manual verification script to test the QA Plan Service package initialization
and configuration loading. Run this script to verify that the project is correctly set up.

Usage:
    python qm_app/services/qa_service/qa_plan_service/tests/debug_playground.py

Stages Covered:
    - Stage 0.1: Project Structure Setup
    - Stage 0.2: Configuration Service
"""

import sys
from pathlib import Path


# =============================================================================
# Stage 0.1: Project Structure Verification
# =============================================================================

def verify_imports():
    """Verify all packages can be imported."""
    print("=" * 80)
    print("Testing Package Imports")
    print("=" * 80)

    import_tests = [
        ("Main Package", "qm_app.services.qa_service.qa_plan_service"),
        ("Agents Package", "qm_app.services.qa_service.qa_plan_service.agents"),
        ("Orchestration Package", "qm_app.services.qa_service.qa_plan_service.orchestration"),
        ("Storage Package", "qm_app.services.qa_service.qa_plan_service.storage"),
        ("Models Package", "qm_app.services.qa_service.qa_plan_service.models"),
        ("Tools Package", "qm_app.services.qa_service.qa_plan_service.tools"),
        ("Config Package", "qm_app.services.qa_service.qa_plan_service.config"),
    ]

    for name, module_path in import_tests:
        try:
            __import__(module_path)
            print(f"✅ {name:25s} | {module_path}")
        except Exception as e:
            print(f"❌ {name:25s} | {module_path}")
            print(f"   Error: {e}")
            return False

    print()
    return True


def verify_version_info():
    """Verify package version information."""
    print("=" * 80)
    print("Package Version Information")
    print("=" * 80)

    from qm_app.services.qa_service.qa_plan_service import __version__, __author__

    print(f"Version: {__version__}")
    print(f"Author:  {__author__}")
    print()
    return True


def verify_dependencies():
    """Verify critical dependencies are installed."""
    print("=" * 80)
    print("Dependency Verification")
    print("=" * 80)

    dependencies = [
        ("Django", "django"),
        ("Pydantic", "pydantic"),
        ("SQLAlchemy", "sqlalchemy"),
        ("AsyncPG", "asyncpg"),
        ("HTTPX", "httpx"),
        ("AIOFiles", "aiofiles"),
        ("Jinja2", "jinja2"),
        ("OpenAI Agents SDK", "agents"),
        ("Tavily Python", "tavily"),
    ]

    all_ok = True
    for name, package in dependencies:
        try:
            mod = __import__(package)
            version = getattr(mod, "__version__", "unknown")
            print(f"✅ {name:25s} | v{version}")
        except ImportError:
            print(f"❌ {name:25s} | NOT INSTALLED")
            all_ok = False

    print()
    return all_ok


def verify_directory_structure():
    """Verify all expected directories exist."""
    print("=" * 80)
    print("Directory Structure Verification")
    print("=" * 80)

    package_root = Path(__file__).parent.parent

    expected_dirs = [
        "agents",
        "orchestration",
        "storage",
        "models",
        "tools",
        "config",
        "tests",
        "docs",
    ]

    all_exist = True
    for dir_name in expected_dirs:
        dir_path = package_root / dir_name
        if dir_path.is_dir():
            print(f"✅ {dir_name:25s} | {dir_path}")
        else:
            print(f"❌ {dir_name:25s} | NOT FOUND")
            all_exist = False

    print()
    return all_exist


def verify_prompt_templates():
    """Verify prompt templates directory is accessible."""
    print("=" * 80)
    print("Prompt Templates Verification")
    print("=" * 80)

    package_root = Path(__file__).parent.parent
    services_dir = package_root.parent.parent
    prompts_dir = services_dir / "prompt_templates" / "prompt_template_files" / "qa_plan_prompt"

    if prompts_dir.exists() and prompts_dir.is_dir():
        print(f"✅ Prompt templates directory: {prompts_dir}")

        # List any existing prompt files
        prompt_files = list(prompts_dir.glob("*.yaml"))
        if prompt_files:
            print(f"   Found {len(prompt_files)} prompt template file(s):")
            for prompt_file in prompt_files:
                print(f"   - {prompt_file.name}")
        else:
            print("   (No prompt files created yet - this is expected for Stage 0.1)")
    else:
        print(f"❌ Prompt templates directory NOT FOUND: {prompts_dir}")
        return False

    print()
    return True


def verify_readme():
    """Verify README exists and has content."""
    print("=" * 80)
    print("README Verification")
    print("=" * 80)

    package_root = Path(__file__).parent.parent
    readme = package_root / "README.md"

    if readme.exists():
        size = readme.stat().st_size
        print(f"✅ README.md exists ({size} bytes)")

        # Show first few lines
        with readme.open("r") as f:
            lines = f.readlines()[:5]
            print("\n   First few lines:")
            for line in lines:
                print(f"   {line.rstrip()}")
    else:
        print("❌ README.md NOT FOUND")
        return False

    print()
    return True


# =============================================================================
# Stage 0.2: Configuration Service Verification
# =============================================================================

def verify_config_yaml_file():
    """Verify the qa_plan_service.yaml config file exists and can be loaded."""
    print("=" * 80)
    print("Configuration YAML File Verification")
    print("=" * 80)

    from qm_app.services.configuration_service import get_config_service

    config_service = get_config_service()
    config_data = config_service.get_config("qa_plan_service")

    if config_data is None:
        print("❌ qa_plan_service.yaml not found or could not be loaded")
        return False

    print("✅ qa_plan_service.yaml loaded successfully")

    # Verify expected sections
    expected_sections = [
        "session", "intent", "url_validation", "design_docs",
        "research", "synthesis", "refactor", "artifact_storage",
        "output", "defect_integration"
    ]

    qa_plan = config_data.get("qa_plan", {})
    for section in expected_sections:
        if section in qa_plan:
            print(f"   ✅ Section '{section}' present")
        else:
            print(f"   ⚠️  Section '{section}' missing (will use defaults)")

    print()
    return True


def verify_config_models_import():
    """Verify all configuration models can be imported."""
    print("=" * 80)
    print("Configuration Models Import Verification")
    print("=" * 80)

    try:
        from qm_app.services.qa_service.qa_plan_service.config import (
            SessionConfig,
            IntentConfig,
            URLValidationConfig,
            FigmaAPIConfig,
            ConfluenceAPIConfig,
            DesignDocsConfig,
            ResearchConfig,
            SynthesisConfig,
            RefactorConfig,
            LocalStorageConfig,
            RAGStorageConfig,
            ArtifactStorageConfig,
            OutputConfig,
            DefectIntegrationConfig,
            QAPlanServiceConfig,
        )
        print("✅ All configuration models imported successfully")
        print(f"   - SessionConfig: {SessionConfig.__name__}")
        print(f"   - IntentConfig: {IntentConfig.__name__}")
        print(f"   - URLValidationConfig: {URLValidationConfig.__name__}")
        print(f"   - FigmaAPIConfig: {FigmaAPIConfig.__name__}")
        print(f"   - ConfluenceAPIConfig: {ConfluenceAPIConfig.__name__}")
        print(f"   - DesignDocsConfig: {DesignDocsConfig.__name__}")
        print(f"   - ResearchConfig: {ResearchConfig.__name__}")
        print(f"   - SynthesisConfig: {SynthesisConfig.__name__}")
        print(f"   - RefactorConfig: {RefactorConfig.__name__}")
        print(f"   - LocalStorageConfig: {LocalStorageConfig.__name__}")
        print(f"   - RAGStorageConfig: {RAGStorageConfig.__name__}")
        print(f"   - ArtifactStorageConfig: {ArtifactStorageConfig.__name__}")
        print(f"   - OutputConfig: {OutputConfig.__name__}")
        print(f"   - DefectIntegrationConfig: {DefectIntegrationConfig.__name__}")
        print(f"   - QAPlanServiceConfig: {QAPlanServiceConfig.__name__}")
        print()
        return True
    except ImportError as e:
        print(f"❌ Failed to import configuration models: {e}")
        return False


def verify_config_loading():
    """Verify full configuration can be loaded."""
    print("=" * 80)
    print("Full Configuration Loading Verification")
    print("=" * 80)

    from qm_app.services.configuration_service import get_config_service
    from qm_app.services.qa_service.qa_plan_service.config import QAPlanServiceConfig

    config_service = get_config_service()

    try:
        config = QAPlanServiceConfig.from_config(config_service)
        print("✅ Full configuration loaded successfully")
        print()
        print("   Configuration Values:")
        print(f"   - Session max_history_messages: {config.session.max_history_messages}")
        print(f"   - Session timeout_hours: {config.session.session_timeout_hours}")
        print(f"   - Intent model: {config.intent.model}")
        print(f"   - Synthesis model: {config.synthesis.model}")
        print(f"   - Synthesis streaming: {config.synthesis.streaming_enabled}")
        print(f"   - Refactor model: {config.refactor.model}")
        print(f"   - Refactor max_iterations: {config.refactor.max_iterations}")
        print(f"   - Storage mode: {config.artifact_storage.mode}")
        print(f"   - Storage base_path: {config.artifact_storage.local.base_path}")
        print(f"   - Output format: {config.output.default_format}")
        print(f"   - Defect integration enabled: {config.defect_integration.enabled}")
        print()
        return True
    except Exception as e:
        print(f"❌ Failed to load configuration: {e}")
        return False


def verify_url_validation():
    """Verify URL whitelist validation works correctly."""
    print("=" * 80)
    print("URL Validation Verification")
    print("=" * 80)

    from qm_app.services.configuration_service import get_config_service
    from qm_app.services.qa_service.qa_plan_service.config import URLValidationConfig

    config_service = get_config_service()
    url_config = URLValidationConfig.from_config(config_service)

    print(f"   Whitelist patterns: {url_config.whitelist}")
    print()

    # Test whitelisted domains
    allowed_domains = [
        "strategyagile.atlassian.net",
        "github.com",
        "figma.com",
        "www.figma.com",
    ]

    # Test blocked domains
    blocked_domains = [
        "evil.com",
        "malicious.org",
        "localhost",
    ]

    all_passed = True

    print("   Allowed Domains:")
    for domain in allowed_domains:
        is_allowed = url_config.is_domain_allowed(domain)
        status = "✅" if is_allowed else "❌"
        print(f"   {status} {domain}: {is_allowed}")
        if not is_allowed:
            all_passed = False

    print()
    print("   Blocked Domains:")
    for domain in blocked_domains:
        is_allowed = url_config.is_domain_allowed(domain)
        status = "✅" if not is_allowed else "❌"  # Blocked should be False
        print(f"   {status} {domain}: {is_allowed}")
        if is_allowed:
            all_passed = False

    print()
    return all_passed


def verify_config_immutability():
    """Verify that configuration objects are immutable (frozen)."""
    print("=" * 80)
    print("Configuration Immutability Verification")
    print("=" * 80)

    from qm_app.services.qa_service.qa_plan_service.config import SessionConfig

    config = SessionConfig(
        max_history_messages=50,
        session_timeout_hours=24,
    )

    try:
        config.max_history_messages = 100
        print("❌ Configuration is mutable (should be frozen)")
        return False
    except AttributeError:
        print("✅ Configuration is immutable (frozen dataclass)")
        print()
        return True


# =============================================================================
# Stage 0.3: Artifact Storage Service Verification
# =============================================================================

def verify_storage_imports():
    """Verify all storage module imports."""
    print("=" * 80)
    print("Storage Module Imports Verification")
    print("=" * 80)

    try:
        from qm_app.services.qa_service.qa_plan_service.storage import (
            ArtifactStorageService,
            ArtifactSearchResult,
            LocalFileStorageService,
            ArtifactStorageFactory,
            DocumentType,
            VALID_DOCUMENT_TYPES,
            validate_document_type,
            ArtifactMetadata,
            SessionMetadata,
        )
        print("✅ All storage components imported successfully")
        print(f"   - ArtifactStorageService: {ArtifactStorageService.__name__}")
        print(f"   - LocalFileStorageService: {LocalFileStorageService.__name__}")
        print(f"   - ArtifactStorageFactory: {ArtifactStorageFactory.__name__}")
        print(f"   - DocumentType: {DocumentType}")
        print(f"   - VALID_DOCUMENT_TYPES: {VALID_DOCUMENT_TYPES}")
        print()
        return True
    except ImportError as e:
        print(f"❌ Failed to import storage components: {e}")
        return False


def verify_document_type_validation():
    """Verify document type validation works correctly."""
    print("=" * 80)
    print("Document Type Validation Verification")
    print("=" * 80)

    from qm_app.services.qa_service.qa_plan_service.storage import (
        validate_document_type,
        VALID_DOCUMENT_TYPES,
    )

    print(f"   Valid document types: {sorted(VALID_DOCUMENT_TYPES)}")
    print()

    # Test valid types
    all_passed = True
    print("   Valid Type Tests:")
    for doc_type in ["background", "design", "qa_plan", "review"]:
        try:
            result = validate_document_type(doc_type)
            print(f"   ✅ '{doc_type}' -> {result}")
        except ValueError as e:
            print(f"   ❌ '{doc_type}' failed: {e}")
            all_passed = False

    # Test invalid type
    print()
    print("   Invalid Type Test:")
    try:
        validate_document_type("invalid_type")
        print("   ❌ 'invalid_type' should have raised ValueError")
        all_passed = False
    except ValueError:
        print("   ✅ 'invalid_type' correctly raised ValueError")

    print()
    return all_passed


def verify_storage_factory():
    """Verify storage factory creates correct implementations."""
    print("=" * 80)
    print("Storage Factory Verification")
    print("=" * 80)

    from qm_app.services.qa_service.qa_plan_service.config import (
        ArtifactStorageConfig,
        LocalStorageConfig,
    )
    from qm_app.services.qa_service.qa_plan_service.storage import (
        ArtifactStorageFactory,
        LocalFileStorageService,
    )

    # Create local config
    local_config = LocalStorageConfig(base_path="output/qa_plans")
    storage_config = ArtifactStorageConfig(
        mode="local",
        local=local_config,
        rag=None,
    )

    # Test factory
    try:
        storage = ArtifactStorageFactory.create(storage_config)
        if isinstance(storage, LocalFileStorageService):
            print("✅ Factory created LocalFileStorageService correctly")
            print(f"   Base path: {storage.base_path}")
        else:
            print(f"❌ Factory created wrong type: {type(storage)}")
            return False
    except Exception as e:
        print(f"❌ Factory creation failed: {e}")
        return False

    # Test RAG mode raises NotImplementedError
    rag_config = ArtifactStorageConfig(
        mode="rag",
        local=local_config,
        rag=None,
    )
    try:
        ArtifactStorageFactory.create(rag_config)
        print("❌ RAG mode should raise NotImplementedError")
        return False
    except NotImplementedError:
        print("✅ RAG mode correctly raises NotImplementedError")

    print()
    return True


async def verify_storage_operations():
    """Verify storage save/load operations work correctly."""
    print("=" * 80)
    print("Storage Operations Verification (Async)")
    print("=" * 80)

    import tempfile
    from pathlib import Path
    from qm_app.services.qa_service.qa_plan_service.config import LocalStorageConfig
    from qm_app.services.qa_service.qa_plan_service.storage import LocalFileStorageService

    # Create temp directory for testing
    with tempfile.TemporaryDirectory() as tmp_dir:
        config = LocalStorageConfig(base_path=tmp_dir)
        storage = LocalFileStorageService(config)

        session_id = "test-session-123"
        content = "# QA Plan\n\nThis is a test QA plan."

        # Test save
        try:
            path = await storage.save_artifact(
                session_id=session_id,
                stage="synthesis",
                document_type="qa_plan",
                content=content,
                metadata={"user_id": "test-user"},
            )
            print(f"✅ Save artifact succeeded: {path}")
        except Exception as e:
            print(f"❌ Save artifact failed: {e}")
            return False

        # Test artifact exists
        try:
            exists = await storage.artifact_exists(session_id, "qa_plan")
            if exists:
                print("✅ Artifact exists check passed")
            else:
                print("❌ Artifact should exist but doesn't")
                return False
        except Exception as e:
            print(f"❌ Artifact exists check failed: {e}")
            return False

        # Test load
        try:
            loaded = await storage.load_artifact(session_id, "qa_plan")
            if loaded == content:
                print("✅ Load artifact succeeded (content matches)")
            else:
                print("❌ Loaded content doesn't match original")
                return False
        except Exception as e:
            print(f"❌ Load artifact failed: {e}")
            return False

        # Test get size
        try:
            size = await storage.get_artifact_size(session_id, "qa_plan")
            expected_size = len(content.encode('utf-8'))
            if size == expected_size:
                print(f"✅ Get artifact size succeeded: {size} bytes")
            else:
                print(f"❌ Size mismatch: {size} != {expected_size}")
                return False
        except Exception as e:
            print(f"❌ Get artifact size failed: {e}")
            return False

        # Test list artifacts
        try:
            artifacts = await storage.list_session_artifacts(session_id)
            if "qa_plan" in artifacts:
                print(f"✅ List artifacts succeeded: {artifacts}")
            else:
                print(f"❌ qa_plan not in artifacts: {artifacts}")
                return False
        except Exception as e:
            print(f"❌ List artifacts failed: {e}")
            return False

        # Test streaming
        try:
            chunks = []
            async for chunk in storage.load_artifact_stream(session_id, "qa_plan"):
                chunks.append(chunk)
            streamed = "".join(chunks)
            if streamed == content:
                print(f"✅ Stream artifact succeeded ({len(chunks)} chunk(s))")
            else:
                print("❌ Streamed content doesn't match")
                return False
        except Exception as e:
            print(f"❌ Stream artifact failed: {e}")
            return False

        # Test delete
        try:
            deleted = await storage.delete_artifact(session_id, "qa_plan")
            if deleted:
                print("✅ Delete artifact succeeded")
            else:
                print("❌ Delete should return True")
                return False

            exists_after = await storage.artifact_exists(session_id, "qa_plan")
            if not exists_after:
                print("✅ Artifact no longer exists after delete")
            else:
                print("❌ Artifact still exists after delete")
                return False
        except Exception as e:
            print(f"❌ Delete artifact failed: {e}")
            return False

    print()
    return True


def verify_storage_operations_sync():
    """Wrapper to run async storage verification synchronously."""
    import asyncio
    return asyncio.run(verify_storage_operations())


def verify_metadata_manager():
    """Verify metadata manager pure functions."""
    print("=" * 80)
    print("Metadata Manager Verification")
    print("=" * 80)

    from pathlib import Path
    from datetime import datetime
    from qm_app.services.qa_service.qa_plan_service.storage import (
        build_session_dir_path,
        build_artifact_path,
        build_metadata_path,
        create_artifact_metadata,
        create_updated_metadata_dict,
    )

    base_path = Path("/storage")
    session_id = "session-123"

    # Test path building
    session_dir = build_session_dir_path(base_path, session_id)
    if session_dir == Path("/storage/session-123"):
        print("✅ build_session_dir_path works correctly")
    else:
        print(f"❌ build_session_dir_path failed: {session_dir}")
        return False

    artifact_path = build_artifact_path(session_dir, "qa_plan")
    if artifact_path == Path("/storage/session-123/qa_plan.md"):
        print("✅ build_artifact_path works correctly")
    else:
        print(f"❌ build_artifact_path failed: {artifact_path}")
        return False

    metadata_path = build_metadata_path(session_dir)
    if metadata_path == Path("/storage/session-123/metadata.json"):
        print("✅ build_metadata_path works correctly")
    else:
        print(f"❌ build_metadata_path failed: {metadata_path}")
        return False

    # Test metadata creation
    metadata = create_artifact_metadata(
        document_type="qa_plan",
        stage="synthesis",
        size_bytes=1500,
        timestamp=datetime(2024, 1, 15, 10, 30, 0),
    )
    if metadata.version == 1 and metadata.document_type == "qa_plan":
        print("✅ create_artifact_metadata works correctly")
    else:
        print(f"❌ create_artifact_metadata failed: {metadata}")
        return False

    # Test metadata dict update
    updated = create_updated_metadata_dict(
        existing={},
        session_id="session-123",
        document_type="qa_plan",
        stage="synthesis",
        size_bytes=1500,
        user_metadata={"user_id": "test"},
        now="2024-01-15T10:30:00",
    )
    if updated["artifacts"]["qa_plan"]["version"] == 1:
        print("✅ create_updated_metadata_dict works correctly")
    else:
        print(f"❌ create_updated_metadata_dict failed: {updated}")
        return False

    print()
    return True


# =============================================================================
# Main Verification Runner
# =============================================================================

def run_stage_0_1_verification():
    """Run Stage 0.1 verification checks."""
    print("\n")
    print("#" * 80)
    print("# Stage 0.1: Project Structure Setup")
    print("#" * 80)
    print()

    results = []
    results.append(("Package Imports", verify_imports()))
    results.append(("Version Info", verify_version_info()))
    results.append(("Dependencies", verify_dependencies()))
    results.append(("Directory Structure", verify_directory_structure()))
    results.append(("Prompt Templates", verify_prompt_templates()))
    results.append(("README", verify_readme()))

    return results


def run_stage_0_2_verification():
    """Run Stage 0.2 verification checks."""
    print("\n")
    print("#" * 80)
    print("# Stage 0.2: Configuration Service")
    print("#" * 80)
    print()

    results = []
    results.append(("Config YAML File", verify_config_yaml_file()))
    results.append(("Config Models Import", verify_config_models_import()))
    results.append(("Config Loading", verify_config_loading()))
    results.append(("URL Validation", verify_url_validation()))
    results.append(("Config Immutability", verify_config_immutability()))

    return results


def run_stage_0_3_verification():
    """Run Stage 0.3 verification checks."""
    print("\n")
    print("#" * 80)
    print("# Stage 0.3: Artifact Storage Service")
    print("#" * 80)
    print()

    results = []
    results.append(("Storage Imports", verify_storage_imports()))
    results.append(("Document Type Validation", verify_document_type_validation()))
    results.append(("Storage Factory", verify_storage_factory()))
    results.append(("Metadata Manager", verify_metadata_manager()))
    results.append(("Storage Operations", verify_storage_operations_sync()))

    return results


def main():
    """Run all verification checks."""
    print("\n")
    print("*" * 80)
    print("* QA Plan Service - Manual Verification Playground")
    print("*" * 80)

    all_results = []

    # Stage 0.1 checks
    stage_0_1_results = run_stage_0_1_verification()
    all_results.extend([("0.1", name, passed) for name, passed in stage_0_1_results])

    # Stage 0.2 checks
    stage_0_2_results = run_stage_0_2_verification()
    all_results.extend([("0.2", name, passed) for name, passed in stage_0_2_results])

    # Stage 0.3 checks
    stage_0_3_results = run_stage_0_3_verification()
    all_results.extend([("0.3", name, passed) for name, passed in stage_0_3_results])

    # Summary
    print("\n")
    print("=" * 80)
    print("Verification Summary")
    print("=" * 80)

    # Group by stage
    current_stage = None
    for stage, check_name, passed in all_results:
        if stage != current_stage:
            print(f"\nStage {stage}:")
            current_stage = stage
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"  {check_name:30s} | {status}")

    # Overall result
    total = len(all_results)
    passed_count = sum(1 for _, _, passed in all_results if passed)
    failed_count = total - passed_count

    print()
    print("-" * 80)
    print(f"Total: {passed_count}/{total} checks passed")
    print("-" * 80)

    if failed_count == 0:
        print("\n🎉 All verifications PASSED!")
        return 0
    else:
        print(f"\n⚠️  {failed_count} verification(s) FAILED. Please review the output above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
