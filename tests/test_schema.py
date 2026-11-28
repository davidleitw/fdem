"""JSON Schema and Pydantic field adapters."""

import unittest

from fdem import fields_from_json_schema, fields_from_pydantic
from fdem.serve import validate


class SchemaFields(unittest.TestCase):
    def test_maps_supported_scalars_arrays_and_descriptions(self):
        schema = {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Customer name"},
                "born": {"type": "string", "format": "date"},
                "meeting": {"type": "string", "format": "time"},
                "updated": {"type": "string", "format": "date-time"},
                "wait": {"type": "string", "format": "duration"},
                "amount": {"type": "number"},
                "count": {"type": "integer"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "counts": {"type": "array", "items": {"type": "integer"}},
                "delays": {"type": "array", "items": {"type": "string", "format": "duration"}},
            },
        }
        fields = fields_from_json_schema(schema)
        self.assertEqual(fields, {
            "name": {"type": "text", "instructions": "Customer name"},
            "born": {"type": "date", "instructions": ""},
            "meeting": {"type": "time", "instructions": ""},
            "updated": {"type": "datetime", "instructions": ""},
            "wait": {"type": "duration", "instructions": "", "unit": "seconds"},
            "amount": {"type": "number", "instructions": ""},
            "count": {"type": "number", "instructions": ""},
            "tags": {"type": "list", "instructions": "", "items": "text"},
            "counts": {"type": "list", "instructions": "", "items": "number"},
            "delays": {"type": "list", "instructions": "", "items": "duration", "unit": "seconds"},
        })
        self.assertIsNone(validate({"state": "Sample document.", "fields": fields}))

    def test_local_refs_build_flat_table_rows(self):
        schema = {
            "$defs": {"Line": {"type": "object", "properties": {
                "label": {"type": "string", "description": "Line label"},
                "total": {"type": "number"},
            }}},
            "type": "object",
            "properties": {
                "lines": {"type": "array", "description": "Invoice lines",
                          "items": {"$ref": "#/$defs/Line"}},
            },
        }
        self.assertEqual(fields_from_json_schema(schema), {
            "lines": {"type": "list", "instructions": "Invoice lines", "items": {
                "label": {"type": "text", "instructions": "Line label"},
                "total": {"type": "number", "instructions": ""},
            }},
        })

    def test_nullable_scalars_list_items_and_table_cells_map_like_their_type(self):
        schema = {
            "type": "object",
            "properties": {
                "title": {"anyOf": [
                    {"type": "string", "description": "Branch description"},
                    {"type": "null"},
                ], "description": "Outer description"},
                "when": {"type": ["null", "string"], "format": "date"},
                "tags": {"type": "array", "items": {
                    "oneOf": [{"type": "string"}, {"type": "null"}],
                }},
                "rows": {"type": "array", "items": {"type": "object", "properties": {
                    "amount": {"anyOf": [
                        {"type": "number", "description": "Cell branch"},
                        {"type": "null"},
                    ], "description": "Cell description"},
                }}},
            },
        }
        self.assertEqual(fields_from_json_schema(schema), {
            "title": {"type": "text", "instructions": "Outer description"},
            "when": {"type": "date", "instructions": ""},
            "tags": {"type": "list", "instructions": "", "items": "text"},
            "rows": {"type": "list", "instructions": "", "items": {
                "amount": {"type": "number", "instructions": "Cell description"},
            }},
        })

    def test_nullable_union_outer_description_wins_over_ref_branch(self):
        schema = {
            "$defs": {"Value": {"type": "string", "description": "Branch description"}},
            "type": "object",
            "properties": {"value": {"oneOf": [
                {"$ref": "#/$defs/Value"},
                {"type": "null"},
            ], "description": "Outer description"}},
        }
        self.assertEqual(fields_from_json_schema(schema), {
            "value": {"type": "text", "instructions": "Outer description"},
        })

    def test_pydantic_optional_table_keeps_its_rows(self):
        # The shape Pydantic v2 writes for lines: list[Line] | None = None with amount: float | None = None.
        schema = {
            "$defs": {"Line": {"type": "object", "title": "Line", "properties": {
                "amount": {"anyOf": [{"type": "number"}, {"type": "null"}], "default": None, "title": "Amount"},
            }}},
            "type": "object",
            "properties": {"lines": {"anyOf": [{"type": "array", "items": {"$ref": "#/$defs/Line"}}, {"type": "null"}],
                                     "default": None, "title": "Lines"}},
        }
        self.assertEqual(fields_from_json_schema(schema), {
            "lines": {"type": "list", "instructions": "", "items": {"amount": {"type": "number", "instructions": ""}}},
        })

    def test_pydantic_adapter_only_needs_model_json_schema(self):
        class Model:
            @classmethod
            def model_json_schema(cls):
                return {"type": "object", "properties": {"title": {"type": "string"}}}

        self.assertEqual(fields_from_pydantic(Model), {
            "title": {"type": "text", "instructions": ""},
        })

    def test_rejects_unsupported_shapes_with_property_paths(self):
        cases = (
            ("enabled", {"type": "boolean"}, "fields.enabled"),
            ("status", {"type": "string", "enum": ["open", "closed"]}, "fields.status"),
            ("value", {"anyOf": [{"type": "string"}, {"type": "number"}]}, "fields.value"),
            ("many", {"oneOf": [{"type": "string"}, {"type": "number"}, {"type": "null"}]},
             "fields.many"),
            ("types", {"type": ["string", "number", "null"]}, "fields.types"),
            ("shaped", {"type": "number", "anyOf": [{"type": "string"}, {"type": "null"}]}, "fields.shaped"),
            ("address", {"type": "object", "properties": {"city": {"type": "string"}}},
             "fields.address"),
            ("rows", {"type": "array", "items": {"type": "object", "properties": {
                "address": {"type": "object", "properties": {"city": {"type": "string"}}},
            }}}, "fields.rows.items.address"),
        )
        for name, property_schema, path in cases:
            with self.subTest(property=name):
                schema = {"type": "object", "properties": {name: property_schema}}
                with self.assertRaisesRegex(ValueError, path):
                    fields_from_json_schema(schema)

    def test_rejects_malformed_format_and_refs_with_paths(self):
        for property_schema, path in (
                ({"type": "string", "format": {"name": "date"}}, "fields.when"),
                ({"$ref": "#/$defs/Missing"}, "fields.row"),
        ):
            with self.subTest(property_schema=property_schema):
                schema = {"type": "object", "properties": {
                    "when" if "format" in property_schema else "row": property_schema,
                }}
                with self.assertRaisesRegex(ValueError, path):
                    fields_from_json_schema(schema)


if __name__ == "__main__":
    unittest.main()
