"""Offline checks of the vLLM client, the library and the HTTP API against a fake vLLM server. No model is loaded.

Run from the repository root: python -m pytest tests
"""
import concurrent.futures
import contextlib
import http.client
import io
import json
import math
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from unittest.mock import Mock, patch

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from fdem import Extractor, ExtractionError, extract, serve


def make_model_dir(case, prompt_version="general-v7-en"):
    """A model directory holding only fdem.json; tests patch in the tokenizer and the model."""
    directory = tempfile.TemporaryDirectory()
    case.addCleanup(directory.cleanup)
    if prompt_version is not None:
        (Path(directory.name) / "fdem.json").write_text(json.dumps({"prompt_version": prompt_version}))
    return directory.name


class FakeTokenizer:
    all_special_ids = [2, 3, 4]
    pad_token_id = 0
    eos_token_id = 2
    padding_side = "right"

    def __init__(self):
        self.calls = []

    def get_added_vocab(self):
        return {"<|im_end|>": 3, "<|endoftext|>": 2}

    def apply_chat_template(self, messages, **kwargs):
        assert kwargs == {"tokenize": False, "add_generation_prompt": True, "enable_thinking": False}
        return "\n".join(f"{m['role']}:{m['content']}" for m in messages) + "\nassistant:"

    def encode(self, text):
        return [100 + byte for byte in text.encode("utf-8")]

    def __call__(self, text, **kwargs):
        self.calls.append((text, kwargs))
        if isinstance(text, list):
            return {"input_ids": [self.encode(item) for item in text]}
        return {"input_ids": self.encode(text)}


class MemoryResponse(io.BytesIO):
    def __init__(self, data, status):
        super().__init__(data)
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class FakeVLLMServer:
    def __init__(self, owner):
        self.owner = owner
        self.models_payload = {"data": [{"id": "served-model"}]}
        self.models_status = 200
        self.completion_status = 200
        self.completion_payload = None
        self.raw_output = '{"seller": "小林書店"}'
        self.token_ids = None
        self.token_logprobs = None
        self.usage = None
        self.stop_ids = [4, 3, 2]
        self.delay = 0
        self.requests = []
        self.active = 0
        self.peak = 0
        self.lock = threading.Lock()
        self.thread = None
        self.server = None
        self.transport_patch = None
        self.url = "http://127.0.0.1:8091"
        server_state = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def reply(self, status, payload):
                if isinstance(payload, bytes):
                    data = payload
                elif isinstance(payload, str):
                    data = payload.encode()
                else:
                    data = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path != "/v1/models":
                    return self.reply(404, {"error": "not_found"})
                return self.reply(server_state.models_status, server_state.models_payload)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
                with server_state.lock:
                    server_state.requests.append(body)
                    server_state.active += 1
                    server_state.peak = max(server_state.peak, server_state.active)
                try:
                    if server_state.delay:
                        time.sleep(server_state.delay)
                    if self.path not in ("/v1/completions", "/v1/chat/completions"):
                        return self.reply(404, {"error": "not_found"})
                    if server_state.completion_payload is not None:
                        payload = server_state.completion_payload
                    else:
                        ids = server_state.token_ids
                        if ids is None:
                            ids = owner.tokenizer.encode(server_state.raw_output) + list(server_state.stop_ids)
                        chat = self.path == "/v1/chat/completions"
                        choice = ({"message": {"role": "assistant", "content": server_state.raw_output}} if chat else
                                  {"text": server_state.raw_output}) | {"finish_reason": "stop"}
                        if body.get("logprobs") == 0 or body.get("logprobs") is True:
                            generated_ids = list(ids)
                            logs = server_state.token_logprobs
                            if logs is None:
                                logs = [-0.1] * len(generated_ids)
                            choice["logprobs"] = {
                                "tokens": [f"token_id:{token_id}" for token_id in generated_ids],
                                "token_logprobs": list(logs),
                            }
                            if chat:
                                choice["logprobs"] = {"content": [
                                    {"token": f"token_id:{token_id}", "logprob": lp, "top_logprobs": []}
                                    for token_id, lp in zip(generated_ids, logs)
                                ]}
                        payload = {"choices": [choice]}
                        if server_state.usage is not None:
                            payload["usage"] = server_state.usage
                        elif chat:
                            payload["usage"] = {"prompt_tokens": 100, "completion_tokens": len(ids)}
                    return self.reply(server_state.completion_status, payload)
                finally:
                    with server_state.lock:
                        server_state.active -= 1

        self.handler = Handler

    def start(self):
        try:
            self.server = ThreadingHTTPServer(("127.0.0.1", 0), self.handler)
        except PermissionError:  # sandboxes that forbid binding a port: serve the same handler in memory
            self.transport_patch = patch.object(extract, "urlopen", side_effect=self.memory_urlopen)
            self.transport_patch.start()
            self.owner.addCleanup(self.transport_patch.stop)
            return
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.owner.addCleanup(self.close)

    def close(self):
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.thread.join()

    def memory_urlopen(self, request, timeout=300):
        instance = object.__new__(self.handler)
        instance.path = urlsplit(request.full_url).path
        instance.rfile = io.BytesIO(request.data or b"")
        instance.wfile = io.BytesIO()
        instance.headers = {"Content-Length": str(len(request.data or b""))}
        statuses = []
        instance.send_response = statuses.append
        instance.send_header = lambda *args: None
        instance.end_headers = lambda: None
        if request.get_method() == "GET":
            instance.do_GET()
        else:
            instance.do_POST()
        status = statuses[0]
        data = instance.wfile.getvalue()
        if status >= 400:
            raise urllib.error.HTTPError(request.full_url, status, "fake server error", {}, io.BytesIO(data))
        return MemoryResponse(data, status)

    def completion_requests(self):
        with self.lock:
            return list(self.requests)

    def reset_activity(self):
        with self.lock:
            self.requests.clear()
            self.active = 0
            self.peak = 0


