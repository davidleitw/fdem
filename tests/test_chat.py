"""Offline checks for the generic OpenAI-compatible chat backend."""

import json
from unittest.mock import patch

from fdem import extract
from fdem.serve import Extractor
from tests.test_serve_vllm import VLLMFixture


class ChatTests(VLLMFixture):
    def make_chat_client(self, **kwargs):
        return extract.ChatClient(self.server.url, **kwargs)

    def configure_answer(self, answer):
        self.server.raw_output = answer
        self.server.token_ids = self.tokenizer.encode(answer)
        self.server.token_logprobs = [-0.1] * len(self.server.token_ids)
        self.server.usage = {"prompt_tokens": 7, "completion_tokens": len(self.server.token_ids)}

    def test_text_uses_fdem_messages_and_mlx_controls_and_reads_logprobs(self):
        raw = json.dumps({"seller": "Acme"})
        self.configure_answer(raw)
        self.server.completion_payload = {"choices": [{
            "message": {"role": "assistant", "content": raw},
            "finish_reason": "stop",
            "logprobs": {"content": [{"token": char, "logprob": -0.1} for char in raw]},
        }], "usage": {"prompt_tokens": 7, "completion_tokens": len(raw)}}
        tokenizer, model = self.tokenizer, self.make_chat_client(server_kind="mlx_vlm")

        result = extract.extract(model, tokenizer, "chat", "Seller: Acme.",
                                 {"seller": {"type": "text", "instructions": "seller name"}},
                                 "general-v7-en", logprobs=True)

        self.assertEqual(result["answers"], {"seller": "Acme"})
        self.assertEqual(result["lp_min"], {"seller": -0.1})
        body = self.server.completion_requests()[0]
        expected = extract.build_messages(tokenizer, "Seller: Acme.",
                                          {"seller": {"type": "text", "instructions": "seller name"}},
                                          "general-v7-en")
        self.assertEqual(body["messages"], expected)
        self.assertEqual(body["temperature"], 0)
        self.assertFalse(body["stream"])
        self.assertFalse(body["enable_thinking"])
        self.assertTrue(body["logprobs"])
        self.assertEqual(body["top_logprobs"], 0)

    def test_image_uses_the_same_fdem_image_message_shape(self):
        raw = json.dumps({"seller": "Acme"})
        self.configure_answer(raw)
        tokenizer, model = self.tokenizer, self.make_chat_client(model_id="served-model", server_kind="mlx_vlm")

        result = extract.extract_image(model, tokenizer, "", {"seller": {"type": "text"}},
                                      b"PNG", "image/png", "general-v7-en", logprobs=True)

        self.assertEqual(result["answers"], {"seller": "Acme"})
        body = self.server.completion_requests()[0]
        content = body["messages"][1]["content"]
        self.assertEqual(content[0]["type"], "text")
        self.assertEqual(content[1], {"type": "image_url", "image_url": {
            "url": "data:image/png;base64,UE5H"}})
        self.assertFalse(body["enable_thinking"])

    def test_ollama_requests_logprobs_but_keeps_confidence_unknown_when_absent(self):
        raw = json.dumps({"seller": "Acme"})
        self.configure_answer(raw)
        self.server.completion_payload = {"choices": [{
            "message": {"role": "assistant", "content": raw}, "finish_reason": "stop",
        }]}
        tokenizer, model = self.tokenizer, self.make_chat_client(model_id="served-model", server_kind="ollama")

        result = extract.extract(model, tokenizer, "chat", "Seller: Acme.",
                                 {"seller": {"type": "text"}}, "general-v7-en", logprobs=True)

        self.assertEqual(result["lp_min"], {"seller": None})
        body = self.server.completion_requests()[0]
        self.assertTrue(body["logprobs"])
        self.assertEqual(body["top_logprobs"], 0)
        self.assertEqual(body["reasoning_effort"], "none")

    def test_ollama_uses_logprobs_if_a_compatible_worker_returns_them(self):
        raw = json.dumps({"seller": "Acme"})
        self.server.completion_payload = {"choices": [{
            "message": {"role": "assistant", "content": raw},
            "finish_reason": "stop",
            "logprobs": {"content": [{"token": char, "logprob": -0.2} for char in raw]},
        }]}
        tokenizer, model = self.tokenizer, self.make_chat_client(model_id="served-model", server_kind="ollama")

        result = extract.extract(model, tokenizer, "chat", "Seller: Acme.",
                                 {"seller": {"type": "text"}}, "general-v7-en", logprobs=True)

        self.assertEqual(result["lp_min"], {"seller": -0.2})

    def test_same_length_but_different_logprob_tokens_do_not_create_confidence(self):
        raw = json.dumps({"seller": "Acme"})
        self.server.completion_payload = {"choices": [{
            "message": {"role": "assistant", "content": raw},
            "finish_reason": "stop",
            "logprobs": {"content": [{"token": "x", "logprob": -0.1} for _ in self.tokenizer.encode(raw)]},
        }]}
        tokenizer, model = self.tokenizer, self.make_chat_client(model_id="served-model")

        result = extract.extract(model, tokenizer, "chat", "Seller: Acme.",
                                 {"seller": {"type": "text"}}, "general-v7-en", logprobs=True)

        self.assertEqual(result["lp_min"], {"seller": None})

    def test_same_text_with_different_local_token_boundaries_does_not_align(self):
        class ChunkTokenizer:
            def encode(self, text):
                return [1, 2] if text == "abc" else []

            def decode(self, ids, **kwargs):
                return {(): "", (1,): "a", (1, 2): "abc"}[tuple(ids)]

        choice = {"logprobs": {"content": [
            {"token": "ab", "logprob": -0.1}, {"token": "c", "logprob": -0.2},
        ]}}
        self.assertEqual(extract.ChatClient._logprobs(ChunkTokenizer(), "abc", choice), (None, None))

    def test_missing_bytes_on_one_logprob_token_does_not_crash_or_discard_text_alignment(self):
        choice = {"logprobs": {"content": [
            {"token": "a", "logprob": -0.1}, {"token": "b", "logprob": -0.2, "bytes": [98]},
        ]}}
        token_ids, logs = extract.ChatClient._logprobs(self.tokenizer, "ab", choice)
        self.assertEqual(token_ids, self.tokenizer.encode("ab"))
        self.assertEqual(logs, [-0.1, -0.2])

    def test_chat_api_exposes_null_confidence_and_preserves_the_gate(self):
        raw = json.dumps({"seller": "Acme"})
        self.server.completion_payload = {"choices": [{
            "message": {"role": "assistant", "content": raw}, "finish_reason": "stop",
        }]}
        with patch.object(extract.AutoTokenizer, "from_pretrained", return_value=self.tokenizer):
            library = Extractor.chat(self.model_dir, self.server.url, model_id="served-model", server_kind="ollama")
        fields = {"seller": {"type": "text"}}
        result = library.extract("Seller: Acme.", fields)
        self.assertEqual(result["answers"], {"seller": "Acme"})
        self.assertEqual(result["confidence"], {"seller": None})

        gated = library.extract("Seller: Acme.", fields, min_confidence=0.5)
        self.assertEqual(gated["answers"], {"seller": None})
        self.assertEqual(gated["confidence"], {"seller": None})
        self.assertEqual(gated["unresolved"]["seller"]["reason"], "low_confidence")

    def test_chat_checks_local_prompt_length_before_http(self):
        self.configure_answer(json.dumps({"seller": "Acme"}))
        tokenizer, model = self.tokenizer, self.make_chat_client(model_id="served-model")
        self.server.reset_activity()
        with patch.object(extract, "MAX_TOTAL_TOKENS", 1):
            result = extract.extract(model, tokenizer, "chat", "Seller: Acme.",
                                     {"seller": {"type": "text"}}, "general-v7-en")
        self.assertEqual(result["errors"], ["input_too_long"])
        self.assertFalse(self.server.completion_requests())

    def test_explicit_model_id_allows_multiple_discovered_models(self):
        self.server.models_payload = {"data": [{"id": "one"}, {"id": "two"}]}
        model = self.make_chat_client(model_id="two")
        self.assertEqual(model.model_id, "two")
        self.assertFalse(self.server.completion_requests())


if __name__ == "__main__":
    import unittest

    unittest.main()
