"""Weaviate Filter Builder - Convert agnostic filter models to Weaviate filters."""

from typing import Optional
from weaviate.classes.query import Filter as WeaviateFilter

from qm_app.services.storage.weaviate.models.weaviate_filter_models import (
    FilterCondition,
    FilterGroup,
    FilterOperator,
    LogicalOperator,
)


def build_weaviate_filter(filter_group: Optional[FilterGroup]) -> Optional[WeaviateFilter]:
    """
    Convert FilterGroup to Weaviate Filter object.

    Pure function that recursively builds Weaviate filter from agnostic filter models.

    Args:
        filter_group: Agnostic FilterGroup dataclass

    Returns:
        Weaviate Filter object or None if filter_group is None

    Examples:
        >>> from qm_app.services.storage.weaviate.models.weaviate_filter_models import *
        >>> # Simple filter
        >>> simple = FilterGroup(conditions=[FilterCondition("status", FilterOperator.EQUAL, "active")])
        >>> wf = build_weaviate_filter(simple)
        >>>
        >>> # Nested filter
        >>> nested = FilterGroup(
        ...     conditions=[
        ...         FilterGroup(conditions=[FilterCondition("a", FilterOperator.EQUAL, 1)]),
        ...         FilterCondition("b", FilterOperator.GREATER_THAN, 10)
        ...     ],
        ...     logical_operator=LogicalOperator.AND
        ... )
        >>> wf_nested = build_weaviate_filter(nested)
    """
    if filter_group is None:
        return None

    return _build_filter_group(filter_group)


def _build_filter_condition(condition: FilterCondition) -> WeaviateFilter:
    """
    Build a single Weaviate filter condition.

    Pure function with no side effects.

    Args:
        condition: Single filter condition

    Returns:
        Weaviate Filter object
    """
    prop = WeaviateFilter.by_property(condition.property_name)

    # Map operator to appropriate Weaviate method
    operator_map = {
        FilterOperator.EQUAL: lambda v: prop.equal(v),
        FilterOperator.NOT_EQUAL: lambda v: prop.not_equal(v),
        FilterOperator.GREATER_THAN: lambda v: prop.greater_than(v),
        FilterOperator.GREATER_OR_EQUAL: lambda v: prop.greater_or_equal(v),
        FilterOperator.LESS_THAN: lambda v: prop.less_than(v),
        FilterOperator.LESS_OR_EQUAL: lambda v: prop.less_or_equal(v),
        FilterOperator.LIKE: lambda v: prop.like(v),
        FilterOperator.CONTAINS_ANY: lambda v: prop.contains_any(v),
        FilterOperator.CONTAINS_ALL: lambda v: prop.contains_all(v),
        FilterOperator.CONTAINS_NONE: lambda v: prop.contains_none(v),
        FilterOperator.IS_NULL: lambda v: prop.is_none(v),
    }

    return operator_map[condition.operator](condition.value)


def _build_filter_group(group: FilterGroup) -> Optional[WeaviateFilter]:
    """
    Recursively build filter group with nested conditions.

    Pure recursive function that combines conditions according to logical operator.

    Args:
        group: FilterGroup with conditions and logical operator

    Returns:
        Combined Weaviate Filter or None if no conditions
    """
    if not group.conditions:
        return None

    # Build individual filters (recursively for nested groups)
    filters = []
    for item in group.conditions:
        if isinstance(item, FilterCondition):
            filters.append(_build_filter_condition(item))
        elif isinstance(item, FilterGroup):
            nested_filter = _build_filter_group(item)
            if nested_filter is not None:
                filters.append(nested_filter)

    if not filters:
        return None

    # Combine filters using functional reduce pattern
    return _combine_filters(filters, group.logical_operator)


def _combine_filters(
    filters: list[WeaviateFilter],
    operator: LogicalOperator
) -> WeaviateFilter:
    """
    Combine multiple filters using logical operator.

    Pure function using reduce pattern for combining filters.

    Args:
        filters: List of Weaviate filters to combine
        operator: Logical operator (AND/OR)

    Returns:
        Combined Weaviate Filter
    """
    if len(filters) == 1:
        return filters[0]

    # Use functional reduce pattern
    result = filters[0]
    for f in filters[1:]:
        if operator == LogicalOperator.AND:
            result = result & f
        else:  # OR
            result = result | f

    return result
