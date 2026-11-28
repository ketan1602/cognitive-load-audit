"""A compact one-line rendering of an answer schema: keys, enums, nesting, nulls."""

from __future__ import annotations


def _object(schema: dict) -> str:
    props = schema.get("properties") or {}
    return "{" + ",".join(f'"{k}":{render(v)}' for k, v in props.items()) + "}"


def _array(schema: dict) -> str:
    return "[" + render(schema.get("items") or {}) + "]"


_BY_TYPE = {
    "object": _object,
    "array": _array,
    "string": lambda s: "str",
    "boolean": lambda s: "bool",
    "integer": lambda s: "int",
    "number": lambda s: "number",
}


def render(schema: dict) -> str:
    kind = schema.get("type")
    if "enum" in schema:
        return "<" + "|".join(str(v) for v in schema["enum"]) + ">"
    if isinstance(kind, list):
        inner = [k for k in kind if k != "null"]
        return render({**schema, "type": inner[0] if inner else "string"}) + "|null"
    return _BY_TYPE.get(kind, lambda s: "value")(schema)
