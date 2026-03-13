from typing import Any, Union

import json

import hashlib
import uuid
from bs4 import BeautifulSoup
import pandas as pd

from django.db import models
from qm_app.utils.logger import app_logger


def generate_uuid_from_content(content: str) -> str:
    # Create a SHA-256 hash of the content
    hasher = hashlib.sha256()
    # Ensure the content is encoded to bytes
    hasher.update(content.encode('utf-8'))
    hash_digest = hasher.digest()

    # Use the first 16 bytes of the hash to create a UUID
    generated_uuid = uuid.UUID(bytes=hash_digest[:16])

    return str(generated_uuid)


# def hash_content(content: str) -> str:
#     return hashlib.sha256(content.encode('utf-8')).hexdigest()


# def convert_dot_to_png(dot_file, output_folder):
#     # pip install graphviz
#     # pip install astor
#     # sudo apt-get install graphviz  # 对于 Debian/Ubuntu 系统
#     # brew install graphviz
#     os.makedirs(output_folder, exist_ok=True)

#     # 生成输出文件的完整路径
#     output_file = os.path.join(output_folder, os.path.basename(
#         dot_file).replace('.dot', '.png'))

#     try:
#         subprocess.run(['dot', '-Tpng', dot_file,
#                        '-o', output_file], check=True)
#         app_logger.info(f"Converted {dot_file} to {output_file}")
#     except subprocess.CalledProcessError as e:
#         app_logger.error(f"Error converting {dot_file}: {e}")


# def convert_dot_to_pngs(dot_folder, output_folder):
#     if not os.path.exists(dot_folder):
#         app_logger.error(f"Error: Input folder {dot_folder} does not exist.")
#         sys.exit(1)

#     files = os.listdir(dot_folder)

#     dot_files = [os.path.join(dot_folder, f)
#                  for f in files if f.endswith('.dot')]

#     for dot_file in dot_files:
#         convert_dot_to_png(dot_file, output_folder)


def extract_text_from_html(html_string: str) -> str:
    soup = BeautifulSoup(html_string, 'lxml')

    text_content = soup.get_text(separator='\n', strip=True)

    return text_content


def convert_json_to_excel(json_str: Union[str, list], json_file: str = None, output_file: str = None):
    if json_file:
        app_logger.info(f"Converting {json_file} to {output_file}")
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
    elif json_str:
        app_logger.info(f"Converting json string to {output_file}")
        if isinstance(json_str, list):
            data = json_str
        else:
            data = json.loads(json_str)  # 将 JSON 字符串解析为 Python 对象
    df = pd.json_normalize(data)
    df.to_excel(output_file, index=False, engine='openpyxl')
    app_logger.info(f"Converted {json_file} to {output_file}")


def convert_excel_to_json(excel_file, output_file):
    app_logger.info(f"Converting {excel_file} to {output_file}")
    df = pd.read_excel(excel_file, engine='openpyxl')
    data = df.to_dict(orient='records')
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)
    app_logger.info(f"Converted {excel_file} to {output_file}")
    return data


def trampoline(fn, *args, **kwargs):
    thunk = fn(*args, **kwargs)
    while callable(thunk):
        thunk = thunk()
    return thunk


def calculate_pass_ratio(nominator, denominator, decimal_places=4):
    if denominator == 0:
        return 0
    return round(nominator / denominator, decimal_places) * 100


def compare_build_versions(version1: str, version2: str, threshold=0) -> int:
    """Compare two build version strings.

    Returns:
        -1 if version1 < version2
         0 if version1 == version2
         1 if version1 > version2
    """
    if version1 is None and version2 is None:
        return 0
    if version1 is None:
        return -1
    if version2 is None:
        return 1

    # Split versions into parts and compare numerically
    parts1 = [int(x) for x in version1.split('.')]
    parts2 = [int(x) for x in version2.split('.')]

    # Pad shorter version with zeros
    max_len = max(len(parts1), len(parts2))
    parts1.extend([0] * (max_len - len(parts1)))
    parts2.extend([0] * (max_len - len(parts2)))

    for p1, p2 in zip(parts1, parts2):
        if p1 - p2 < threshold:
            return -1
        elif p1 - p2 > threshold:
            return 1

    return 0


def compare_build_number(current_build_number, previous_build_number, threshold=20):
    """
    compare the current build number with the previous build number, return true if it's recurring issue
    """
    if current_build_number is None or previous_build_number is None:
        return False
    current_build_number = current_build_number.split('.')
    previous_build_number = previous_build_number.split('.')
    if len(current_build_number) != len(previous_build_number):
        return False
    current_build_number_int = int(''.join(map(str, current_build_number)))
    previous_build_number_int = int(''.join(map(str, previous_build_number)))
    if current_build_number_int < previous_build_number_int:
        return False
    if current_build_number_int - previous_build_number_int <= threshold:
        return True
    else:
        return False
    # for i in range(len(current_build_number) - 1):
    #     if int(current_build_number[i]) < int(previous_build_number[i]):
    #         return False
    # if int(current_build_number[-1]) - int(previous_build_number[-1]) <= threshold:
    #     return True
    # else:
    #     return False

# Helper function to safely get attributes from either dict or ORM objects


def hash_content(content: Any) -> str:
    if not content:
        return ''

    def serialize_object(obj):
        """Recursively serialize objects to make them JSON-compatible"""
        if hasattr(obj, 'model_dump'):  # Pydantic models
            return obj.model_dump()
        elif hasattr(obj, '__dict__'):  # Regular objects with __dict__
            return {k: serialize_object(v) for k, v in obj.__dict__.items()}
        elif isinstance(obj, list):
            return [serialize_object(item) for item in obj]
        elif isinstance(obj, dict):
            return {k: serialize_object(v) for k, v in obj.items()}
        elif isinstance(obj, (str, int, float, bool, type(None))):
            return obj
        else:
            return str(obj)  # Fallback to string representation

    try:
        if isinstance(content, list):
            serialized_content = [serialize_object(item) for item in content]
            return hashlib.md5(
                json.dumps(serialized_content, sort_keys=True).encode('utf-8')
            ).hexdigest()
        elif isinstance(content, dict):
            serialized_content = serialize_object(content)
            return hashlib.md5(
                json.dumps(serialized_content, sort_keys=True).encode('utf-8')
            ).hexdigest()
        else:
            serialized_content = serialize_object(content)
            return hashlib.md5(
                json.dumps(serialized_content, sort_keys=True).encode('utf-8')
            ).hexdigest()
    except (TypeError, ValueError) as e:
        # If JSON serialization still fails, fall back to string hash
        app_logger.warning(f"JSON serialization failed for hash_content: {e}. Using string fallback.")
        return hashlib.md5(str(content).encode('utf-8')).hexdigest()


def get_attr(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


# if __name__ == "__main__":
#     # # 检查命令行参数
#     # if len(sys.argv) != 2:
#     #     print("Usage: python convert_dot_to_png.py <output_folder>")
#     #     sys.exit(1)
#     #
#     # output_folder = sys.argv[1]
#     # main(output_folder)
#     dot_folder = "/Users/xuyin/Documents/Repository/web-dossier/tests/wdio/utils/code_migration/cfg/cucumber"
#     output_folder = '/Users/xuyin/Documents/Repository/web-dossier/tests/wdio/utils/code_migration/cfg/cucumber/png'
#     convert_dot_to_pngs(dot_folder, output_folder)
