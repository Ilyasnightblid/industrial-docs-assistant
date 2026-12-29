"""Text normalisation shared by indexing and querying.

PostgreSQL's default parser splits "P-204" into two tokens, so every equipment
code also gets a single token ("p204"). worker_service/text.py holds the same rule.
"""

import re

EQUIPMENT_CODE = re.compile(r"(?<![A-Za-z])([A-Za-z]{1,4})-(\d{2,4})(?!\d)")


def code_tokens(text: str) -> list[str]:
    return [f"{letters}{digits}".lower() for letters, digits in EQUIPMENT_CODE.findall(text)]


def with_code_tokens(text: str) -> str:
    tokens = code_tokens(text)
    return f"{text} {' '.join(tokens)}" if tokens else text
