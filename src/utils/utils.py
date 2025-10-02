import json
import re


def extract_and_parse_json(llm_response_string: str):
    """Robustly extracts and parses JSON from LLM output (Markdown fences, etc.)."""
    markdown_match = re.search(r'```(?:\w+\n)?\s*(.*?)\s*```', llm_response_string, re.DOTALL)
    json_string = None

    if markdown_match:
        json_string = markdown_match.group(1).strip()
    elif '{' in llm_response_string and '}' in llm_response_string:
        try:
            start_index = llm_response_string.index('{')
            end_index = llm_response_string.rindex('}')
            json_string = llm_response_string[start_index: end_index + 1].strip()
        except ValueError:
            pass

    if json_string:
        try:
            return json.loads(json_string)
        except json.JSONDecodeError as e:
            print(f"JSONDecodeError on content: {json_string[:50]}... Error: {e}")
            return None

    return None