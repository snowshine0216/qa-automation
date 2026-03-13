import re


def sanitize_text(text: str) -> str:
    """
    Sanitize text by removing special characters and converting to lowercase
    remove backslashes before double quotes, remove newline characters, remove leading and trailing double quotes, 
    remove tab characters, remove leading and trailing spaces, remove carriage return characters
    """
    if not text:
        return text
    # to lower case
    text = text.lower().strip()
    # remove backslashes before quotes
    cleaned_string = text.replace(r'\"', '"')
    cleaned_string = re.sub(r'\\([\'"])', r'\1', cleaned_string)
    # remove newline characters
    cleaned_string = re.sub(r'\\n', '', cleaned_string)
    # remove tab characters
    cleaned_string = re.sub(r'\\t', '', cleaned_string)
    # remove carriage return characters
    cleaned_string = re.sub(r'\\r', '', cleaned_string)
    return cleaned_string