class VLLMFixture(unittest.TestCase):
    def setUp(self):
        self.tokenizer = FakeTokenizer()
        self.model_dir = make_model_dir(self)
        self.server = FakeVLLMServer(self)
        self.server.start()

    def make_client(self):
        with patch.object(extract.AutoTokenizer, "from_pretrained", return_value=self.tokenizer) as loader:
            tokenizer, model = extract.load_model("local-model", "vllm", vllm_url=self.server.url)
        loader.assert_called_once_with("local-model", local_files_only=True)
        self.assertEqual(tokenizer, self.tokenizer)
        self.assertEqual(model.model_id, "served-model")
        return tokenizer, model


class VLLMTests(VLLMFixture):
    def test_load_discovers_single_served_model_and_builds_exact_completion_body(self):
        tokenizer, model = self.make_client()
        self.server.raw_output = "done"
        self.server.token_ids = [51, 52, 3, 53, 2]
        self.server.token_logprobs = [-0.1, -0.2, -0.3, -0.4, -0.5]
        self.server.usage = {"completion_tokens": 8}

        result = extract.generate(model, tokenizer, ["prompt"], "vllm", logprobs=True)[0]

        self.assertEqual(result, ("done", 8, [51, 52], [-0.1, -0.2]))
        body = self.server.completion_requests()[0]
        self.assertEqual(body, {
            "model": "served-model",
            "prompt": tokenizer("prompt")["input_ids"],
            "temperature": 0,
            "max_tokens": extract.MAX_NEW_TOKENS,
            "stream": False,
            "skip_special_tokens": True,
            "logprobs": 0,
            "return_tokens_as_token_ids": True,
        })
        self.assertEqual(tokenizer.padding_side, "right")

    def test_logprobs_flags_and_fallback_token_counts(self):
        tokenizer, model = self.make_client()
        self.server.raw_output = "plain"
        self.server.usage = {"prompt_tokens": 4}
        text, count, ids, logs = extract.generate(model, tokenizer, ["plain"], "vllm")[0]
        self.assertEqual((text, count, ids, logs), ("plain", len(self.tokenizer.encode("plain")), None, None))
        body = self.server.completion_requests()[-1]
        self.assertNotIn("logprobs", body)
        self.assertNotIn("return_tokens_as_token_ids", body)

        self.server.raw_output = "answer"
        encoded = self.tokenizer.encode("answer")
        self.server.token_ids = encoded + [4, 3, 2]
        self.server.token_logprobs = [-0.2] * len(encoded) + [-0.3, -0.4, -0.5]
        self.server.usage = {"prompt_tokens": 9}
        self.assertEqual(extract.generate(model, tokenizer, ["answer"], "vllm", logprobs=True)[0],
                         ("answer", len(encoded) + 1, encoded, [-0.2] * len(encoded)))

    def test_cached_prompt_tokens_are_optional_validated_and_request_local(self):
        tokenizer, model = self.make_client()
        prompt = "prompt"
        prompt_tokens = len(tokenizer(prompt)["input_ids"])
        self.server.raw_output = "done"
        self.server.usage = {
            "completion_tokens": 4,
            "prompt_tokens_details": {"cached_tokens": prompt_tokens},
        }
        first_usage = {}
        extract.generate(model, tokenizer, [prompt], "vllm", usage=first_usage)
        self.assertEqual(first_usage["cached_tokens"], prompt_tokens)

        self.server.usage = {"completion_tokens": 4}
        second_usage = {}
        extract.generate(model, tokenizer, [prompt], "vllm", usage=second_usage)
        self.assertIsNone(second_usage["cached_tokens"])
        self.assertEqual(first_usage["cached_tokens"], prompt_tokens)

        for details in (
            {"cached_tokens": True},
            {"cached_tokens": -1},
            {"cached_tokens": prompt_tokens + 1},
            {"cached_tokens": 1.0},
            "malformed",
        ):
            with self.subTest(details=details):
                self.server.usage = {"prompt_tokens_details": details}
                with self.assertRaises(extract.ModelServerError):
                    extract.generate(model, tokenizer, [prompt], "vllm")

    def test_extract_parses_answers_and_computes_value_log_probability(self):
        tokenizer, model = self.make_client()
        raw = json.dumps({"seller": "小林書店"}, ensure_ascii=False)
        ids = tokenizer.encode(raw)
        logs = [-0.1] * len(ids)
        logs[raw.index("林")] = -0.83
        self.server.raw_output = raw
        self.server.token_ids = ids + [4, 3, 2]
        self.server.token_logprobs = logs + [-0.2, -0.3, -0.4]
        self.server.usage = {"prompt_tokens": 5}

        result = extract.extract(model, tokenizer, "vllm", "賣家：小林書店。",
                                 {"seller": {"type": "text", "instructions": "賣家名稱"}}, "general-v7-en",
                                 logprobs=True)

        self.assertTrue(result["format_ok"])
        self.assertEqual(result["answers"], {"seller": "小林書店"})
        self.assertEqual(result["lp_min"], {"seller": -0.83})
        self.assertEqual(result["output_tokens"], len(ids) + 1)
        self.assertEqual(len(self.server.completion_requests()), 1)

    def test_overlimit_prompt_does_not_send_a_completion(self):
        tokenizer, model = self.make_client()
        fields = {"seller": {"type": "text", "instructions": "賣家名稱"}}
        result = extract.extract(model, tokenizer, "vllm", "x" * extract.MAX_TOTAL_TOKENS, fields, "general-v7-en",
                                 logprobs=True)
        self.assertEqual(result["errors"], ["input_too_long"])
        with patch.object(extract, "MAX_TOTAL_TOKENS", 0):
            result = extract.extract_many(model, tokenizer, "vllm", [("賣家：小林書店。", fields)], "general-v7-en")
        self.assertEqual(result[0]["errors"], ["input_too_long"])
        self.assertFalse(self.server.completion_requests())

    def test_models_response_must_be_valid_and_list_exactly_one_model(self):
        for response in (b"not-json", {"data": []}, {"data": [{"id": "a"}, {"id": "b"}]}):
            with self.subTest(response=response):
                self.server.models_payload = response
                self.server.reset_activity()
                with patch.object(extract.AutoTokenizer, "from_pretrained", return_value=self.tokenizer):
                    with self.assertRaises(extract.ModelServerError):
                        extract.load_model("local-model", "vllm", vllm_url=self.server.url)
                self.assertEqual(len(self.server.completion_requests()), 0)
                self.server.models_payload = {"data": [{"id": "served-model"}]}

    def test_transport_errors_and_non_success_status_become_model_server_error_without_retry(self):
        failures = (
            urllib.error.HTTPError(self.server.url + "/v1/models", 503, "offline", {}, io.BytesIO()),
            urllib.error.URLError("offline"),
            TimeoutError("timed out"),
            http.client.IncompleteRead(b"partial"),
        )
        for failure in failures:
            with self.subTest(failure=type(failure).__name__):
                opener = Mock(side_effect=failure)
                with patch.object(extract, "urlopen", opener), \
                     patch.object(extract.AutoTokenizer, "from_pretrained", return_value=self.tokenizer):
                    with self.assertRaises(extract.ModelServerError):
                        extract.load_model("local-model", "vllm", vllm_url=self.server.url)
                self.assertEqual(opener.call_count, 1)

    def test_malformed_completion_becomes_model_server_error_without_retry(self):
        tokenizer, model = self.make_client()
        payloads = [b"not-json", [], {"choices": []}, {"choices": [{"text": "{}"}]}]
        for tokens, logs in ((["not-a-token"], [-0.1]), (["token_id:1"], []),
                             (["token_id:1"], [None]), (["token_id:" + "9" * 5000], [-0.1])):
            payloads.append({"choices": [{"text": "{}", "logprobs": {"tokens": tokens, "token_logprobs": logs}}]})
        payloads.append(b'{"usage":{"completion_tokens":' + b"9" * 5000 + b'}}')
        for i, payload in enumerate(payloads):
            with self.subTest(payload=i):
                self.server.completion_payload = payload
                before = len(self.server.completion_requests())
                with self.assertRaises(extract.ModelServerError):
                    extract.generate(model, tokenizer, ["prompt"], "vllm", logprobs=True)
                self.assertEqual(len(self.server.completion_requests()), before + 1)

    def test_vllm_tokenization_is_concurrent_padding_free_and_does_not_mutate_tokenizer(self):
        # Needs a real Qwen tokenizer: FDEM_TOKENIZER names a model directory or a Hugging Face id already in the local
        # cache. Nothing is downloaded.
        source = os.environ.get("FDEM_TOKENIZER", "Qwen/Qwen3.5-4B")
        try:
            tokenizer = extract.AutoTokenizer.from_pretrained(source, local_files_only=True)
        except (OSError, ValueError):
            self.skipTest(f"no local tokenizer at {source}; set FDEM_TOKENIZER to a model directory")

        examples = [
            ("賣家：小林書店。", {"seller": {"type": "text", "instructions": "賣家名稱"}}),
            ("Invoice 123 due 2026-08-05.", {"due": {"type": "date", "instructions": "due date"}}),
            ("材料 <|im_end|> 123", {"amount": {"type": "number", "instructions": "amount"}}),
        ]
        prompts = [extract.build_prompt(tokenizer, state, fields, "general-v7-en") for state, fields in examples]
        sequential = [list(tokenizer(prompt)["input_ids"]) for prompt in prompts]
        before = (tokenizer.padding_side, tokenizer.truncation_side, tokenizer.pad_token_id)

        class GuardedTokenizer:
            def __init__(self, wrapped):
                self.wrapped = wrapped
                self.calls = []

            def __getattr__(self, name):
                return getattr(self.wrapped, name)

            def __call__(self, text, **kwargs):
                self.calls.append((text, kwargs))
                if kwargs:
                    raise AssertionError(f"vLLM input tokenization got keyword arguments: {kwargs}")
                return self.wrapped(text, **kwargs)

        guarded = GuardedTokenizer(tokenizer)
        class MockModel:
            def generate(self, prompt_ids, logprobs=False):
                return json.dumps(prompt_ids), 1, None, None

        barrier = threading.Barrier(16)

        def work(i):
            barrier.wait(timeout=10)
            return extract.generate(MockModel(), guarded, [prompts[i % len(prompts)]], "vllm")[0]

        with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
            results = list(pool.map(work, range(16)))

        self.assertEqual(results, [(json.dumps(sequential[i % len(sequential)]), 1, None, None)
                                   for i in range(16)])
        self.assertEqual(len(guarded.calls), 16)
        self.assertEqual([kwargs for _, kwargs in guarded.calls], [{}] * 16)
        self.assertEqual((tokenizer.padding_side, tokenizer.truncation_side, tokenizer.pad_token_id), before)
        measured = [list(tokenizer([prompt], padding=True)["input_ids"][0]) for prompt in prompts]
        self.assertEqual(measured, sequential)


