from dataclasses import dataclass, field
import json
from typing import Optional, Union, Dict, Any


@dataclass
class ChromaMetadataModel:
    test_id: int = None
    test_result_id: int = None
    test_name: str = None
    scenario_groupname: str = None
    scenario: set[str] = field(default_factory=set)
    action: str = None
    type: str = None
    note_id: int = None
    build_number: str = None
    result_link: str = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert the model to a dictionary suitable for ChromaDB storage"""
        return {
            'test_id': self.test_id,
            'test_result_id': self.test_result_id,
            'test_name': self.test_name,
            'scenario_groupname': self.scenario_groupname,
            'scenario': json.dumps(list(self.scenario)) if self.scenario else json.dumps([]),
            'action': self.action,
            'type': self.type,
            'note_id': self.note_id,
            'build_number': self.build_number,
            'result_link': self.result_link
        }

    @classmethod
    def from_test_result_and_log_item(cls, test_result, log_item, test_result_id: Optional[int] = None):
        """Factory method to create ChromaMetadataModel from test result and log item"""
        return cls(
            test_id=test_result.test_id,
            test_result_id=test_result_id or test_result.test_result_id,
            test_name=test_result.test_name,
            scenario_groupname=test_result.scenario_groupname,
            scenario=log_item.scenario if hasattr(log_item, 'scenario') and log_item.scenario else set(),
            action=log_item.action or 'No Action' if hasattr(log_item, 'action') else 'No Action',
            type='No Type',  # Default type since AbaScraperModel doesn't have type field
            note_id=test_result.concatenated_notes,
            build_number=test_result.build_number,
            result_link=test_result.result_link,
        )

    def update_scenario_from_json(self, scenario_json: str):
        """Update scenario from JSON string"""
        try:
            if scenario_json:
                scenario_list = json.loads(scenario_json)
                self.scenario = set(scenario_list) if isinstance(scenario_list, list) else {scenario_json}
            else:
                self.scenario = set()
        except (json.JSONDecodeError, TypeError):
            self.scenario = {scenario_json} if scenario_json else set()

    def __post_init__(self):
        """Ensure scenario is always a set"""
        if not isinstance(self.scenario, set):
            if isinstance(self.scenario, (list, tuple)):
                self.scenario = set(self.scenario)
            elif isinstance(self.scenario, str):
                self.update_scenario_from_json(self.scenario)
            else:
                self.scenario = set()
