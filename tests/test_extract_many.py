"""Focused tests for Extractor batching and vLLM prompt cache priming."""

import json
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from urllib.error import URLError
from unittest.mock import Mock, patch

from fdem import extract
from fdem.serve import Extractor


class _PrimerTokenizer:
    all_special_ids = [1]

    def get_added_vocab(self):
        return {}

    def apply_chat_template(self, messages, **kwargs):
        return messages[1]["content"] + "\nassistant:"

    def encode(self, text):
        # Simulate a token that crosses the boundary between the prompt and the document.
        return list(text.encode().replace(b"\n~", b"\xff"))

    def __call__(self, text):
        return {"input_ids": [1, *self.encode(text)]}


class _VLLMTransport:
    def __init__(self, *, document_barrier=None, fail_primer=False):
        self.requests = []
        self.lock = threading.Lock()
        self.document_barrier = document_barrier
        self.fail_primer = fail_primer

    @property
    def token_limits(self):
        return [body["max_tokens"] for _, _, body in self.requests]

    def urlopen(self, request, timeout=300):
        body = json.loads(request.data)
        with self.lock:
            self.requests.append((request.get_method(), request.full_url, body))
        if body["max_tokens"] == 1:
            if self.fail_primer:
                raise URLError("primer unavailable")
            choice = {"text": ""}
        elif "messages" in body:
            choice = {"message": {"content": '{"seller": "Acme"}'}}
        else:
            if self.document_barrier is not None:
                self.document_barrier.wait(timeout=5)
            choice = {"text": '{"seller": "Acme"}', "logprobs": {"tokens": [], "token_logprobs": []}}
        response = Mock(status=200)
        response.read.return_value = json.dumps({"choices": [choice]}).encode()
        return nullcontext(response)


def _vllm_extractor(prompt_version="general-v8-en"):
    model = object.__new__(extract.VLLMClient)
    model.base_url = "http://fake-vllm"
    model.model_id = "backend-model-id"
    return Extractor(_PrimerTokenizer(), model, "vllm", {"model_id": "local-model", "prompt_version": prompt_version,
                                                         "backend": "vllm"})


