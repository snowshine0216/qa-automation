"""
CQL (Confluence Query Language) Builder

Utilities for building CQL queries programmatically.
"""

from typing import List, Optional


class CQLBuilder:
    """Builder for constructing CQL queries."""
    
    def __init__(self):
        self.conditions: List[str] = []
        self.order_by: Optional[str] = None
        self.limit: Optional[int] = None
    
    def space(self, space_key: str) -> 'CQLBuilder':
        """Add space condition."""
        self.conditions.append(f"space = {space_key}")
        return self
    
    def title_contains(self, text: str) -> 'CQLBuilder':
        """Add title contains condition."""
        self.conditions.append(f"title ~ '{text}'")
        return self
    
    def title_equals(self, text: str) -> 'CQLBuilder':
        """Add title equals condition."""
        self.conditions.append(f"title = '{text}'")
        return self
    
    def type_is(self, page_type: str) -> 'CQLBuilder':
        """Add type condition (page or blogpost)."""
        self.conditions.append(f"type = {page_type}")
        return self
    
    def parent_is(self, parent_id: str) -> 'CQLBuilder':
        """Add parent condition."""
        self.conditions.append(f"parent = {parent_id}")
        return self
    
    def label_is(self, label: str) -> 'CQLBuilder':
        """Add label condition."""
        self.conditions.append(f"label = {label}")
        return self
    
    def created_after(self, date: str) -> 'CQLBuilder':
        """Add created after condition (date format: YYYY-MM-DD)."""
        self.conditions.append(f"created >= '{date}'")
        return self
    
    def created_before(self, date: str) -> 'CQLBuilder':
        """Add created before condition (date format: YYYY-MM-DD)."""
        self.conditions.append(f"created <= '{date}'")
        return self
    
    def order_by_created(self, ascending: bool = False) -> 'CQLBuilder':
        """Order by created date."""
        direction = "asc" if ascending else "desc"
        self.order_by = f"order by created {direction}"
        return self
    
    def order_by_updated(self, ascending: bool = False) -> 'CQLBuilder':
        """Order by updated date."""
        direction = "asc" if ascending else "desc"
        self.order_by = f"order by lastModified {direction}"
        return self
    
    def set_limit(self, limit: int) -> 'CQLBuilder':
        """Set result limit."""
        self.limit = limit
        return self
    
    def build(self) -> str:
        """Build the CQL query string."""
        query_parts = []
        
        if self.conditions:
            query_parts.append(" and ".join(self.conditions))
        
        if self.order_by:
            query_parts.append(self.order_by)
        
        query = " ".join(query_parts)
        return query
    
    def __str__(self) -> str:
        """String representation of the query."""
        return self.build()


def build_cql_query(**kwargs) -> str:
    """
    Build a CQL query from keyword arguments.
    
    Args:
        space: Space key
        title_contains: Text to search in title
        title_equals: Exact title match
        type: Page type ('page' or 'blogpost')
        parent: Parent page ID
        label: Label name
        created_after: Created after date (YYYY-MM-DD)
        created_before: Created before date (YYYY-MM-DD)
        order_by: Order field ('created' or 'updated')
        ascending: Order direction (default: False)
        limit: Result limit
        
    Returns:
        CQL query string
        
    Example:
        query = build_cql_query(
            space='TEAM',
            title_contains='QA Plan',
            order_by='created',
            ascending=False
        )
    """
    builder = CQLBuilder()
    
    if 'space' in kwargs:
        builder.space(kwargs['space'])
    
    if 'title_contains' in kwargs:
        builder.title_contains(kwargs['title_contains'])
    
    if 'title_equals' in kwargs:
        builder.title_equals(kwargs['title_equals'])
    
    if 'type' in kwargs:
        builder.type_is(kwargs['type'])
    
    if 'parent' in kwargs:
        builder.parent_is(kwargs['parent'])
    
    if 'label' in kwargs:
        builder.label_is(kwargs['label'])
    
    if 'created_after' in kwargs:
        builder.created_after(kwargs['created_after'])
    
    if 'created_before' in kwargs:
        builder.created_before(kwargs['created_before'])
    
    if 'order_by' in kwargs:
        order_by = kwargs['order_by']
        ascending = kwargs.get('ascending', False)
        if order_by == 'created':
            builder.order_by_created(ascending)
        elif order_by == 'updated':
            builder.order_by_updated(ascending)
    
    if 'limit' in kwargs:
        builder.set_limit(kwargs['limit'])
    
    return builder.build()

