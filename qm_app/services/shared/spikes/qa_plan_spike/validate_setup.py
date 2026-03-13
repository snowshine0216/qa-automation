"""
Quick validation script to check if the parser evaluation setup is correct.
Run this before running the full evaluation.
"""

import json
import os
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent.parent.parent.parent
sys.path.insert(0, str(project_root))

# Setup Django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")

print("=" * 80)
print("QA AGENT PARSER - Setup Validation")
print("=" * 80)

# 1. Check files exist
print("\n1. Checking files...")
script_dir = Path(__file__).parent

files_to_check = [
    ("Parser", "qa_agent_parser.py"),
    ("Evaluation", "qa_agent_parser_evaluation.py"),
    ("Test Data", "datasets/parser_test_cases.json"),
    ("Outputs Dir", "outputs/"),
]

all_exist = True
for name, filepath in files_to_check:
    full_path = script_dir / filepath
    if full_path.exists():
        print(f"   ✅ {name}: {filepath}")
    else:
        print(f"   ❌ {name}: {filepath} NOT FOUND")
        all_exist = False

if not all_exist:
    print("\n❌ Some files are missing!")
    sys.exit(1)

# 2. Check test cases JSON structure
print("\n2. Validating test cases JSON...")
test_cases_path = script_dir / "datasets" / "parser_test_cases.json"

try:
    with open(test_cases_path, "r") as f:
        data = json.load(f)
    
    test_cases = data.get("test_cases", [])
    print(f"   ✅ JSON is valid")
    print(f"   ✅ Found {len(test_cases)} test cases")
    
    # Validate structure
    required_fields = ["id", "description", "input", "expected"]
    expected_fields = ["confluence_links", "github_prs", "jira_issue_keys"]
    
    valid = True
    for i, tc in enumerate(test_cases):
        for field in required_fields:
            if field not in tc:
                print(f"   ❌ Test case {i+1} missing field: {field}")
                valid = False
        
        if "expected" in tc:
            for field in expected_fields:
                if field not in tc["expected"]:
                    print(f"   ❌ Test case {i+1} expected missing field: {field}")
                    valid = False
    
    if valid:
        print(f"   ✅ All test cases have correct structure")
    else:
        print(f"   ❌ Some test cases have invalid structure")
        sys.exit(1)

except json.JSONDecodeError as e:
    print(f"   ❌ Invalid JSON: {e}")
    sys.exit(1)

# 3. Check Django imports (without full Django setup)
print("\n3. Checking Python imports...")

try:
    # These should work without Django
    from pydantic import BaseModel, Field
    print(f"   ✅ pydantic imported")
    
    # Check if agents library is available
    try:
        from agents import Agent, Runner
        print(f"   ✅ agents library imported")
    except ImportError:
        print(f"   ⚠️  agents library not found (install with: pip install openai-agents-sdk)")
        print(f"       This is needed to run the parser")
    
except ImportError as e:
    print(f"   ❌ Import error: {e}")
    sys.exit(1)

# 4. Summary
print("\n" + "=" * 80)
print("VALIDATION SUMMARY")
print("=" * 80)
print(f"✅ File structure: OK")
print(f"✅ Test data: {len(test_cases)} test cases loaded")
print(f"✅ Output directory: Ready")
print("\n📋 Next Steps:")
print("   1. Activate your virtual environment: source .venv/bin/activate")
print("   2. Run parser test: python qa_agent_parser.py")
print("   3. Run full evaluation: python qa_agent_parser_evaluation.py")
print("   4. Check report in: outputs/parser_evaluation_*.md")
print("=" * 80 + "\n")
