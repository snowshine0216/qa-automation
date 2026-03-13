"""
Intent Classification Models for QA Plan Service.

Pydantic models for LLM structured output (per user rule #1).
Used as output_type for QAPlanIntentAgent.

Design Reference: 1_1_1_2_URL_VALIDATION_INTENT_MODELS_TDD_DESIGN.md
"""

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
    MaterialType,
)


# Intent type literals
IntentType = Literal[
    "CREATE_QA_PLAN",
    "EDIT_QA_PLAN",
    "UPDATE_TO_CONFLUENCE",
    "REJECT",
]


class MaterialReference(BaseModel):
    """
    Reference to user-provided material (URL only).

    Represents a validated URL with its type and optional metadata.
    Used in QAPlanIntent.materials list.

    Attributes:
        type: Material type (confluence_url, jira_url, github_pr, figma_url, external_url)
        url: Validated URL string
        metadata: Optional metadata extracted from URL (e.g., page_id, issue_key)
    """

    type: MaterialType = Field(
        ...,
        description="Type of material source",
    )
    url: str = Field(
        ...,
        description="Validated URL",
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Optional metadata (e.g., {'page_id': '12345'} for Confluence)",
    )

    @field_validator("url")
    @classmethod
    def validate_url_format(cls, v: str) -> str:
        """Validate URL starts with http/https."""
        if not v.startswith(("http://", "https://")):
            raise ValueError("Invalid URL format: must start with http:// or https://")
        return v

    def is_confluence(self) -> bool:
        """Check if material is from Confluence."""
        return self.type == "confluence_url"

    def is_jira(self) -> bool:
        """Check if material is from Jira."""
        return self.type == "jira_url"

    def is_github(self) -> bool:
        """Check if material is from GitHub."""
        return self.type == "github_pr"

    def is_figma(self) -> bool:
        """Check if material is from Figma."""
        return self.type == "figma_url"

    def is_external(self) -> bool:
        """Check if material is external URL."""
        return self.type == "external_url"


class QAPlanIntent(BaseModel):
    """
    Output of QAPlanIntentAgent.

    Captures classified user intent with extracted materials and parameters.
    Used as structured output (output_type) for the intent classification agent.

    Attributes:
        intent_type: Classified intent (CREATE, EDIT, UPDATE, REJECT)
        materials: List of validated material references
        special_instructions: User-specified emphasis or requirements
        focus_areas: Extracted focus areas (e.g., ["performance", "security"])
        reject_reason: Reason for rejection if intent_type is REJECT

    Example:
        >>> intent = QAPlanIntent(
        ...     intent_type="CREATE_QA_PLAN",
        ...     materials=[
        ...         MaterialReference(type="confluence_url", url="https://..."),
        ...         MaterialReference(type="jira_url", url="https://..."),
        ...     ],
        ...     focus_areas=["performance", "mobile"],
        ... )
    """

    intent_type: IntentType = Field(
        ...,
        description="Primary intent type classified from user input",
    )

    materials: list[MaterialReference] = Field(
        default_factory=list,
        description="All validated material URLs with types",
    )

    special_instructions: str | None = Field(
        None,
        description="User-specified emphasis, requirements, or special notes",
    )

    focus_areas: list[str] = Field(
        default_factory=list,
        description="Extracted focus areas (e.g., 'performance', 'security', 'mobile')",
    )

    reject_reason: str | None = Field(
        None,
        description="Reason for rejection if intent_type is REJECT",
    )

    # === Validation ===

    @model_validator(mode="after")
    def validate_reject_reason(self) -> "QAPlanIntent":
        """Ensure reject_reason is provided when intent is REJECT."""
        if self.intent_type == "REJECT" and not self.reject_reason:
            raise ValueError("reject_reason is required when intent_type is REJECT")
        return self

    # === Helper Methods ===

    def is_valid_intent(self) -> bool:
        """Check if intent is actionable (not rejected)."""
        return self.intent_type != "REJECT"

    def is_create_intent(self) -> bool:
        """Check if intent is to create a new QA plan."""
        return self.intent_type == "CREATE_QA_PLAN"

    def is_edit_intent(self) -> bool:
        """Check if intent is to edit existing QA plan."""
        return self.intent_type == "EDIT_QA_PLAN"

    def is_update_intent(self) -> bool:
        """Check if intent is to update to Confluence."""
        return self.intent_type == "UPDATE_TO_CONFLUENCE"

    def has_materials(self) -> bool:
        """Check if any materials were provided."""
        return len(self.materials) > 0

    def get_materials_by_type(self, material_type: MaterialType) -> list[MaterialReference]:
        """Get all materials of a specific type."""
        return [m for m in self.materials if m.type == material_type]

    def get_confluence_urls(self) -> list[str]:
        """Get all Confluence URLs."""
        return [m.url for m in self.materials if m.is_confluence()]

    def get_jira_urls(self) -> list[str]:
        """Get all Jira URLs."""
        return [m.url for m in self.materials if m.is_jira()]

    def get_github_urls(self) -> list[str]:
        """Get all GitHub PR URLs."""
        return [m.url for m in self.materials if m.is_github()]

    def get_figma_urls(self) -> list[str]:
        """Get all Figma URLs."""
        return [m.url for m in self.materials if m.is_figma()]

    def get_external_urls(self) -> list[str]:
        """Get all external URLs."""
        return [m.url for m in self.materials if m.is_external()]

    @property
    def material_count(self) -> int:
        """Total number of materials."""
        return len(self.materials)

    @property
    def material_type_counts(self) -> dict[str, int]:
        """Count of materials by type."""
        counts: dict[str, int] = {}
        for material in self.materials:
            counts[material.type] = counts.get(material.type, 0) + 1
        return counts
