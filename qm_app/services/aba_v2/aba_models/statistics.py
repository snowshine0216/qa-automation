from dataclasses import dataclass, field
from typing import Any, List


@dataclass
class Statistics:
    created_count: int = 0
    updated_count: int = 0
    failed_count: int = 0
    error_message: List[Any] = field(default_factory=list)
    failed_items: List[Any] = field(default_factory=list)
    total_cnt: int = 0

    def increment(self, key: str, value: Any = None):
        if key == 'created_count':
            self.created_count += 1
        elif key == 'updated_count':
            self.updated_count += 1
        elif key == 'failed_count':
            self.failed_count += 1
        elif key == 'error_message':
            self.error_message.append(value)
        elif key == 'failed_items':
            self.failed_items.append(value)
