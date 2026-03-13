import sys
import django
import os
from pathlib import Path
from pydantic import BaseModel, field_validator
from typing import List, Optional, Dict, Any


# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.utils.file_io import load_file


class FeatureStep(BaseModel):
    rawText: str
    keyword: str


class Definition(BaseModel):
    stepType: str
    pattern: str
    methods: List[Dict[str, Any]]
    parameters: List[str]


class PageObjectMethod(BaseModel):
    methodName: str
    methodBody: str


class PageObject(BaseModel):
    className: str
    methods: List[PageObjectMethod]


class Step(BaseModel):
    featureStep: FeatureStep
    definition: Optional[Definition]
    parameters: Optional[List[Any]]
    pageObjects: Optional[List[PageObject]]
    mapping: Optional[List[Any]]

    @field_validator('parameters', mode='before')
    def validate_parameters(cls, v):
        if v is None:
            return None
        if isinstance(v, dict):
            return [v]  # Convert dictionary to a list containing the dictionary
        if isinstance(v, list):
            return v
        raise ValueError("`parameters` must be a list, dictionary, or None")


class Scenario(BaseModel):
    id: str
    name: str
    steps: List[Step]


class Model(BaseModel):
    name: str
    description: str
    scenarios: List[Scenario]


def load_model_json(file_path: Path) -> Model:
    data = load_file(file_path)
    return Model(**data)


if __name__ == "__main__":
    # Example usage
    root_path = Path(__file__).parent.parent.parent.parent
    uploads_file_path = root_path / 'uploads'
    ast_file_path = uploads_file_path / 'featureModel_FormatPanel_Grid_1.json'
    model = load_model_json(
        ast_file_path)
    print(model.model_dump_json(indent=2))
