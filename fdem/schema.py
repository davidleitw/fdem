"""Convert JSON Schema properties into fdem field specifications."""

from collections.abc import Mapping
from typing import Any


_STRING_FORMATS = {"date": "date", "time": "time", "date-time": "datetime", "duration": "duration"}
_UNSUPPORTED = {
    "$dynamicRef", "additionalItems", "allOf", "const", "contains",
    "dependentSchemas", "else", "enum", "if", "not", "patternProperties",
    "prefixItems", "then",
}


def _schema(node, root, path, seen=()):
    if not isinstance(node, Mapping):
        raise ValueError(f"{path}: schema must be an object")
    if unsupported := _UNSUPPORTED.intersection(node):
        raise ValueError(f"{path}: {min(unsupported)} is not supported")
    union_keys = [key for key in ("anyOf", "oneOf") if key in node]
    if union_keys:
        # Every fdem field can be null, so X | None (Pydantic's Optional[X]) maps like X; other unions do not map.
        not_nullable = ValueError(f"{path}: {union_keys[0]} is supported only as one type or null (X | None)")
        if len(union_keys) != 1:
            raise not_nullable
        branches = node[union_keys[0]]
        if not isinstance(branches, list) or len(branches) != 2:
            raise not_nullable
        null_branches = [branch for branch in branches
                         if isinstance(branch, Mapping) and dict(branch) == {"type": "null"}]
        if len(null_branches) != 1:
            raise not_nullable
        branch = branches[0] if branches[1] is null_branches[0] else branches[1]
        if not isinstance(branch, Mapping):
            raise not_nullable
        outer = {key: value for key, value in node.items() if key not in ("anyOf", "oneOf")}
        if {"type", "properties", "items", "additionalProperties"}.intersection(outer):
            raise ValueError(f"{path}: {union_keys[0]} cannot be combined with a field shape")
        resolved = _schema(branch, root, path, seen)
        return _schema(dict(resolved) | outer, root, path, seen)
    if "$ref" in node:
        ref = node["$ref"]
        if not isinstance(ref, str) or (ref != "#" and not ref.startswith("#/")):
            raise ValueError(f"{path}: only local JSON Pointer references are supported")
        if ref in seen:
            raise ValueError(f"{path}: cyclic $ref {ref!r}")
        if {"type", "properties", "items", "additionalProperties"}.intersection(node):
            raise ValueError(f"{path}: a $ref cannot be combined with a field shape")
        target = root
        parts = ref[2:].split("/") if ref != "#" else ()
        for part in parts:
            key = part.replace("~1", "/").replace("~0", "~")
            if not isinstance(target, Mapping) or key not in target:
                raise ValueError(f"{path}: unresolved $ref {ref!r}")
            target = target[key]
        resolved = _schema(target, root, path, (*seen, ref))
        if "description" in node:
            return dict(resolved) | {"description": node["description"]}
        return resolved
    kind = node.get("type")
    if isinstance(kind, list):
        if (len(kind) != 2 or kind.count("null") != 1 or
                not all(isinstance(value, str) for value in kind)):
            raise ValueError(f"{path}: a type list is supported only as one type or null (X | None)")
        non_null = next(value for value in kind if value != "null")
        return _schema(dict(node) | {"type": non_null}, root, path, seen)
    if not isinstance(kind, str):
        raise ValueError(f"{path}: a single type is required")
    return node


def _instructions(schema, path):
    description = schema.get("description", "")
    if not isinstance(description, str):
        raise ValueError(f"{path}: description must be a string")
    return description


def _scalar(schema, path):
    kind = schema["type"]
    if kind == "string":
        fmt = schema.get("format", "")
        if not isinstance(fmt, str):
            raise ValueError(f"{path}: format must be a string")
        kind = _STRING_FORMATS.get(fmt, "text")
    elif kind in ("number", "integer"):
        kind = "number"
    else:
        raise ValueError(f"{path}: unsupported scalar type {kind!r}")
    spec = {"type": kind, "instructions": _instructions(schema, path)}
    if kind == "duration":
        spec["unit"] = "seconds"
    return spec


def _properties(schema, root, path, allow_lists):
    if schema["type"] != "object":
        raise ValueError(f"{path}: expected an object schema")
    if type(schema.get("additionalProperties", True)) is not bool:
        raise ValueError(f"{path}: typed additional properties are not supported")
    properties = schema.get("properties")
    if not isinstance(properties, Mapping) or not properties:
        raise ValueError(f"{path}: object must have nonempty properties")
    fields = {}
    for name, property_schema in properties.items():
        field_path = f"{path}.{name}"
        if not isinstance(name, str) or not name.isascii() or not any(char.isalpha() for char in name):
            raise ValueError(f"{field_path}: field names must be ASCII and contain a letter")
        prop = _schema(property_schema, root, field_path)
        if allow_lists and prop["type"] == "array":
            fields[name] = _list(prop, root, field_path)
        else:
            fields[name] = _scalar(prop, field_path)
    return fields


def _list(schema, root, path):
    item_path = f"{path}.items"
    item = _schema(schema.get("items"), root, item_path)
    instructions = _instructions(schema, path)
    if item["type"] == "object":
        return {"type": "list", "instructions": instructions,
                "items": _properties(item, root, item_path, allow_lists=False)}
    scalar = _scalar(item, item_path)
    spec = {"type": "list", "instructions": instructions, "items": scalar["type"]}
    if "unit" in scalar:
        spec["unit"] = scalar["unit"]
    return spec


def fields_from_json_schema(schema: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Convert a root object's scalar, list, and flat table properties to fdem fields.

    Nullable scalar fields, list items, and table cells use the same fdem types
    as their non-null branches. String formats date, time, date-time, and
    duration use matching fdem types.
    Local references are supported. Unsupported shapes raise ValueError with a
    property path.
    """
    return _properties(_schema(schema, schema, "fields"), schema, "fields", allow_lists=True)


def fields_from_pydantic(model_class: type) -> dict[str, dict[str, Any]]:
    """Convert a Pydantic v2 model, including nullable fields, through model_json_schema()."""
    method = getattr(model_class, "model_json_schema", None)
    if not callable(method):
        raise TypeError("model_class must provide model_json_schema()")
    return fields_from_json_schema(method())
