"""Shared test helper utilities."""

import json
from typing import Union, Dict, Any
from pydantic import BaseModel


def normalize_tool_result(result: Union[str, BaseModel, Dict]) -> Dict[str, Any]:
    """
    Normalize tool result to a dictionary format.

    When calling on_invoke_tool directly (bypassing agent framework),
    the result can be:
    - A JSON string (when invoked through agent framework)
    - A Pydantic model (when called directly in production)
    - A dict (when already parsed)

    This function handles all cases and returns a consistent dict.

    Args:
        result: The raw result from on_invoke_tool

    Returns:
        Dict representation of the result

    Raises:
        TypeError: If result is not a string, BaseModel, or dict
    """
    if isinstance(result, str):
        return json.loads(result)
    if isinstance(result, BaseModel):
        return result.model_dump()
    if isinstance(result, dict):
        return result
    raise TypeError(f"Unexpected tool result type: {type(result)}")


async def invoke_tool(tool, **kwargs):
    """Helper to invoke a FunctionTool with proper JSON input."""
    return await tool.on_invoke_tool(ctx=None, input=json.dumps(kwargs))


__all__ = ["normalize_tool_result", "invoke_tool"]