"""Offline checks that the files in examples/ match the API and the library."""

import base64
import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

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

    @unittest.skipUnless(shutil.which("node"), "Node.js is required for the JavaScript example")
    def test_node_example_sends_text_and_base64_image_requests(self):
        stub = """
            const calls = [];
            globalThis.fetch = async (url, options) => {
                const body = JSON.parse(options.body);
                calls.push({ url: String(url), method: options.method, headers: options.headers, body });
                const answers = { invoice_number: body.image ? "INV-IMAGE" : "INV-TEXT" };
                return { ok: true, json: async () => ({ answers }) };
            };
            await import("./examples/extract.mjs");
            console.error(JSON.stringify(calls));
        """
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / "invoice.png"
            Image.new("RGB", (1, 1)).save(image)
            run = subprocess.run(
                ["node", "--input-type=module", "-e", stub, "--", "extract.mjs", str(image)],
                cwd=EXAMPLES_DIR.parent,
                env={**os.environ, "API_URL": "http://fdem.example:8000"},
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            encoded_image = base64.b64encode(image.read_bytes()).decode("ascii")

        calls = json.loads(run.stderr)
        self.assertEqual(len(calls), 2)
        invoice = self.requests["invoice.json"]
        for call, body in zip(calls, (invoice, {"fields": invoice["fields"], "image": encoded_image})):
            self.assertEqual(call, {
                "url": "http://fdem.example:8000/v1/extract",
                "method": "POST",
                "headers": {"Content-Type": "application/json"},
                "body": body,
            })
            self.assertIsNone(serve.validate(call["body"]))
        self.assertEqual([json.loads(line) for line in run.stdout.splitlines()],
                         [{"invoice_number": "INV-TEXT"}, {"invoice_number": "INV-IMAGE"}])


if __name__ == "__main__":
    unittest.main()
