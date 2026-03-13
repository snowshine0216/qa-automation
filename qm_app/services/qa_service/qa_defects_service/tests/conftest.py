"""Shared test fixtures and helpers for QA Defects Service tests."""

import json
import pytest


async def invoke_tool(tool, **kwargs):
    """
    Helper to invoke a FunctionTool with proper JSON input.

    This helper standardizes tool invocation across all tests,
    handling the pattern where tools expect JSON-serialized input
    via the on_invoke_tool interface.

    Args:
        tool: FunctionTool object to invoke
        **kwargs: Arguments to pass to the tool (will be JSON-serialized)

    Returns:
        Tool result (may be dict, Pydantic model, or JSON string)

    Example:
        result = await invoke_tool(
            fetch_issue_keys_by_jql_tool,
            jql="project = PROJ"
        )
    """
    return await tool.on_invoke_tool(ctx=None, input=json.dumps(kwargs))


__all__ = ["invoke_tool"]
