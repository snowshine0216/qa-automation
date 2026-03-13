from dataclasses import dataclass, field
from typing import Set, List, Optional, Union


@dataclass
class AbaScraperModel:
    action: Optional[str] = None
    log: Optional[str] = None
    scenario: Set[str] = field(default_factory=set)
    type: Optional[str] = None  # flag to indicate whether the log is from case table

    def add_scenario(self, scenario: str) -> None:
        """Add a scenario to the scenario set."""
        if scenario:
            self.scenario.add(scenario)

    def add_scenarios(self, scenarios: Set[str]) -> None:
        """Add multiple scenarios to the scenario set."""
        if scenarios:
            self.scenario.update(scenarios)

    def matches(self, action: str, log: Union[str, None]) -> bool:
        """Check if this model matches the given action and log."""
        return self.action == action and self.log == log

    def is_valid(self) -> bool:
        """Check if the model has valid content."""
        return bool(self.action or self.log)

    @classmethod
    def create_with_scenario(cls, action: str, log: Union[str, None], scenario: Union[str, None], type: Union[str, None]) -> 'AbaScraperModel':
        """Create a new instance with optional scenario."""
        instance = cls(action=action, log=log, type=type)
        if scenario:
            instance.add_scenario(scenario)
        return instance

    @classmethod
    def find_matching(cls, results: List['AbaScraperModel'], action: str, log: Union[str, None]) -> Optional['AbaScraperModel']:
        """Find a matching model in the results list."""
        if not results:
            return None
        for result in results:
            if result.matches(action, log):
                return result
        return None

    @classmethod
    def update_or_create(cls, results: List['AbaScraperModel'], action: str, log: Union[str, None], scenario: Union[str, None] = None, type: Union[str, None] = None) -> 'AbaScraperModel':
        """Update existing model or create new one if not found."""
        existing = cls.find_matching(results, action, log)
        if existing:
            if scenario:
                existing.add_scenario(scenario)
            return existing
        else:
            new_model = cls.create_with_scenario(action, log, scenario, type)
            results.append(new_model)
            return new_model

    def to_dict(self) -> dict:
        """Convert the model to a dictionary for backward compatibility."""
        return {
            'action': self.action,
            'log': self.log,
            'scenario': self.scenario,
            'type': self.type
        }