class VLLMPrimerTests(unittest.TestCase):
    def setUp(self):
        self.extractor = _vllm_extractor()
        self.fields = {"seller": {"type": "text"}}
        self.transport = _VLLMTransport()
        self.enterContext(patch.object(extract, "urlopen", side_effect=self.transport.urlopen))

    def test_single_requests_prime_each_new_field_list_once(self):
        states = ("Acme invoice 1", "Acme invoice 2", "Acme invoice 3")
        other_fields = self.fields | {"buyer": {"type": "text"}}
        with patch.object(extract, "build_prompt", wraps=extract.build_prompt) as build_prompt:
            self.extractor.extract(states[0], self.fields)
            self.extractor.extract(states[1], self.fields)
            self.extractor.extract(states[2], other_fields)

        request_limit = extract.MAX_NEW_TOKENS
        self.assertEqual(self.transport.token_limits, [1, request_limit, request_limit, 1, request_limit])
        requests = self.transport.requests
        first_opening = requests[0][2]["prompt"]
        second_opening = requests[3][2]["prompt"]
        self.assertEqual(requests[0], ("POST", "http://fake-vllm/v1/completions", {
            "model": "backend-model-id", "prompt": first_opening, "max_tokens": 1, "temperature": 0,
        }))
        self.assertNotEqual(first_opening, second_opening)
        for opening, (_, _, body) in zip((first_opening, first_opening, second_opening),
                                         (requests[1], requests[2], requests[4])):
            self.assertGreaterEqual(len(opening), 64)
            self.assertEqual(opening, body["prompt"][:len(opening)])
            self.assertEqual(body["prompt"][len(opening)], ord("A"))
        sentinel_states = [call.args[1] for call in build_prompt.call_args_list if call.args[1] not in states]
        self.assertEqual(len(sentinel_states), 4)

    def test_request_token_boundary_can_shorten_the_opening(self):
        for state in ("Acme invoice 1", "~Acme invoice 2", "~Acme invoice 3"):
            self.extractor.extract(state, self.fields)

        request_limit = extract.MAX_NEW_TOKENS
        self.assertEqual(self.transport.token_limits, [1, request_limit, 1, request_limit, request_limit])
        normal_primer, _, merged_primer, merged_request, _ = (body for _, _, body in self.transport.requests)
        opening = merged_primer["prompt"]
        self.assertEqual(opening, normal_primer["prompt"][:-1])
        self.assertEqual(opening, merged_request["prompt"][:len(opening)])
        self.assertEqual(merged_request["prompt"][len(opening)], 255)

    def test_concurrent_single_requests_share_one_primer(self):
        workers = 8
        start = threading.Barrier(workers)
        self.transport.document_barrier = threading.Barrier(workers)
        primer_finished = threading.Event()
        early_request = threading.Event()

        def urlopen(request, timeout):
            if json.loads(request.data)["max_tokens"] == 1:
                # Keep the primer in flight while the other threads reach the same opening.
                early_request.wait(timeout=0.05)
                primer_finished.set()
            elif not primer_finished.is_set():
                early_request.set()
            return self.transport.urlopen(request, timeout)

        def run(number):
            start.wait(timeout=5)
            return self.extractor.extract(f"Acme invoice {number}", self.fields)

        with patch.object(extract, "urlopen", side_effect=urlopen), ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(run, range(workers)))

        self.assertFalse(early_request.is_set())
        self.assertEqual(self.transport.token_limits, [1] + [extract.MAX_NEW_TOKENS] * workers)
        self.assertEqual([result["answers"] for result in results], [{"seller": "Acme"}] * workers)

    def test_failed_primer_is_retried_by_the_next_request(self):
        self.transport.fail_primer = True
        with self.assertLogs("fdem.serve", "DEBUG") as logs:
            first = self.extractor.extract("Acme invoice 1", self.fields)
        self.transport.fail_primer = False
        second = self.extractor.extract("Acme invoice 2", self.fields)
        self.extractor.extract("Acme invoice 3", self.fields)

        self.assertIn("primer failed", logs.output[0])
        request_limit = extract.MAX_NEW_TOKENS
        self.assertEqual(self.transport.token_limits, [1, request_limit, 1, request_limit, request_limit])
        self.assertEqual(first["answers"], second["answers"])

    def test_primed_openings_drop_the_oldest_when_full(self):
        with patch.object(self.extractor, "_VLLM_PRIMER_CACHE_LIMIT", 2):
            for instructions in ("one", "two", "one", "three", "two", "one"):
                self.extractor.extract("Acme invoice", {"seller": {"type": "text", "instructions": instructions}})

        request_limit = extract.MAX_NEW_TOKENS
        self.assertEqual(self.transport.token_limits,
                         [1, request_limit, 1, request_limit, request_limit, 1, request_limit,
                          request_limit, 1, request_limit])

    def test_opening_under_64_tokens_does_not_prime(self):
        extractor = _vllm_extractor("general-v7-en")
        result = extractor.extract("Acme " + "x" * 100, self.fields)

        self.assertEqual(self.transport.token_limits, [extract.MAX_NEW_TOKENS])
        self.assertEqual(result["answers"], {"seller": "Acme"})

    def test_image_and_text_mode_pdf_do_not_prime(self):
        with patch("fdem.serve._decode_media", return_value=(b"media", "image/png")), \
                patch("fdem.serve._extract_pdf", return_value=("Acme invoice", None, None)):
            image = self.extractor.extract("Acme invoice", self.fields, image=b"image")
            pdf = self.extractor.extract(fields=self.fields, pdf=b"pdf", mode="text")

        self.assertEqual(self.transport.token_limits, [extract.MAX_NEW_TOKENS] * 2)
        self.assertEqual([url for _, url, _ in self.transport.requests],
                         ["http://fake-vllm/v1/chat/completions", "http://fake-vllm/v1/completions"])
        self.assertEqual(image["answers"], {"seller": "Acme"})
        self.assertEqual(pdf["answers"], {"seller": "Acme"})

    def test_vllm_batch_primes_once_and_dispatches_all_documents_together(self):
        documents = [f"Acme invoice {number}" for number in range(8)]
        self.transport.document_barrier = threading.Barrier(len(documents))
        results = self.extractor.extract_many(self.fields, documents)

        self.assertEqual(self.transport.token_limits, [1] + [extract.MAX_NEW_TOKENS] * len(documents))
        self.assertEqual([result["answers"] for result in results], [{"seller": "Acme"}] * len(documents))


