"""Weaviate Filter Models - Comprehensive filter support."""

from dataclasses import dataclass
from typing import List, Any, Union
from enum import Enum
from pydantic import BaseModel, Field, field_validator


class FilterOperator(str, Enum):
    """Supported filter operators."""
    EQUAL = "equal"
    NOT_EQUAL = "not_equal"
    GREATER_THAN = "greater_than"
    GREATER_OR_EQUAL = "greater_or_equal"
    LESS_THAN = "less_than"
    LESS_OR_EQUAL = "less_or_equal"
    LIKE = "like"
    CONTAINS_ANY = "contains_any"
    CONTAINS_ALL = "contains_all"
    CONTAINS_NONE = "contains_none"
    IS_NULL = "is_null"


class LogicalOperator(str, Enum):
    """Logical operators for combining filters."""
    AND = "and"
    OR = "or"


@dataclass(frozen=True)
class FilterCondition:
    """
    Single filter condition.

    Attributes:
        property_name: Property to filter on
        operator: Filter operator
        value: Value to compare against
    """
    property_name: str
    operator: FilterOperator
    value: Any


@dataclass(frozen=True)
class FilterGroup:
    """
    Group of filter conditions with logical operator.

    Attributes:
        conditions: List of filter conditions or nested groups
        logical_operator: AND/OR operator for combining
    """
    conditions: List[Union[FilterCondition, "FilterGroup"]]
    logical_operator: LogicalOperator = LogicalOperator.AND


# Pydantic Input Model for Tools
class FilterConditionInput(BaseModel):
    """Tool input model for filter condition."""
    property_name: str = Field(..., min_length=1, description="Property to filter")
    operator: FilterOperator = Field(..., description="Filter operator")
    value: Any = Field(..., description="Value to compare")

    @field_validator("property_name")
    @classmethod
    def validate_property_name(cls, v: str) -> str:
        if not v.replace("_", "").isalnum():
            raise ValueError("Property name must be alphanumeric")
        return v

    def to_dataclass(self) -> FilterCondition:
        """Convert to immutable dataclass."""
        return FilterCondition(
            property_name=self.property_name,
            operator=self.operator,
            value=self.value,
        )
