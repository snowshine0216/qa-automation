from typing import Union

import sys
from pathlib import Path

current_dir = Path(__file__).parent


# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
from qm_app.utils.file_io import load_file
from qm_app.utils.logger import app_logger as logger


class MigrationFileService:
    @classmethod
    def load_migration_file(cls, file_path: Path, type: str = None) -> Union[dict, str]:
        if not file_path or not file_path.exists():
            logger.warning(f"File {file_path} not found")
            if type == 'js':
                file_path = current_dir / 'wdio_migration_files' / 'example_spec_file.js'
            elif type == 'json':
                file_path = current_dir / 'wdio_migration_files' / 'code_mappings.json'
            else:
                logger.warning(f"type {type} not supported")
                return None
        try:
            # if file extension is .json, load as json
            return load_file(file_path)
        except Exception as e:
            raise Exception(f"Error loading file {file_path}: {e}")


if __name__ == '__main__':
    code_mapping_file = current_dir / 'wdio_migration_files' / 'code_mappings.json'
    spec_file = current_dir / 'wdio_migration_files' / 'example_spec_file.js'
    print(MigrationFileService().load_migration_file(code_mapping_file))
    print(MigrationFileService().load_migration_file(spec_file))
