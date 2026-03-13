import json


class SetEncoder(json.JSONEncoder):
    """Custom JSON encoder that converts sets to lists"""

    def default(self, obj):
        if isinstance(obj, set):
            return list(obj)
        return super().default(obj)
