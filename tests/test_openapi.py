import ast
import unittest
from pathlib import Path

import yaml

from fdem import extract, serve


ROOT = Path(__file__).parents[1]
SPEC_PATH = ROOT / "docs" / "openapi.yaml"


def load_spec():
    with SPEC_PATH.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def handler_methods(source):
    """Read the route literals from the nested HTTP handler without starting a model server."""
    tree = ast.parse(source)
    routes = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef) or not node.name.startswith("do_"):
            continue
        method = node.name[3:].lower()
        for compare in ast.walk(node):
            if not (isinstance(compare, ast.Compare) and len(compare.ops) == 1 and len(compare.comparators) == 1):
                continue
            left = compare.left
            if not (isinstance(left, ast.Attribute) and left.attr == "path" and
                    isinstance(left.value, ast.Name) and left.value.id == "self"):
                continue
            literal = compare.comparators[0]
            if not (isinstance(literal, ast.Constant) and isinstance(literal.value, str)):
                continue
            if isinstance(compare.ops[0], (ast.Eq, ast.NotEq)):
                routes.setdefault(literal.value, set()).add(method)
    return routes


class ErrorCodeVisitor(ast.NodeVisitor):
    """Collect error-code literals from the helpers that construct API errors."""

    CALLS = {
        "invalid": (None, 0),
        "_media_failure": (0, 1),
        "ExtractionError": (0, 1),
        "fail": (0, 1),
    }

    def __init__(self):
        self.by_status = {}
        self.codes = set()

    @staticmethod
    def literals(node):
        return {child.value for child in ast.walk(node)
                if isinstance(child, ast.Constant) and isinstance(child.value, str)}

    @classmethod
    def code_literals(cls, node):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return {node.value}
        if isinstance(node, ast.IfExp):
            return cls.code_literals(node.body) | cls.code_literals(node.orelse)
        return set()

    def visit_FunctionDef(self, node):
        for argument, default in zip(node.args.args[-len(node.args.defaults):], node.args.defaults):
            if argument.arg == "code":
                self.codes.update(self.literals(default))
                self.by_status.setdefault("400", set()).update(self.literals(default))
        self.generic_visit(node)

    def visit_Call(self, node):
        function = node.func.id if isinstance(node.func, ast.Name) else (
            node.func.attr if isinstance(node.func, ast.Attribute) else None)
        if function in self.CALLS:
            status_index, code_index = self.CALLS[function]
            codes = self.code_literals(node.args[code_index]) if len(node.args) > code_index else set()
            self.codes.update(codes)
            if function == "invalid":
                self.by_status.setdefault("400", set()).update(codes)
            elif function == "fail" and isinstance(node.func, ast.Name):
                self.by_status.setdefault("400", set()).update(codes)
            elif status_index is not None and node.args:
                status = node.args[status_index]
                if isinstance(status, ast.Constant) and isinstance(status.value, int):
                    self.by_status.setdefault(str(status.value), set()).update(codes)
        self.generic_visit(node)


class OpenAPIContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = load_spec()
        cls.source = Path(serve.__file__).read_text(encoding="utf-8")

    def test_is_openapi_31_and_routes_follow_http_handler(self):
        self.assertEqual(self.spec["openapi"], "3.1.0")
        routes = handler_methods(self.source)
        self.assertEqual(set(self.spec["paths"]), set(routes))
        for path, methods in routes.items():
            self.assertEqual(set(self.spec["paths"][path]), methods)

    def test_request_required_keys_and_material_variants_follow_validation(self):
        request = self.spec["paths"]["/v1/extract"]["post"]["requestBody"]["content"]["application/json"]["schema"]
        request = self.spec["components"]["schemas"][request["$ref"].rsplit("/", 1)[1]]
        self.assertEqual(set(request["required"]), {"fields"})
        self.assertEqual(
            [set(branch["required"]) for branch in request["anyOf"]],
            [{"state"}, {"image"}, {"pdf"}],
        )
        self.assertIn("fields", request["properties"])

        fields = {"name": {"type": "text"}}
        for branch in request["anyOf"]:
            keys = set(request["required"]) | set(branch["required"])
            values = {"fields": fields, "state": "text", "image": "base64", "pdf": "base64"}
            body = {key: values[key] for key in keys}
            with self.subTest(variant=branch["title"]):
                self.assertIsNone(serve.validate(body))
                for key in keys:
                    error = serve.validate({name: value for name, value in body.items() if name != key})
                    self.assertEqual((error or {}).get("code"), "invalid_request", f"{key} must be required")

    def test_error_codes_in_spec_match_error_constructors_in_serve(self):
        visitor = ErrorCodeVisitor()
        visitor.visit(ast.parse(self.source))
        error_codes = set(self.spec["components"]["schemas"]["ErrorCode"]["enum"])
        self.assertEqual(error_codes, visitor.codes)

        responses = self.spec["paths"]["/v1/extract"]["post"]["responses"]
        response_codes = {
            status: set(response.get("x-error-codes", []))
            for status, response in responses.items()
            if "x-error-codes" in response
        }
        self.assertEqual(set().union(*response_codes.values()), error_codes)
        self.assertEqual(response_codes, visitor.by_status)

    def test_success_response_has_every_section_serve_always_returns(self):
        response = self.spec["components"]["schemas"]["ExtractResponse"]
        self.assertEqual(
            set(response["required"]),
            {"answers", "confidence", "null_reasons", "spans", "unresolved", "inferred",
             "dropped", "checked", "model", "usage"},
        )
        self.assertIn("state", response["properties"])

    def test_model_backends_and_nullable_confidence(self):
        schemas = self.spec["components"]["schemas"]
        properties = schemas["ModelInfo"]["properties"]
        self.assertEqual(set(properties["backend"]["enum"]), {"vllm", "chat", "transformers"})
        self.assertEqual(tuple(properties["server_kind"]["enum"]), extract.CHAT_SERVER_KINDS)
        confidence = schemas["Confidence"]["additionalProperties"]
        self.assertEqual(set(confidence["type"]), {"number", "null"})
        self.assertEqual((confidence["minimum"], confidence["maximum"]), (0, 1))


if __name__ == "__main__":
    unittest.main()
