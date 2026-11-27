"""Focused tests for the public Extractor batch helper."""

import threading
import unittest
from unittest.mock import patch

from fdem.serve import Extractor


class ExtractManyTests(unittest.TestCase):
    def test_vllm_runs_first_alone_then_bounded_workers_in_input_order(self):
        extractor = object.__new__(Extractor)
        extractor.device = "vllm"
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
