"""Puts a tool's plain parameters into the fields the chosen model has.

The model's own schema decides what a field is called and which values it takes. What this file does not check, the API does: it
looks at every request before it runs and charges nothing for one it refuses.
"""

import json
from typing import Any

Schema = dict[str, Any]

#: The names a plain parameter goes by, best first.
NAMES = {
    "prompt": ("prompt", "text", "instruction"),
    "text": ("text", "prompt"),
    "pictures": ("image_urls", "image_url", "image", "input_image"),
    "videos": ("video_urls", "video_url", "video"),
    "sounds": ("audio_urls", "audio_url", "audio"),
}
FILES = {"pictures": "picture", "videos": "video", "sounds": "sound"}

#: The content filter stays as the API sets it: this plugin has no switch for it.
FILTER_SWITCHES = frozenset({"nsfw_checker", "enable_safety_checker", "safety_tolerance"})


class InputError(ValueError):
    """Something the person can put right. Nothing was sent to a model and nothing was charged."""


def settings_of(schema: Schema) -> dict[str, Any]:
    """The settings a person may choose, without the filter switches and the fields kept for old callers."""
    fields = schema.get("properties", {})
    return {name: field for name, field in fields.items() if name not in FILTER_SWITCHES and not field.get("x-legacy")}


def read_settings(text: str | None) -> dict[str, Any]:
    """What stands in "More settings"."""
    if not text or not text.strip():
        return {}
    try:
        settings = json.loads(text)
    except json.JSONDecodeError as error:
        raise InputError(f'More settings must be JSON, like {{"seed": 7}}. {error.msg} at character {error.pos + 1}.') from None
    if not isinstance(settings, dict):
        raise InputError('More settings must be one JSON object, like {"seed": 7}.')
    if switches := FILTER_SWITCHES & settings.keys():
        raise InputError(f'"{min(switches)}" cannot be set here: the content filter stays on.')
    return settings


def build(name: str, schema: Schema, given: dict[str, Any], settings: dict[str, Any]) -> dict[str, Any]:
    """The body for this model: what the tool was given, then the other settings. Raises where the model does not take it."""
    fields = settings_of(schema)
    takes = f"It takes: {', '.join(sorted(fields))}."
    body: dict[str, Any] = {}
    for parameter, value in given.items():
        field = _field_for(fields, parameter)
        if field is None:
            what = f"no {FILES[parameter]}" if parameter in FILES else f'no setting called "{parameter}"'
            raise InputError(f"{name} takes {what}. {takes}")
        body[field] = _files(name, field, fields[field], value) if parameter in FILES else _fit(field, fields[field], value)
    for field, value in settings.items():
        if field not in fields:
            raise InputError(f'{name} has no setting called "{field}". {takes}')
        body[field] = _fit(field, fields[field], value)
    if missing := [field for field in schema.get("required", ()) if field not in body]:
        raise InputError(f"{name} also needs: {', '.join(missing)}. {takes}")
    return body


def _field_for(fields: dict[str, Any], parameter: str) -> str | None:
    kinds = ("array", "string") if parameter in FILES else None
    for name in NAMES.get(parameter, (parameter,)):
        if name in fields and (kinds is None or fields[name].get("type") in kinds):
            return name
    return None


def _files(name: str, field: str, rule: dict[str, Any], files: list[Any]) -> Any:
    most = rule.get("maxItems") if rule.get("type") == "array" else 1
    if most and len(files) > most:
        raise InputError(f"{name} takes at most {most} file{'' if most == 1 else 's'} in {field}, not {len(files)}.")
    return files if rule.get("type") == "array" else files[0]


def _plain(value: Any) -> str:
    return str(int(value)) if isinstance(value, float) and value.is_integer() else str(value).strip()


def _fit(name: str, rule: dict[str, Any], value: Any) -> Any:
    """Dify hands a number over as 5.0 and a choice as text; the model may want 5 or "5"."""
    if "enum" in rule:
        for option in rule["enum"]:
            if _plain(option).lower() == _plain(value).lower():
                return option
        raise InputError(f"{name} can be {', '.join(_plain(option) for option in rule['enum'])}, not {_plain(value)}.")
    if rule.get("type") == "integer" and isinstance(value, float) and value.is_integer():
        return int(value)
    return value
