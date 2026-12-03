"""The wire contract is JSON Schema; Python and TypeScript consume the same files."""
from __future__ import annotations

from importlib.resources import files
from datetime import datetime
import json
import re
from jsonschema import Draft202012Validator, FormatChecker

CHECKER=FormatChecker()

@CHECKER.checks('date-time',raises=ValueError)
def check_timestamp(value):
    # jsonschema's built-in RFC3339 checker otherwise needs an optional extra.
    if not isinstance(value,str):
        return True
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[Zz]|[+-]\d{2}:\d{2})',value):
        return False
    return datetime.fromisoformat(value.upper().replace('Z','+00:00')).tzinfo is not None


def validate(name: str, record: dict) -> dict:
    schema = json.loads(files("evodsh").joinpath(f"schemas/{name}.schema.json").read_text())
    Draft202012Validator(schema, format_checker=CHECKER).validate(record)
    return record
