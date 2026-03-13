import json
from pathlib import Path
from typing import Callable
import yaml


def load_file(file_path: str | Path) -> dict | str:
    try:
        if isinstance(file_path, str):
            file_path = Path(file_path)
        assert file_path.exists(), f"File {file_path} does not exist"
        assert file_path.is_file(), f"File {file_path} is not a file"
        if file_path.suffix == '.yaml':
            return load_file_impl(file_path, yaml.safe_load)
        elif file_path.suffix == '.json':
            return load_file_impl(file_path, json.load)
        else:
            return load_file_impl(file_path, lambda file: file.read())
    except Exception as e:
        raise Exception(f"Error loading file {file_path}: {e}")


def load_file_impl(file_path: str | Path, func: Callable) -> dict | str:
    try:
        with open(file_path, 'r', encoding='utf-8') as file:
            return func(file)
    except FileNotFoundError:
        raise FileNotFoundError(f"File not found: {file_path}")
    except PermissionError:
        raise PermissionError(f"Permission denied for file: {file_path}")
    except yaml.YAMLError as e:
        raise yaml.YAMLError(f"Error parsing YAML file {file_path}. Details: {e}")
    except json.JSONDecodeError as e:
        raise json.JSONDecodeError(f"Error parsing JSON file {file_path}. Details: {e}")
    except Exception as e:
        raise Exception(f"Unexpected error loading file {file_path}: {e}")
