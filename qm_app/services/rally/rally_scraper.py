# qm_app/services/rally/rally_scraper.py
import time
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
from qm_app.services.rally.rally_api import RallyAPI
from qm_app.utils.logger import LoggerManager
from qm_app.services.cache_service.cache_utils import *

rally_logger = LoggerManager.get_logger("rally_service")


class RallyScraper(RallyAPI):
    def __init__(self):
        super().__init__()

    def get_rally_title_description(self, rally_id: str):
        """
        Get the title and description of a Rally item
        """
        # first get rally item from cache if it exists
        try:
            name_key, description_key = f'rally_item_{rally_id.strip()}_name', f'rally_item_{rally_id.strip()}_description'
            name = safe_cache_get(name_key)
            description = safe_cache_get(description_key)
            if name and description:
                return name, description
        except Exception as e:
            rally_logger.error(f"Error getting rally item from cache: {str(e)}")

        # if not, get it from Rally
        try:
            rally_item = self.get_rally_item(rally_id)
            if rally_item:
                name = rally_item.Name
                description = rally_item.Description
                safe_cache_set(name_key, name)
                safe_cache_set(description_key, description)
                return name, description
        except Exception as e:
            rally_logger.error(f"Error getting rally item {rally_id} from Rally: {str(e)}")
        return None, None

    def get_rally_title_description_with_retry(self, rally_id: str):
        """
        Get the title and description of a Rally item with retry
        """
        for i in range(3):
            name, description = self.get_rally_title_description(rally_id)
            if name and description:
                return name, description
            else:
                rally_logger.warning(f"Failed to get rally item {rally_id} from Rally, retrying...")
                time.sleep(60)
        return None, None


if __name__ == "__main__":
    rally_scraper = RallyScraper()
    print(rally_scraper.get_rally_title_description_with_retry('DE42506'))