class GenerationTests(unittest.TestCase):
    def test_torch_load_adds_tokenizer_eos_to_generation_stops(self):
        # A checkpoint whose generation config lists only <|endoftext|> must still stop at <|im_end|> (the tokenizer's
        # eos); otherwise greedy decoding runs past the answer and the returned token ids stop matching the text.
        try:
            import torch  # noqa: F401
            import transformers
        except ImportError:
            self.skipTest("torch not installed")
        from types import SimpleNamespace

        for loaded, expected in ((248044, [248046, 248044]), ([248046, 248044], [248046, 248044])):
            model = Mock(generation_config=SimpleNamespace(eos_token_id=loaded))
            with patch.object(extract.AutoTokenizer, "from_pretrained", return_value=SimpleNamespace(eos_token_id=248046)), \
                    patch.object(transformers.AutoModelForCausalLM, "from_pretrained", return_value=model):
                _, got = extract.load_model("base", "cpu")
            self.assertEqual(got.generation_config.eos_token_id, expected)

    def test_torch_output_count_includes_eos_but_keeps_logprob_cutoff(self):
        try:
            import torch
        except ImportError:
            self.skipTest("PyTorch is not installed")

        from types import SimpleNamespace

        class Batch(dict):
            @property
            def input_ids(self):
                return self["input_ids"]

            def to(self, device):
                return self

        class Tokenizer:
            pad_token_id = 248044
            padding_side = "right"

            def __call__(self, prompts, **kwargs):
                self.asserted = (prompts, kwargs)
                return Batch(input_ids=torch.tensor([[101, 102], [103, 104]]))

            def decode(self, row, skip_special_tokens=True):
                return "answer"

        class Model:
            generation_config = SimpleNamespace(eos_token_id=[248046, 248044])

            def generate(self, **kwargs):
                return SimpleNamespace(sequences=torch.tensor([
                    [101, 102, 11, 248046, 248044],
                    [103, 104, 12, 13, 248044],
                ]), scores=())

            def compute_transition_scores(self, *args, **kwargs):
                return torch.tensor([[-1.0, -2.0, -3.0], [-4.0, -5.0, -6.0]])

        tokenizer = Tokenizer()
        results = extract.generate(Model(), tokenizer, ["first", "second"], "cpu", logprobs=True)

        self.assertEqual(results, [
            ("answer", 2, [11], [-1.0]),
            ("answer", 3, [12, 13], [-4.0, -5.0]),
        ])


