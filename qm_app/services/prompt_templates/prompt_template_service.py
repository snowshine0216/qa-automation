from typing import Union

import sys
from langchain_core.prompts import PromptTemplate
from pathlib import Path


current_dir = Path(__file__).parent


# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
from qm_app.utils.file_io import load_file


class PromptTemplateService:
    @classmethod
    def load_prompt_template(cls, **kwargs) -> Union[None, PromptTemplate]:
        prompt_file = kwargs.get('prompt_file')  # str
        template_name = kwargs.get('template_name')  # str
        prompt_file_path = current_dir / 'prompt_template_files' / prompt_file
        yaml_data = load_file(prompt_file_path)

        # Validate that yaml_data and content exist
        if not yaml_data:
            raise Exception(f"Failed to load YAML file: {prompt_file}")

        content = yaml_data.get('content')
        if not content:
            raise Exception(f"No 'content' key found in YAML file: {prompt_file}")

        for template in content:
            if template.get('name') == template_name:
                contents = template.get('content')
                prompt = PromptTemplate.from_template(
                    contents
                )
                return prompt
        raise Exception(f"Template {template_name} not found in {prompt_file}")


if __name__ == '__main__':
    data = PromptTemplateService().load_prompt_template(
        prompt_file='aba_result_analysis.yaml', template_name='aba-log-analysis')
    print(data)
