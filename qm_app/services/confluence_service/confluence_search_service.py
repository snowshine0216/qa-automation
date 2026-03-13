"""
Confluence Search Service

Service for searching Confluence pages using CQL (Confluence Query Language).
"""

from typing import List, Optional
from asgiref.sync import sync_to_async
from qm_app.services.confluence_service.confluence_service import ConfluenceService
from qm_app.services.confluence_service.models.confluence_page_model import (
    ConfluencePage,
)
from qm_app.utils.logger import app_logger as logger


class ConfluenceSearchService(ConfluenceService):
    """
    Service for Confluence search operations using CQL.
    Extends ConfluenceService for search-specific operations.
    """

    async def search_pages_async(
        self,
        cql: str,
        limit: int = 25,
        expand: Optional[List[str]] = None,
        use_cache: bool = True
    ) -> List[ConfluencePage]:
        """
        Search pages using CQL (Confluence Query Language).

        Args:
            cql: CQL query string
            limit: Maximum results to return
            expand: List of fields to expand

        Returns:
            List of matching ConfluencePage objects

        Example:
            cql = "space = TEAM and title ~ 'QA Plan'"
        """
        try:
            self._operation_count += 1

            # Try cache first
            if use_cache:
                cached_results = self.cache_service.get_search_results(cql)
                if cached_results:
                    logger.debug(f"Cache hit for CQL search: {cql}")
                    return cached_results[:limit]

            # Build expand parameter
            expand_str = ','.join(expand) if expand else None

            # Search using CQL
            def _search():
                return self._confluence.cql(
                    cql=cql,
                    limit=limit,
                    expand=expand_str
                )

            search_results = await sync_to_async(_search, thread_sensitive=False)()

            if not search_results or 'results' not in search_results:
                return []

            # Convert results to ConfluencePage objects
            pages = []
            for result in search_results.get('results', []):
                try:
                    page = ConfluencePage.from_api_response(result)
                    pages.append(page)
                except Exception as e:
                    logger.warning(f"Error parsing search result: {str(e)}")
                    continue

            # Cache the results
            if use_cache:
                self.cache_service.set_search_results(cql, pages)

            logger.info(f"Found {len(pages)} pages matching CQL: {cql}")
            return pages

        except Exception as e:
            logger.error(f"Error searching pages with CQL '{cql}': {str(e)}")
            return []

    async def get_child_pages_async(
        self,
        parent_id: str,
        expand: Optional[List[str]] = None
    ) -> List[ConfluencePage]:
        """
        Get all child pages of a parent page.

        Args:
            parent_id: The parent page ID
            expand: List of fields to expand

        Returns:
            List of child ConfluencePage objects
        """
        try:
            # Build CQL query for child pages
            cql = f"parent = {parent_id}"

            # Search for child pages
            return await self.search_pages_async(cql, limit=100, expand=expand)

        except Exception as e:
            logger.error(f"Error fetching child pages for parent {parent_id}: {str(e)}")
            return []