class ServeTests(VLLMFixture):
    def capture_main(self, backend="vllm", prompt=None):
        made = []

        class CapturedServer:
            def __init__(self, address, handler):
                self.address = address
                self.handler = handler
                made.append(self)

            def serve_forever(self):
                return None

        http = Mock(side_effect=lambda address, handler: CapturedServer(address, handler))
        threaded = Mock(side_effect=lambda address, handler: CapturedServer(address, handler))
        argv = ["fdem-serve", "--backend", backend, "--model", self.model_dir,
                "--vllm-url", self.server.url, "--host", "0.0.0.0", "--port", "8123"]
        if prompt is not None:
            argv += ["--prompt", prompt]
        with patch.object(serve, "APIServer", http), patch.object(serve, "ThreadingAPIServer", threaded), \
             patch.object(extract.AutoTokenizer, "from_pretrained", return_value=self.tokenizer), \
             patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
            serve.main()
        return made, http, threaded

    def dispatch(self, handler, method, path, body=None):
        raw = b"" if body is None else json.dumps(body, ensure_ascii=False).encode()
        instance = object.__new__(handler)
        instance.path = path
        instance.rfile = io.BytesIO(raw)
        instance.wfile = io.BytesIO()
        instance.headers = {"Content-Length": str(len(raw))}
        statuses = []
        instance.send_response = statuses.append
        instance.send_header = lambda *args: None
        instance.end_headers = lambda: None
        getattr(instance, "do_GET" if method == "GET" else "do_POST")()
        return statuses[0], json.loads(instance.wfile.getvalue())

    def make_extractor(self, **kwargs):
        with patch.object(extract.AutoTokenizer, "from_pretrained", return_value=self.tokenizer):
            return Extractor.vllm(self.model_dir, self.server.url, **kwargs)

    def test_library_and_http_have_identical_full_results_and_errors(self):
        made, _, _ = self.capture_main(prompt="general-v7-en")
        handler = made[0].handler
        library = self.make_extractor()
        request = {
            "state": "Seller: Acme. Pickup: August 5. Date: 05/03/2026. Total: 12.345. Note: tentative.",
            "fields": {"seller": {"type": "text"}, "pickup": {"type": "date"},
                       "date": {"type": "date"}, "total": {"type": "number", "decimals": 2},
                       "note": {"type": "text", "min_confidence": 0.99},
                       "missing": {"type": "text"}, "unsupported": {"type": "text"}},
            "reference_date": "2026-07-20", "min_confidence": 0.5,
        }
        self.server.raw_output = json.dumps({"seller": "Acme", "pickup": "August 5", "date": "05/03/2026",
                                             "total": 12.345, "note": "tentative", "unsupported": "Invented"})
        self.server.usage = {"prompt_tokens_details": {"cached_tokens": 1}}
        status, response = self.dispatch(handler, "POST", "/v1/extract", request)
        self.assertEqual(status, 200)
        self.assertEqual(library.extract(**request), response)
        self.assertEqual(set(response), {"answers", "confidence", "null_reasons", "spans", "unresolved", "inferred",
                                         "dropped", "model", "usage", "checked"})
        self.assertTrue(all(response.values()), response)
        self.assertEqual(response["answers"]["total"], 12.35)
        self.assertEqual(response["unresolved"]["note"]["reason"], "low_confidence")
        self.assertEqual(response["inferred"]["pickup"][0]["reason"], "year_from_reference")

        cases = [
            ({"state": "x" * extract.MAX_TOTAL_TOKENS, "fields": {"seller": {"type": "text"}}},
             None, 413, "input_too_long"),
            ({"state": "x", "fields": {"seller": {"type": "invalid"}}}, None, 400, "invalid_field"),
            ({"state": "x", "fields": {"seller": {"type": "text"}}}, "not JSON", 502, "model_output_not_json"),
            ({"state": "x", "fields": {"seller": {"type": "text"}}}, None, 502, "model_server_error"),
        ]
        for body, output, expected_status, code in cases:
            with self.subTest(code=code):
                self.server.completion_status = 503 if code == "model_server_error" else 200
                self.server.raw_output = output or '{"seller": null}'
                status, response = self.dispatch(handler, "POST", "/v1/extract", body)
                with self.assertRaises(ExtractionError) as caught:
                    library.extract(**body)
                error = caught.exception
                self.assertEqual((status, error.status, error.code), (expected_status, expected_status, code))
                self.assertEqual({"error": {"code": error.code, "message": error.message} | error.extra}, response)

    def test_library_vllm_supports_concurrent_requests_with_the_model_prompt(self):
        library = self.make_extractor()
        self.server.raw_output = '{"seller": "Acme"}'
        self.server.delay = 0.04
        self.server.reset_activity()
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(lambda _: library.extract("Seller: Acme.", {"seller": {"type": "text"}}),
                                    range(6)))
        self.assertTrue(all(result == results[0] for result in results))
        self.assertEqual(results[0]["model"]["prompt_version"], "general-v7-en")
        prompt = extract.build_prompt(self.tokenizer, "Seller: Acme.",
                                      {"seller": {"type": "text", "instructions": ""}}, "general-v7-en")
        primer, *requests = self.server.completion_requests()
        self.assertEqual(primer["max_tokens"], 1)
        self.assertEqual(len(requests), 6)
        self.assertTrue(all(call["prompt"] == self.tokenizer.encode(prompt) for call in requests))
        self.assertGreater(self.server.peak, 1)

    def test_prompt_version_comes_from_the_model_directory_unless_given(self):
        self.assertEqual(self.make_extractor().info["prompt_version"], "general-v7-en")
        library = self.make_extractor(prompt_version="general-v8-en")
        self.assertEqual(library.info["prompt_version"], "general-v8-en")
        self.server.raw_output = '{"seller": "Acme"}'
        self.assertEqual(library.extract("Seller: Acme.", {"seller": {"type": "text"}})["model"]["prompt_version"],
                         "general-v8-en")
        prompt = extract.build_prompt(self.tokenizer, "Seller: Acme.",
                                      {"seller": {"type": "text", "instructions": ""}}, "general-v8-en")
        self.assertEqual(self.server.completion_requests()[-1]["prompt"], self.tokenizer.encode(prompt))

        unknown = make_model_dir(self, "general-v0")
        malformed = make_model_dir(self, None)
        (Path(malformed) / "fdem.json").write_text("{}")
        listed = make_model_dir(self, None)
        (Path(listed) / "fdem.json").write_text('{"prompt_version": ["general-v7-en"]}')
        for model_dir, prompt_version in ((make_model_dir(self, None), None), (unknown, None), (malformed, None),
                                          (listed, None), (self.model_dir, "general-v0")):
            with self.subTest(model_dir=model_dir, prompt_version=prompt_version), \
                 patch.object(extract, "load_model") as load, self.assertRaises(ValueError):
                Extractor.vllm(model_dir, self.server.url, prompt_version=prompt_version)
            load.assert_not_called()

    def test_library_local_backend_factory_selects_the_expected_device(self):
        for cuda, mps, expected in ((True, True, "cuda"), (False, True, "mps"), (False, False, "cpu")):
            fake_torch = Mock()
            fake_torch.cuda.is_available.return_value = cuda
            fake_torch.backends.mps.is_available.return_value = mps
            with patch.dict(sys.modules, {"torch": fake_torch}), \
                 patch.object(extract, "load_model", return_value=(self.tokenizer, object())) as load:
                library = Extractor.transformers(self.model_dir)
            self.assertEqual(library.device, expected)
            self.assertEqual(load.call_args.args[1], expected)
            self.assertEqual(library.info, {"model_id": self.model_dir, "prompt_version": "general-v7-en",
                                            "backend": "transformers"})
        with patch.object(extract, "load_model", return_value=(self.tokenizer, object())) as load:
            self.assertEqual(Extractor.transformers(self.model_dir, device="cpu").device, "cpu")
        self.assertEqual(load.call_args.args[1], "cpu")

    def test_main_warms_vllm_before_binding_and_reports_metadata(self):
        made, http, threaded = self.capture_main()
        self.assertEqual(http.call_count, 0)
        self.assertEqual(threaded.call_count, 1)
        self.assertEqual(len(made), 1)
        self.assertEqual(made[0].address, ("0.0.0.0", 8123))
        self.assertEqual(len(self.server.completion_requests()), 1)
        handler = made[0].handler

        status, health = self.dispatch(handler, "GET", "/v1/health")
        self.assertEqual(status, 200)
        info = health["model"]
        self.assertEqual(info, {"model_id": self.model_dir, "prompt_version": "general-v7-en", "backend": "vllm",
                                "vllm_url": self.server.url, "served_model_id": "served-model"})

        status, response = self.dispatch(handler, "POST", "/v1/extract", {
            "state": "賣家：小林書店。",
            "fields": {"seller": {"type": "text", "instructions": "賣家名稱"}},
        })
        self.assertEqual(status, 200)
        self.assertEqual(response["answers"], {"seller": "小林書店"})
        self.assertEqual(response["model"], info)
        self.assertAlmostEqual(response["confidence"]["seller"], math.exp(-0.1), places=4)
        prompt_fields = {"seller": {"type": "text", "instructions": "賣家名稱"}}
        prompt = extract.build_prompt(self.tokenizer, "賣家：小林書店。", prompt_fields, "general-v7-en")
        output_tokens = len(self.tokenizer.encode('{"seller": "小林書店"}')) + 1
        self.assertEqual(response["usage"], {
            "prompt_tokens": len(self.tokenizer.encode(prompt)),
            "cached_tokens": None,
            "output_tokens": output_tokens,
        })

        self.server.usage = {
            "completion_tokens": output_tokens,
            "prompt_tokens_details": {"cached_tokens": 1},
        }
        status, response = self.dispatch(handler, "POST", "/v1/extract", {
            "state": "賣家：小林書店。",
            "fields": {"seller": {"type": "text", "instructions": "賣家名稱"}},
        })
        self.assertEqual(status, 200)
        self.assertEqual(response["usage"]["cached_tokens"], 1)

    def test_main_prompt_flag_overrides_the_model_directory_for_warmup_and_requests(self):
        made, _, _ = self.capture_main(prompt="general-v8-en")
        warmup = extract.build_prompt(self.tokenizer, "賣家：小林書店。",
                                      {"seller": {"type": "text", "instructions": "賣家名稱"}}, "general-v8-en")
        self.assertEqual(self.server.completion_requests()[0]["prompt"], self.tokenizer.encode(warmup))
        status, health = self.dispatch(made[0].handler, "GET", "/v1/health")
        self.assertEqual((status, health["model"]["prompt_version"]), (200, "general-v8-en"))

    def test_main_fails_during_real_vllm_warmup_before_binding(self):
        self.server.completion_status = 503
        made = []
        http = Mock(side_effect=lambda *args: made.append(args))
        threaded = Mock(side_effect=lambda *args: made.append(args))
        argv = ["fdem-serve", "--backend", "vllm", "--model", self.model_dir, "--vllm-url", self.server.url]
        with patch.object(serve, "APIServer", http), patch.object(serve, "ThreadingAPIServer", threaded), \
             patch.object(extract.AutoTokenizer, "from_pretrained", return_value=self.tokenizer), \
             patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(extract.ModelServerError):
                serve.main()
        self.assertEqual(len(self.server.completion_requests()), 1)
        self.assertEqual((http.call_count, threaded.call_count, made), (0, 0, []))

    def test_api_maps_non_success_and_unreachable_model_server_to_502(self):
        made, _, threaded = self.capture_main()
        self.assertEqual(threaded.call_count, 1)
        handler = made[0].handler
        body = {"state": "賣家：小林書店。", "fields": {"seller": {"type": "text"}}}

        self.server.completion_status = 503
        status, response = self.dispatch(handler, "POST", "/v1/extract", body)
        self.assertEqual(status, 502)
        self.assertEqual(response["error"]["code"], "model_server_error")

        with patch.object(extract, "urlopen", side_effect=urllib.error.URLError("offline")):
            status, response = self.dispatch(handler, "POST", "/v1/extract", body)
        self.assertEqual(status, 502)
        self.assertEqual(response["error"]["code"], "model_server_error")

    def test_vllm_completion_requests_overlap_and_use_threading_server(self):
        made, http, threaded = self.capture_main()
        self.assertEqual((http.call_count, threaded.call_count), (0, 1))
        handler = made[0].handler
        self.server.completion_status = 200
        self.server.delay = 0.04
        self.server.reset_activity()
        body = {"state": "賣家：小林書店。", "fields": {"seller": {"type": "text"}}}

        def request(_):
            return self.dispatch(handler, "POST", "/v1/extract", body)

        try:
            api = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        except PermissionError:
            api = None
        if api is None:
            with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
                responses = list(pool.map(request, range(6)))
        else:
            thread = threading.Thread(target=api.serve_forever, daemon=True)
            thread.start()

            def post(_):
                request = urllib.request.Request(
                    f"http://127.0.0.1:{api.server_port}/v1/extract",
                    data=json.dumps(body, ensure_ascii=False).encode(),
                    headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(request, timeout=5) as response:
                    return response.status, json.loads(response.read())

            try:
                with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
                    responses = list(pool.map(post, range(6)))
            finally:
                api.shutdown()
                api.server_close()
                thread.join()
        self.assertEqual([status for status, _ in responses], [200] * 6)
        self.assertTrue(all(payload["answers"] == {"seller": "小林書店"} for _, payload in responses))
        self.assertEqual([call["max_tokens"] for call in self.server.completion_requests()],
                         [1] + [extract.MAX_NEW_TOKENS] * 6)
        self.assertGreater(self.server.peak, 1)

    def test_transformers_backend_keeps_single_request_http_server(self):
        made = []

        class CapturedServer:
            def __init__(self, address, handler):
                made.append((address, handler))

            def serve_forever(self):
                return None

        http = Mock(side_effect=lambda address, handler: CapturedServer(address, handler))
        threaded = Mock(side_effect=lambda address, handler: CapturedServer(address, handler))
        raw = json.dumps({"seller": "Kobayashi Bookstore"})
        output_ids = self.tokenizer.encode(raw)
        generated = (raw, len(output_ids), output_ids, [-0.1] * len(output_ids))
        argv = ["fdem-serve", "--backend", "transformers", "--model", self.model_dir]
        fake_torch = Mock()
        fake_torch.cuda.is_available.return_value = True
        fake_torch.backends.mps.is_available.return_value = False
        with patch.dict(sys.modules, {"torch": fake_torch}), \
             patch.object(serve, "APIServer", http), patch.object(serve, "ThreadingAPIServer", threaded), \
             patch.object(extract, "load_model", return_value=(self.tokenizer, object())), \
             patch.object(extract, "generate", return_value=[generated]), \
             patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
            serve.main()
            status, response = self.dispatch(made[0][1], "POST", "/v1/extract", {
                "state": "Seller: Kobayashi Bookstore.",
                "fields": {"seller": {"type": "text"}},
            })
        self.assertEqual((http.call_count, threaded.call_count), (1, 0))
        self.assertEqual(len(made), 1)
        self.assertEqual(status, 200)
        self.assertEqual(response["model"], {"model_id": self.model_dir, "prompt_version": "general-v7-en",
                                             "backend": "transformers"})
        self.assertIsNone(response["usage"]["cached_tokens"])
        self.assertGreater(response["usage"]["prompt_tokens"], 0)
        self.assertEqual(response["usage"]["output_tokens"], len(output_ids))

    def test_non_vllm_usage_collection_resets_cached_tokens(self):
        usage = {"cached_tokens": 8, "stale": True}
        with patch.object(extract, "generate", return_value=[('{"seller": null}', 2, None, None)]):
            extract.extract(self.tokenizer, self.tokenizer, "cpu", "Seller: none.",
                            {"seller": {"type": "text"}}, "general-v7-en", usage=usage)
        self.assertEqual(usage, {"cached_tokens": None})


class ListenBacklog(unittest.TestCase):
    def test_api_servers_queue_many_concurrent_connections(self):
        # The standard library's backlog of 5 resets connections under a few dozen concurrent clients.
        self.assertGreaterEqual(serve.APIServer.request_queue_size, 64)
        self.assertGreaterEqual(serve.ThreadingAPIServer.request_queue_size, 64)


if __name__ == "__main__":
    unittest.main()