class ExtractManyTests(unittest.TestCase):
    def test_chat_runs_first_alone_then_bounded_workers_in_input_order(self):
        extractor = object.__new__(Extractor)
        extractor.device = "chat"
        fields = {"seller": {"type": "text"}}
        events, calls = [], []
        lock = threading.Lock()
        barrier = threading.Barrier(2)
        second_finished = threading.Event()
        active = peak = 0

        def extract(*, state=None, fields=None, **request):
            nonlocal active, peak
            with lock:
                events.append(("start", state))
                calls.append(fields)
                active += 1
                peak = max(peak, active)
            if state in ("bad", "second"):
                barrier.wait(timeout=5)
            if state == "bad":
                second_finished.wait(timeout=5)
            with lock:
                active -= 1
                events.append(("end", state))
            if state == "second":
                second_finished.set()
            if state == "bad":
                raise ValueError("bad document")
            return {"state": state, "request": request}

        extractor.extract = extract
        documents = ["first", "bad", "second", "third"]
        results = extractor.extract_many(fields, documents, max_workers=2)

        first_end = events.index(("end", "first"))
        other_starts = [i for i, event in enumerate(events) if event[0] == "start" and event[1] != "first"]
        self.assertLess(first_end, min(other_starts))
        self.assertEqual(peak, 2)
        self.assertLess(events.index(("end", "second")), events.index(("end", "bad")))
        self.assertEqual([result["state"] if isinstance(result, dict) else type(result) for result in results],
                         ["first", ValueError, "second", "third"])
        self.assertIsInstance(results[1], ValueError)
        self.assertTrue(all(seen is fields for seen in calls))

    def test_default_worker_limits_are_32_for_vllm_and_8_for_chat(self):
        for device, expected in (("vllm", 32), ("chat", 8)):
            for options in ({}, {"max_workers": None}):
                with self.subTest(device=device, options=options):
                    extractor = object.__new__(Extractor)
                    extractor.device = device
                    extractor.extract = Mock(return_value={})
                    with patch("fdem.serve.ThreadPoolExecutor", side_effect=ThreadPoolExecutor) as pool:
                        extractor.extract_many({}, [{"image": b"image"}] * 40, **options)
                    pool.assert_called_once_with(max_workers=expected)

    def test_transformers_stays_sequential_and_document_mappings_use_single_path(self):
        extractor = object.__new__(Extractor)
        extractor.device = "cpu"
        fields = {"seller": {"type": "text"}}
        calls, active = [], 0

        def extract(*, state=None, fields=None, **request):
            nonlocal active
            self.assertEqual(fields, {"seller": {"type": "text"}})
            self.assertEqual(active, 0)
            active += 1
            calls.append((state, request))
            active -= 1
            return state

        extractor.extract = extract
        documents = [{"state": "one", "reference_date": "2026-01-01"}, "two"]
        self.assertEqual(extractor.extract_many(fields, documents, max_workers=4), ["one", "two"])
        self.assertEqual(calls, [("one", {"reference_date": "2026-01-01"}), ("two", {})])

    def test_invalid_worker_limit_is_rejected(self):
        extractor = object.__new__(Extractor)
        extractor.device = "vllm"
        with self.assertRaises(ValueError):
            extractor.extract_many({}, [], max_workers=0)

    def test_single_document_values_are_rejected_before_extraction(self):
        extractor = object.__new__(Extractor)
        extractor.device = "vllm"
        extractor.extract = Mock()
        message = "documents must be an iterable of documents (strings or mappings); use extract() for one document"
        for documents in ("one", b"one", {"state": "one"}):
            with self.subTest(documents=documents), self.assertRaises(TypeError) as raised:
                extractor.extract_many({}, documents)
            self.assertEqual(str(raised.exception), message)
        extractor.extract.assert_not_called()

    def test_batch_matches_the_single_document_public_result(self):
        extractor = Extractor(object(), object(), "cpu", {"model_id": "fake", "prompt_version": "general-v7-en",
                                                           "backend": "transformers"})
        fields = {"seller": {"type": "text"}}

        def model_extract(_model, _tokenizer, _device, state, model_fields, _prompt_version, logprobs=False, usage=None):
            self.assertTrue(logprobs)
            self.assertEqual(model_fields, {"seller": {"type": "text", "instructions": ""}})
            return {"answers": {"seller": state}, "dropped": {}, "errors": [], "lp_min": {},
                    "prompt_tokens": 1, "output_tokens": 1}

        with patch("fdem.serve.extract.extract", side_effect=model_extract):
            singles = [extractor.extract(state, fields) for state in ("one", "two")]
            batched = extractor.extract_many(fields, ["one", "two"])
        self.assertEqual(batched, singles)


if __name__ == "__main__":
    unittest.main()
