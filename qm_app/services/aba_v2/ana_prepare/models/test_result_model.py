from dataclasses import dataclass, field
from typing import Optional, List, Any


@dataclass
class TestResultModel:
    note_id: Optional[int] = None
    note_title: Optional[str] = None
    note_build_number: Optional[str] = None
    note_result_id: Optional[int] = None
    source: Optional[str] = None
    log: Optional[str] = None
    action: Optional[str] = None
    scenario: set[str] = field(default_factory=set)
    scenario_groupname: Optional[str] = None
    failure_type: Optional[int] = None
    last_failed_build_number: Optional[str] = None
    last_failed_result_id: Optional[int] = None
    type: Optional[str] = None
    chroma_log: Optional[str] = None
    distance: Optional[float] = None

    def to_dict(self) -> dict:
        """Convert TestResultModel to dictionary for backward compatibility."""
        return {
            'note_id': self.note_id,
            'note_title': self.note_title,
            'note_build_number': self.note_build_number,
            'note_result_id': self.note_result_id,
            'source': self.source,
            'log': self.log,
            'action': self.action,
            'scenario': self.scenario,
            'scenario_groupname': self.scenario_groupname,
            'failure_type': self.failure_type,
            'last_failed_build_number': self.last_failed_build_number,
            'last_failed_result_id': self.last_failed_result_id,
            'type': self.type,
            'chroma_log': self.chroma_log,
            'distance': self.distance
        }


@dataclass
class AnalysisResultModel:
    """Represents the analysis result structure for test results."""
    test_id: Optional[int] = None
    test_result_id: Optional[int] = None
    build_number: Optional[str] = None
    test_name: Optional[str] = None
    level_id: Optional[int] = None
    consolidate_status: int = 0
    scenario_groupname: str = ''
    analysis: List[Any] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Convert AnalysisResultModel to dictionary for backward compatibility."""
        return {
            'test_id': self.test_id,
            'test_result_id': self.test_result_id,
            'build_number': self.build_number,
            'test_name': self.test_name,
            'level_id': self.level_id,
            'consolidate_status': self.consolidate_status,
            'scenario_groupname': self.scenario_groupname,
            'analysis': self.analysis
        }

    @classmethod
    def from_test_result(cls, test_result, get_attr_func):
        """Create AnalysisResultModel from ABATestResult using functional approach."""
        return cls(
            test_id=get_attr_func(test_result, 'test_id', None),
            test_result_id=get_attr_func(test_result, 'test_result_id', None),
            build_number=get_attr_func(test_result, 'build_number', None),
            test_name=get_attr_func(test_result, 'test_name', None),
            level_id=get_attr_func(test_result, 'level_id', None),
            consolidate_status=get_attr_func(test_result, 'consolidate_status', 0),
            scenario_groupname=get_attr_func(test_result, 'scenario_groupname', ''),
            analysis=[]
        )

    def add_analysis_item(self, analysis_item: Any) -> None:
        """Add an analysis item to the analysis list."""
        self.analysis.append(analysis_item)

    def extend_analysis(self, analysis_items: List[Any]) -> None:
        """Extend the analysis list with multiple items."""
        self.analysis.extend(analysis_items)

    def clear_analysis(self) -> None:
        """Clear all analysis items."""
        self.analysis.clear()

    def get_analysis_count(self) -> int:
        """Get the number of analysis items."""
        return len(self.analysis)
