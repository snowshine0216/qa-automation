from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any, Dict, List


@dataclass(slots=True)
class SuiteResult:  # noqa: D401
    """Data holder for a single test suite result."""

    suite: str
    total_cnt: int
    mismatch_cnt: int
    crash_cnt: int
    test_timestamp: datetime | None
    errors: List[Any]
    platform: str = 'android'

    # Serialization helper ---------------------------------------------------------
    def to_dict(self) -> Dict[str, str | int | None]:  # noqa: D401
        data = asdict(self)
        if self.test_timestamp is not None:
            data["test_timestamp"] = self.test_timestamp.isoformat()
        else:
            data["test_timestamp"] = None
        return data


@dataclass(slots=True)
class ReplaceImageResult:
    """Data holder for replace image result."""
    suite: str
    result: int  # 0 success, 1 or 2 failed
    error_message: str | None


@dataclass(slots=True)
class DefectUpdate:  # noqa: D401
    """Data holder for defect JSON update."""

    suite: str
    defects: List[str]
