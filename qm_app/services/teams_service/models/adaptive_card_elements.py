# File: qm_app/services/teams_service/models/adaptive_card_elements.py
"""
Adaptive Card Entity Models for Microsoft Teams.

This module provides dataclasses for building msteams entities
(e.g., @mentions) in Adaptive Cards.

The MentionEntity dataclass provides a type-safe, fluent API for
constructing mention entities that map <at>display_name</at> text
in the card body to a user's email/ID for Teams resolution.

Usage:
    from qm_app.services.teams_service.models import MentionEntity

    # Create mention entity
    entity = MentionEntity(
        display_name="John Doe",
        user_id="john.doe@example.com"
    ).build()

    # Or use factory method
    entity = MentionEntity.from_owner("John Doe", "john.doe@example.com").build()

    # Get <at> text for card body
    at_text = MentionEntity("John Doe", "john@example.com").get_at_text()
    # Returns: "<at>John Doe</at>"

See Also:
    - docs/MSTEAMS_ENTITIES_FIX.md
    - https://learn.microsoft.com/en-us/microsoftteams/platform/task-modules-and-cards/cards/cards-format#mention-support-in-adaptive-cards
"""

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class MentionEntity:
    """
    Microsoft Teams mention entity for @mentions in Adaptive Cards.

    The mention entity maps the <at>display_name</at> text in the card body
    to a user's email/ID for Teams to resolve the @mention.

    Rules:
        - The `text` field MUST use display name, not email
        - The `text` in entity MUST exactly match <at>...</at> text in card body
        - The `id` in `mentioned` uses email (UPN) or Teams user ID

    Usage:
        entity = MentionEntity(
            display_name="John Doe",
            user_id="john.doe@example.com"
        ).build()

    Result:
        {
            "type": "mention",
            "text": "<at>John Doe</at>",
            "mentioned": {
                "id": "john.doe@example.com",
                "name": "John Doe"
            }
        }

    Attributes:
        display_name: The user's display name (shown in <at> tags).
        user_id: Email (UPN), Entra Object ID, or Teams User ID.
    """

    display_name: str
    user_id: str  # Email (UPN), Entra Object ID, or Teams User ID

    def get_at_text(self) -> str:
        """
        Get the <at>display_name</at> text for use in card body.

        This text must be placed in the Adaptive Card body (e.g., in a TextBlock)
        and must EXACTLY match the 'text' field in the entity for Teams to
        resolve the mention.

        Returns:
            The formatted @mention text, e.g., "<at>John Doe</at>"
        """
        return f"<at>{self.display_name}</at>"

    def build(self) -> Dict[str, Any]:
        """
        Build the mention entity dict for msteams.entities array.

        Returns:
            Dictionary with the complete mention entity structure:
            {
                "type": "mention",
                "text": "<at>display_name</at>",
                "mentioned": {
                    "id": "user_id",
                    "name": "display_name"
                }
            }
        """
        return {
            "type": "mention",
            "text": self.get_at_text(),
            "mentioned": {
                "id": self.user_id,
                "name": self.display_name
            }
        }

    @classmethod
    def from_owner(cls, owner_name: str, email: str) -> "MentionEntity":
        """
        Create from owner name and email.

        Factory method for creating MentionEntity from owner information,
        commonly used when mapping defect owners to Teams mentions.

        Args:
            owner_name: The owner's display name.
            email: The owner's email address (UPN).

        Returns:
            New MentionEntity instance.
        """
        return cls(display_name=owner_name, user_id=email)


__all__ = ["MentionEntity"]
