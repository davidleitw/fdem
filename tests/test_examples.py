"""Offline checks that the files in examples/ match the API and the library."""

import contextlib
import importlib.util
import io
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fdem import serve

EXAMPLES_DIR = Path(__file__).resolve().parents[1] / "examples"
REQUESTS = ("invoice.json", "notice.json")


def load_library_example():
    spec = importlib.util.spec_from_file_location("fdem_library_example", EXAMPLES_DIR / "library_example.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ReleaseExamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.requests = {name: json.loads((EXAMPLES_DIR / name).read_text(encoding="utf-8")) for name in REQUESTS}

    def test_synthetic_requests_pass_the_api_contract(self):
        for request in self.requests.values():
            self.assertIsNone(serve.validate(request))
        invoice, notice = self.requests["invoice.json"], self.requests["notice.json"]
        self.assertIn("宏達貿易有限公司", invoice["state"])
        self.assertEqual(invoice["fields"]["items"]["items"], {
            "description": {"type": "text", "instructions": "Line item description"},
            "amount": {"type": "number", "instructions": "Line item amount"},
        })
        self.assertEqual({spec["type"] for spec in notice["fields"].values()}, {"date", "time", "duration"})

    def test_library_example_calls_the_selected_backend_and_prints_the_full_result(self):
        library = load_library_example()
        image = EXAMPLES_DIR / "invoice.json"  # any file: the example only reads its bytes
        result = {"answers": {"seller": "Acme"}, "usage": {"prompt_tokens": 2}}
        cases = (
            ("invoice.json", [], "vllm", {}),
            ("notice.json", [], "vllm", {}),
            ("invoice.json", ["--backend", "transformers"], "transformers", {}),
            ("invoice.json", ["--image", str(image)], "vllm", {"image": image.read_bytes()}),
        )
        for name, flags, backend, extra in cases:
            with self.subTest(request=name, flags=flags), \
                 patch.dict(os.environ, {"MODEL_DIR": "local", "VLLM_URL": "http://server-b"}), \
                 patch.object(sys, "argv", ["library_example.py", str(EXAMPLES_DIR / name), *flags]), \
                 patch.object(library.Extractor, "vllm") as vllm, \
                 patch.object(library.Extractor, "transformers") as transformers, \
                 contextlib.redirect_stdout(io.StringIO()) as stdout:
                factory = vllm if backend == "vllm" else transformers
                factory.return_value.extract.return_value = result
                library.main()
                if backend == "vllm":
                    vllm.assert_called_once_with("local", vllm_url="http://server-b")
                    transformers.assert_not_called()
                else:
                    transformers.assert_called_once_with("local")
                    vllm.assert_not_called()
                factory.return_value.extract.assert_called_once_with(**self.requests[name], **extra)
                self.assertEqual(json.loads(stdout.getvalue()), result)


if __name__ == "__main__":
    unittest.main()
