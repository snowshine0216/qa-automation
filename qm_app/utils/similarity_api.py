from typing import Optional
import requests

from pathlib import Path


# append sys path to use get_attr function
import sys
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))

from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set
from qm_app.utils.helper import hash_content


class SimilarityAPI:
    """
    curl -X POST -H "Content-Type: application/json" -d '{"baseline":"This is a cat","output":"This is a cat!","library":{"name":"sentence-transformers","model":"all-mpnet-base-v2","threshold":0.85}}' http://10.23.39.2:5000/compare-similarity
    //request body
    {
        "baseline": "This is a cat",
        "output": "This is a cat!",
        "library": {
            "name": "sentence-transformers",
            "model": "all-mpnet-base-v2",
            "threshold": 0.85
        }
    }

    //response
    {
        "baseline": "This is a cat",
        "library": "sentence-transformers",
        "model": "all-mpnet-base-v2",
        "output": "This is a cat!",
        "result": "PASS",
        "similarity": 0.9058585166931152
    }
    """

    def __init__(self, api_key: Optional[str] = None, base_url: str = 'http://10.23.39.2:5000'):
        self.api_key = api_key
        self.base_url = base_url
        self.session = requests.Session()
        if api_key:
            self.session.headers.update({'Authorization': f'Bearer {api_key}'})
        self.session.headers.update({'Content-Type': 'application/json'})

    def get_similarity(self, baseline: Optional[str] = None, output: Optional[str] = None, threshold: float = 0.85) -> dict:
        """
        Compare similarity between two texts using the API.
        Args:
            baseline (str): The baseline text.
            output (str): The output text to compare.
            library (dict, optional): Library config. Defaults to the one in the docstring if not provided.
        Returns:
            dict: The parsed JSON response from the API.
        """
        # skip comparison if then length difference is more than 100 chars
        if baseline is None or output is None:
            return {
                "result": "FAIL",
                "similarity": 0.0
            }
        if abs(len(baseline) - len(output)) > 100:
            return {
                "result": "FAIL",
                "similarity": 0.0
            }
        url = f"{self.base_url}/compare-similarity"
        cache_key = f"{hash_content(baseline)}_{hash_content(output)}_{threshold}"
        cached = safe_cache_get(cache_key)
        if cached:
            return cached
        payload = {
            "baseline": baseline,
            "output": output,
            "library": {
                "name": "sentence-transformers",
                "model": "all-mpnet-base-v2",
                "threshold": threshold
            }
        }
        response = self.session.post(url, json=payload)
        response.raise_for_status()
        result = response.json()
        safe_cache_set(cache_key, result)
        return result


if __name__ == "__main__":
    similarity_api = SimilarityAPI()
    print(similarity_api.get_similarity("I6 - Test Automation maintenance | AC-Content", "Test Automation maintenance | BI Visualiation and Export"))
