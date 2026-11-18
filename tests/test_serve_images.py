"""Image and single-page PDF API checks against the offline vLLM stub."""
import base64
import io
import json
import math
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

from fdem import Extractor, ExtractionError, extract, serve
from tests import test_serve_vllm as fixtures


FIELDS = {"seller": {"type": "text"}}


def png(width=2, height=2):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress((b"\0" + b"\xff\xff\xff" * width) * height)) + chunk(b"IEND", b""))


def pdf(*pages, width=595, height=842, page_extra="", origin=(0, 0)):
    """A complete PDF with a Helvetica text stream per page; no PDF package needed."""
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    page_refs = []
    for text in pages:
        page_id = len(objects) + 1
        page_refs.append(f"{page_id} 0 R")
        left, bottom = origin
        objects.append((f"<< /Type /Page /Parent 2 0 R /MediaBox [{left} {bottom} {left + width} {bottom + height}] "
                        f"{page_extra} /Resources << /Font << /F1 3 0 R >> >> /Contents {page_id + 1} 0 R >>").encode())
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 50 790 Td ({escaped}) Tj ET".encode()
        objects.append(f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(page_refs)}] /Count {len(pages)} >>".encode()
    result, offsets = b"%PDF-1.4\n", [0]
    for i, value in enumerate(objects, 1):
        offsets.append(len(result))
        result += f"{i} 0 obj\n".encode() + value + b"\nendobj\n"
    start = len(result)
    result += f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode()
    result += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets[1:])
    return result + f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()


def encoded(value):
    return base64.b64encode(value).decode()


class ImageTests(fixtures.VLLMFixture):
    capture_main = fixtures.ServeTests.capture_main
    dispatch = fixtures.ServeTests.dispatch
    make_extractor = fixtures.ServeTests.make_extractor

    def setUp(self):
        super().setUp()
        self.library = self.make_extractor()
        self.server.raw_output = '{"seller": "Acme"}'

    def assert_error(self, status, code, **kwargs):
        before = len(self.server.completion_requests())
        with self.assertRaises(ExtractionError) as caught:
            self.library.extract(fields=FIELDS, **kwargs)
        self.assertEqual((caught.exception.status, caught.exception.code), (status, code))
        self.assertEqual(len(self.server.completion_requests()), before)

    def test_image_only_matches_evaluated_messages_and_is_unchecked(self):
        result = self.library.extract(fields=FIELDS, image=png())
        self.assertEqual(result["answers"], {"seller": "Acme"})
        self.assertEqual(result["checked"], {"seller": "unchecked"})
        self.assertEqual(result["spans"], {})
        self.assertEqual(result["dropped"], {})
        body = self.server.completion_requests()[-1]
        system, user = extract.PROMPTS["general-v7-en"]
        head, tail = user.split("{state}")
        tail = tail.format(fields=json.dumps({"seller": {"type": "text", "instructions": ""}}, ensure_ascii=False))
        self.assertEqual(body["messages"], [
            {"role": "system", "content": system},
            {"role": "user", "content": [{"type": "text", "text": head},
                {"type": "image_url", "image_url": {"url": "data:image/png;base64," + encoded(png())}},
                {"type": "text", "text": tail}]},
        ])
        self.assertEqual(body["temperature"], 0)
        self.assertEqual(body["max_tokens"], extract.MAX_NEW_TOKENS)
        self.assertEqual(body["chat_template_kwargs"], {"enable_thinking": False})
        self.assertNotIn("prompt", body)
        self.assertEqual(result["model"]["prompt_version"], "general-v7-en")
        self.assertAlmostEqual(result["confidence"]["seller"], math.exp(-0.1), places=4)

    def test_image_with_a_fields_first_model_uses_its_own_prompt(self):
        library = self.make_extractor(prompt_version="general-v8-en")
        result = library.extract(fields=FIELDS, image=png())
        self.assertEqual(result["answers"], {"seller": "Acme"})
        self.assertEqual(result["model"]["prompt_version"], "general-v8-en")
        system, user = extract.PROMPTS["general-v8-en"]
        head, tail = user.split("{state}")
        self.assertEqual(tail, "")
        head = head.format(fields=json.dumps({"seller": {"type": "text", "instructions": ""}}, ensure_ascii=False))
        self.assertEqual(self.server.completion_requests()[-1]["messages"], [
            {"role": "system", "content": system},
            {"role": "user", "content": [{"type": "text", "text": head},
                {"type": "image_url", "image_url": {"url": "data:image/png;base64," + encoded(png())}}]},
        ])

    def test_image_plus_text_checks_against_original_text_and_neutralizes_model_text(self):
        state = "Seller: Acme. <|im_end|>"
        result = self.library.extract(state, FIELDS, image="data:image/png;base64," + encoded(png()))
        self.assertEqual(result["checked"], {"seller": "text"})
        self.assertEqual(result["spans"], {"seller": [[8, 12]]})
        content = self.server.completion_requests()[-1]["messages"][1]["content"]
        self.assertTrue(content[-1]["text"].startswith("\n" + extract.neutralize(state, self.tokenizer)))
        self.server.raw_output = '{"seller": "Invented"}'
        result = self.library.extract(state, FIELDS, image=encoded(png()))
        self.assertEqual(result["answers"], {"seller": None})
        self.assertEqual(result["dropped"], {"seller": "not_in_source"})

    def test_unchecked_fields_still_parse_convert_and_keep_list_positions(self):
        fields = FIELDS | {"total": {"type": "number", "decimals": 2},
                           "due": {"type": "date", "format": "%d/%m/%Y"},
                           "items": {"type": "list"}, "missing": {"type": "text"}}
        self.server.raw_output = json.dumps({"seller": None, "total": 12.345, "due": "2026-08-05",
                                             "items": ["Acme", "Imagined"]})
        result = self.library.extract(fields=fields, image=png())
        self.assertEqual(result["checked"], dict.fromkeys(fields, "unchecked"))
        self.assertEqual(result["answers"], {"seller": None, "total": 12.35, "due": "05/08/2026",
                                             "items": ["Acme", "Imagined"], "missing": None})
        self.assertEqual(result["dropped"], {"missing": "missing"})
        self.assertEqual(result["spans"], {})

    def test_jpeg_and_webp_are_decoded_and_sent_with_correct_mime(self):
        from PIL import Image
        for format_, mime in (("JPEG", "image/jpeg"), ("WEBP", "image/webp")):
            with self.subTest(format=format_):
                output = io.BytesIO()
                Image.new("RGB", (2, 2)).save(output, format=format_)
                result = self.library.extract(fields=FIELDS, image=output.getvalue())
                self.assertEqual(result["answers"], {"seller": "Acme"})
                image = self.server.completion_requests()[-1]["messages"][1]["content"][1]
                self.assertTrue(image["image_url"]["url"].startswith(f"data:{mime};base64,"))

    def test_camera_mpo_jpeg_uses_jpeg_mime_and_only_allowed_decoders(self):
        from PIL import Image
        output = io.BytesIO()
        first = Image.new("RGB", (2, 2))
        first.save(output, format="MPO", save_all=True, append_images=[Image.new("RGB", (2, 2), "white")])
        with Image.open(io.BytesIO(output.getvalue())) as decoded:
            self.assertEqual(decoded.format, "MPO")
        with patch.object(Image, "open", wraps=Image.open) as opened:
            result = self.library.extract(fields=FIELDS, image="data:image/jpeg;base64," + encoded(output.getvalue()))
        self.assertEqual(result["answers"], {"seller": "Acme"})
        self.assertEqual(opened.call_args.kwargs["formats"], ("PNG", "JPEG", "WEBP"))
        image = self.server.completion_requests()[-1]["messages"][1]["content"][1]
        self.assertTrue(image["image_url"]["url"].startswith("data:image/jpeg;base64,"))
        for format_ in ("GIF", "BMP", "TIFF"):
            output = io.BytesIO()
            first.save(output, format=format_)
            self.assert_error(400, "invalid_image", image=output.getvalue())

    def test_base64_whitespace_is_accepted_without_relaxing_validation(self):
        value = encoded(png())
        wrapped = " \n\t" + " \r\n".join(value[i:i + 20] for i in range(0, len(value), 20)) + "\t "
        for image in (wrapped, "data:image/png;base64," + wrapped):
            result = self.library.extract(fields=FIELDS, image=image)
            self.assertEqual(result["answers"], {"seller": "Acme"})
        self.assert_error(400, "invalid_image", image=wrapped + "!")
        document = pdf("Acme")
        self.assertEqual(serve._decode_media("\n" + encoded(document) + "\r\n", "pdf"),
                         (document, "application/pdf"))

    def test_image_errors_and_request_combinations_do_not_reach_model(self):
        for value in ("!!!", "", b"", 42, [], b"GIF89a", png()[:24],
                      "data:image/jpeg;base64," + encoded(png()),
                      "data:image/gif;base64," + encoded(png()), "https://example.com/image.png"):
            with self.subTest(value=repr(value)[:60]):
                self.assert_error(400, "invalid_image", image=value)
        for kwargs in ({}, {"state": ""}, {"state": "", "image": png()}, {"state": 12, "image": png()},
                       {"pdf": pdf("Acme"), "state": "Acme"}, {"pdf": pdf("Acme"), "image": png()},
                       {"state": "Acme", "mode": "image"}, {"state": "Acme", "page": 1},
                       {"image": png(), "page": 2},
                       {"pdf": pdf("Acme"), "page": True}, {"pdf": pdf("Acme"), "page": 0},
                       {"pdf": pdf("Acme"), "page": 1.0}, {"pdf": pdf("Acme"), "mode": "other"}):
            with self.subTest(kwargs=list(kwargs)):
                self.assert_error(400, "invalid_request", **kwargs)

    def test_image_size_and_pixel_limits(self):
        with patch.object(serve, "MAX_MEDIA_BYTES", len(png()) - 1):
            self.assert_error(413, "image_too_large", image=png())
        with patch.object(serve, "MAX_IMAGE_PIXELS", 3):
            self.assert_error(413, "image_too_large", image=png())
        self.assert_error(413, "image_too_large", image=png(10_001, 1))

    def test_missing_image_decoder_has_a_clear_error(self):
        with patch.dict(sys.modules, {"PIL": None}):
            self.assert_error(501, "image_support_unavailable", image=png())

    def test_local_backends_refuse_image_without_calling_model(self):
        for device in ("cpu", "cuda", "mps"):
            library = Extractor(self.tokenizer, object(), device, {"prompt_version": "general-v7-en"})
            for media in ({"image": png()}, {"image": "!!!"}, {"pdf": pdf("Acme")},
                          {"pdf": pdf("Acme"), "mode": "image"}, {"pdf": pdf("Acme"), "mode": "image_text"}):
                with self.subTest(device=device, media=list(media)), \
                     patch.object(serve, "_decode_media") as decode, patch.object(serve.subprocess, "Popen") as popen, \
                     self.assertRaises(ExtractionError) as caught:
                    library.extract(fields=FIELDS, **media)
                self.assertEqual((caught.exception.status, caught.exception.code), (400, "image_not_supported"))
                decode.assert_not_called()
                popen.assert_not_called()
                if "pdf" in media:
                    self.assertIn("mode='text'", caught.exception.message)

    def test_local_model_with_image_processor_reads_images(self):
        model = type("VisionModel", (), {"fdem_processor": object()})()
        library = Extractor(self.tokenizer, model, "cuda", {"prompt_version": "general-v7-en"})
        with patch.object(extract, "_generate_image_local", return_value=('{"seller": "Acme"}', 6, None, None)) as run:
            result = library.extract(fields=FIELDS, image=png())
        self.assertEqual(result["answers"], {"seller": "Acme"})
        self.assertEqual(result["checked"], {"seller": "unchecked"})
        model_arg, _, state, fields, image, _, version = run.call_args.args
        self.assertIs(model_arg, model)
        self.assertEqual((state, list(fields), image[:8], version), ("", ["seller"], png()[:8], "general-v7-en"))

    def test_overlong_state_is_rejected_before_decoding_tokenization_or_model_work(self):
        for state in ("a" * 201, "漢" * 201):
            for media in ({}, {"image": png()}):
                with self.subTest(media=list(media), state=state[:1]), patch.object(serve, "MAX_BODY_BYTES", 200), \
                     patch.object(serve, "_decode_media") as decode, patch.object(extract, "extract") as text, \
                     patch.object(extract, "extract_image") as image, self.assertRaises(ExtractionError) as caught:
                    self.library.extract(state, FIELDS, **media)
                self.assertEqual((caught.exception.status, caught.exception.code), (413, "input_too_long"))
                self.assertEqual(caught.exception.extra, {"limit_characters": 200, "characters": 201})
                decode.assert_not_called()
                text.assert_not_called()
                image.assert_not_called()

    def test_exact_state_character_limit_still_works_with_media(self):
        with patch.object(serve, "MAX_BODY_BYTES", 200):
            result = self.library.extract("Seller: Acme.".ljust(200), FIELDS, image=png())
        self.assertEqual(result["answers"], {"seller": "Acme"})

    def test_image_cache_usage_confidence_and_unaligned_or_absent_logprobs(self):
        self.server.usage = {"prompt_tokens": 123, "completion_tokens": 12,
                             "prompt_tokens_details": {"cached_tokens": 50}}
        result = self.library.extract(fields=FIELDS, image=png())
        self.assertEqual(result["usage"], {"prompt_tokens": 123, "cached_tokens": 50, "output_tokens": 12})
        for details in (None, {"content": []}, {"content": [{"token": "token_id:999", "logprob": -0.1}]}):
            with self.subTest(details=details):
                self.server.completion_payload = {"choices": [{"message": {"content": self.server.raw_output},
                                                                "logprobs": details}], "usage": self.server.usage}
                result = self.library.extract(fields=FIELDS, image=png())
                self.assertEqual(result["answers"], {"seller": "Acme"})
                self.assertEqual(result["confidence"], {})
                gated = self.library.extract(fields=FIELDS, image=png(), min_confidence=0.1)
                self.assertEqual(gated["unresolved"]["seller"]["reason"], "low_confidence")

    def test_image_context_rejection_and_other_model_failures(self):
        for status, payload, expected_status, code in (
            (400, {"error": {"message": "maximum context length is 16384 tokens", "code": "context_length_exceeded"}},
             413, "input_too_long"),
            (400, {"error": {"message": "You passed 18000 input tokens and the model's context length is only 16384"}},
             413, "input_too_long"),
            (400, {"error": {"message": "The decoder prompt (length 18000) is longer than the maximum model length of 16384"}},
             413, "input_too_long"),
            (503, {"error": {"message": "offline"}}, 502, "model_server_error"),
            (200, {"choices": []}, 502, "model_server_error"),
            (200, {"choices": [{"message": {"content": "not JSON"}}],
                   "usage": {"prompt_tokens": 1, "completion_tokens": 1}}, 502, "model_output_not_json"),
        ):
            with self.subTest(code=code):
                self.server.completion_status, self.server.completion_payload = status, payload
                with self.assertRaises(ExtractionError) as caught:
                    self.library.extract(fields=FIELDS, image=png())
                self.assertEqual((caught.exception.status, caught.exception.code), (expected_status, code))
                if code == "input_too_long":
                    self.assertIn("image", caught.exception.message)

    def test_text_context_rejection_does_not_claim_an_image_was_sent(self):
        self.server.completion_status = 400
        self.server.completion_payload = {"error": {"message": "maximum context length is 16384 tokens"}}
        with self.assertRaises(ExtractionError) as caught:
            self.library.extract("Seller: Acme.", FIELDS)
        self.assertEqual((caught.exception.status, caught.exception.code), (413, "input_too_long"))
        self.assertIn("schema", caught.exception.message)
        self.assertNotIn("image", caught.exception.message)

    def test_http_and_library_images_match_and_text_only_keeps_original_shape(self):
        made, _, _ = self.capture_main(prompt="general-v7-en")
        body = {"fields": FIELDS, "image": encoded(png())}
        status, response = self.dispatch(made[0].handler, "POST", "/v1/extract", body)
        self.assertEqual(status, 200)
        self.assertEqual(response, self.library.extract(**body))
        text = self.library.extract("Seller: Acme.", FIELDS)
        self.assertEqual(text["checked"], {"seller": "text"})
        self.assertEqual(set(text), {"answers", "confidence", "null_reasons", "spans", "unresolved", "inferred", "dropped",
                                    "checked", "model", "usage"})
        self.assertIn("prompt", self.server.completion_requests()[-1])
        self.assertNotIn("messages", self.server.completion_requests()[-1])

    def test_http_and_library_treat_null_media_keys_as_absent(self):
        made, _, _ = self.capture_main(prompt="general-v7-en")
        for extra in ({"image": None}, {"pdf": None}, {"page": None}, {"mode": None},
                      {"image": None, "pdf": None, "page": None, "mode": None},
                      {"image": encoded(png()), "pdf": None, "page": None, "mode": None}):
            body = {"state": "Seller: Acme.", "fields": FIELDS} | extra
            with self.subTest(extra=extra):
                status, response = self.dispatch(made[0].handler, "POST", "/v1/extract", body)
                self.assertEqual(status, 200, response)
                self.assertEqual(response, self.library.extract(**body))
        for extra in ({"pdf": None, "page": 1}, {"pdf": None, "mode": "text"}):
            body = {"state": "Seller: Acme.", "fields": FIELDS} | extra
            status, response = self.dispatch(made[0].handler, "POST", "/v1/extract", body)
            self.assertEqual((status, response["error"]["code"]), (400, "invalid_request"))
            self.assert_error(400, "invalid_request", **({"state": "Seller: Acme."} | extra))

    def test_text_only_state_validation_errors_keep_the_existing_response(self):
        for extra in ({}, {"state": None}, {"state": ""}, {"state": "  "}, {"state": 42}, {"state": []}):
            with self.subTest(extra=extra):
                self.assertEqual(serve.validate({"fields": FIELDS} | extra),
                                 {"code": "invalid_request", "message": "state must be a nonempty string"})

    def test_http_body_limits_only_increase_for_media(self):
        made, _, _ = self.capture_main(prompt="general-v7-en")
        handler = made[0].handler
        with patch.object(serve, "MAX_BODY_BYTES", 200), patch.object(serve, "MAX_MEDIA_BODY_BYTES", 1000):
            status, error = self.dispatch(handler, "POST", "/v1/extract", {"state": "a" * 201, "fields": FIELDS})
            self.assertEqual((status, error["error"]["code"]), (413, "body_too_large"))
            self.assertEqual(error["error"]["limit_bytes"], 200)
            status, error = self.dispatch(handler, "POST", "/v1/extract",
                                          {"state": "a" * 201, "fields": FIELDS, "image": None, "pdf": None})
            self.assertEqual((status, error["error"]["code"]), (413, "body_too_large"))
            status, response = self.dispatch(handler, "POST", "/v1/extract",
                                             {"image": encoded(png()), "fields": FIELDS, "padding": "x" * 201})
            self.assertEqual(status, 200, response)
            status, error = self.dispatch(handler, "POST", "/v1/extract",
                                          {"image": encoded(png()), "fields": FIELDS, "padding": "x" * 1000})
            self.assertEqual((status, error["error"]["code"]), (413, "body_too_large"))
            self.assertEqual(error["error"]["limit_bytes"], 1000)
            status, error = self.dispatch(handler, "POST", "/v1/extract",
                                          {"state": "a" * 201, "fields": FIELDS, "image": encoded(png())})
            self.assertEqual((status, error["error"]["code"]), (413, "input_too_long"))

    def test_maximum_media_bytes_fit_http_body_with_json_overhead(self):
        made, _, _ = self.capture_main(prompt="general-v7-en")
        image = png().ljust(serve.MAX_MEDIA_BYTES, b"\0")
        body = {"state": "Seller: Acme.", "fields": FIELDS, "image": "data:image/png;base64," + encoded(image)}
        self.assertLess(len(json.dumps(body).encode()), serve.MAX_MEDIA_BODY_BYTES)
        status, response = self.dispatch(made[0].handler, "POST", "/v1/extract", body)
        self.assertEqual(status, 200, response)
        self.assertEqual(response["answers"], {"seller": "Acme"})

    def test_http_and_library_reject_the_same_invalid_media(self):
        made, _, _ = self.capture_main(prompt="general-v7-en")
        for kwargs in ({"image": "!!!"}, {"pdf": "!!!"}, {"pdf": encoded(pdf("Acme")), "image": encoded(png())},
                       {"pdf": encoded(pdf("Acme")), "page": 0}, {"image": encoded(png()), "mode": "text"}):
            body = {"fields": FIELDS} | kwargs
            with self.subTest(kwargs=list(kwargs)):
                status, response = self.dispatch(made[0].handler, "POST", "/v1/extract", body)
                with self.assertRaises(ExtractionError) as caught:
                    self.library.extract(**body)
                error = caught.exception
                self.assertEqual(status, error.status)
                self.assertEqual(response, {"error": {"code": error.code, "message": error.message} | error.extra})

    def test_oversized_invalid_json_keeps_text_body_limit_error(self):
        made, _, _ = self.capture_main(prompt="general-v7-en")
        handler = object.__new__(made[0].handler)
        handler.path = "/v1/extract"
        handler.rfile = io.BytesIO(b"{" * 201)
        handler.wfile = io.BytesIO()
        handler.headers = {"Content-Length": "201"}
        statuses = []
        handler.send_response = statuses.append
        handler.send_header = lambda *args: None
        handler.end_headers = lambda: None
        with patch.object(serve, "MAX_BODY_BYTES", 200), patch.object(serve, "MAX_MEDIA_BODY_BYTES", 1000):
            handler.do_POST()
        response = json.loads(handler.wfile.getvalue())
        self.assertEqual(statuses, [413])
        self.assertEqual(response["error"]["code"], "body_too_large")
        self.assertEqual(response["error"]["limit_bytes"], 200)

    def test_pdf_errors_missing_poppler_timeout_and_byte_limit(self):
        self.assert_error(400, "invalid_pdf", pdf="!!!")
        self.assert_error(400, "invalid_pdf", pdf=encoded(b"not PDF"))
        with patch.object(serve.shutil, "which", return_value=None):
            self.assert_error(501, "pdf_support_unavailable", pdf=pdf("Acme"))
        with patch.object(serve, "MAX_MEDIA_BYTES", 10):
            self.assert_error(413, "pdf_too_large", pdf=pdf("Acme"))

    def test_poppler_output_overflow_kills_a_running_child(self):
        script = "import sys,time; sys.stdout.buffer.write(b'x'*2048); sys.stdout.flush(); time.sleep(10)"
        children = []
        popen = subprocess.Popen
        def spawn(*args, **kwargs):
            child = popen(*args, **kwargs)
            children.append(child)
            return child
        with patch.object(serve, "MAX_MEDIA_BYTES", 1000), patch.object(serve, "PDF_TIMEOUT_SECONDS", 1), \
             patch.object(serve.subprocess, "Popen", side_effect=spawn), self.assertRaises(ExtractionError) as caught:
            serve._run_poppler(sys.executable, ["-c", script])
        self.assertEqual((caught.exception.status, caught.exception.code), (413, "pdf_page_too_large"))
        self.assertIsNotNone(children[-1].poll())

    def test_poppler_discards_stderr_without_a_size_cap(self):
        script = "import sys; sys.stderr.buffer.write(b'x'*100000); print('ok')"
        with patch.object(serve, "MAX_MEDIA_BYTES", 1000), \
             patch.object(serve.subprocess, "Popen", wraps=subprocess.Popen) as popen:
            result = serve._run_poppler(sys.executable, ["-c", script])
        self.assertEqual(result.stdout, b"ok\n")
        self.assertIsNone(result.stderr)
        self.assertEqual(popen.call_args.kwargs["stderr"], subprocess.DEVNULL)

    def test_pdf_text_stdout_overflow_maps_to_character_limit_but_other_failures_remain(self):
        for failure, expected_status, expected_code in (
            (ExtractionError(413, "pdf_page_too_large", "stdout overflow", limit_bytes=serve.MAX_MEDIA_BYTES),
             413, "input_too_long"),
            (ExtractionError(400, "invalid_pdf", "PDF processing exceeded its time limit"), 400, "invalid_pdf"),
            (ExtractionError(400, "invalid_pdf", "PDF is malformed, encrypted, or unreadable"), 400, "invalid_pdf"),
        ):
            with self.subTest(failure=failure.message), patch.object(serve, "_poppler", side_effect=lambda name: name), \
                 patch.object(serve, "_run_poppler", side_effect=[subprocess.CompletedProcess([], 0, b"Pages: 1\n"), failure]), \
                 patch.object(extract, "extract") as text, patch.object(extract, "extract_image") as image, \
                 self.assertRaises(ExtractionError) as caught:
                self.library.extract(fields=FIELDS, pdf=pdf("Acme"))
            self.assertEqual((caught.exception.status, caught.exception.code), (expected_status, expected_code))
            if expected_code == "input_too_long":
                self.assertEqual(caught.exception.extra, {"limit_characters": serve.MAX_BODY_BYTES})
            else:
                self.assertIs(caught.exception, failure)
            text.assert_not_called()
            image.assert_not_called()

    def test_poppler_timeout_kills_a_running_child(self):
        for script in ("import time; time.sleep(10)", "import os,time; os.close(1); os.close(2); time.sleep(10)"):
            children = []
            popen = subprocess.Popen
            def spawn(*args, **kwargs):
                child = popen(*args, **kwargs)
                children.append(child)
                return child
            with self.subTest(script=script), patch.object(serve, "PDF_TIMEOUT_SECONDS", 0.1), \
                 patch.object(serve.subprocess, "Popen", side_effect=spawn), \
                 self.assertRaises(ExtractionError) as caught:
                serve._run_poppler(sys.executable, ["-c", script])
            self.assertEqual((caught.exception.status, caught.exception.code), (400, "invalid_pdf"))
            self.assertIsNotNone(children[-1].poll())

    @unittest.skipUnless(all(shutil.which(tool) for tool in ("pdfinfo", "pdftotext", "pdftoppm")), "Poppler is not installed")
    def test_pdf_modes_check_text_layer_and_return_usable_spans(self):
        for mode in (None, "text", "image", "image_text"):
            with self.subTest(mode=mode):
                with patch.object(serve.subprocess, "Popen", wraps=subprocess.Popen) as run:
                    result = self.library.extract(fields=FIELDS, pdf=encoded(pdf("Wrong page", "Seller: Acme.")),
                                                  page=2, mode=mode)
                self.assertEqual(result["answers"], {"seller": "Acme"})
                self.assertEqual(result["checked"], {"seller": "text"})
                self.assertIn("Acme", result["state"])
                self.assertNotIn("Wrong page", result["state"])
                start, end = result["spans"]["seller"][0]
                self.assertEqual(result["state"][start:end], "Acme")
                commands = [call.args[0] for call in run.call_args_list]
                self.assertTrue(all(not call.kwargs.get("shell", False) and call.kwargs.get("stdout") == subprocess.PIPE
                                    and call.kwargs.get("stderr") == subprocess.DEVNULL for call in run.call_args_list))
                text_command = next(c for c in commands if c[0].endswith("pdftotext"))
                self.assertIn("-layout", text_command)
                rendered = [c for c in commands if c[0].endswith("pdftoppm")]
                self.assertEqual(bool(rendered), mode != "text")
                if rendered:
                    self.assertEqual(rendered[0][rendered[0].index("-r") + 1], "200")
                body = self.server.completion_requests()[-1]
                if mode == "text":
                    self.assertIn("prompt", body)
                    prompt_fields = {"seller": {"type": "text", "instructions": ""}}
                    prompt = extract.build_prompt(self.tokenizer, result["state"], prompt_fields, "general-v7-en")
                    self.assertEqual(body["prompt"], self.tokenizer.encode(prompt))
                else:
                    tail = body["messages"][1]["content"][-1]["text"]
                    self.assertEqual("Acme" in tail, mode != "image")
        self.assert_error(400, "page_out_of_range", pdf=pdf("Acme"), page=2)
        self.assert_error(400, "invalid_pdf", pdf=b"%PDF-1.4\ninvalid")

    @unittest.skipUnless(all(shutil.which(tool) for tool in ("pdfinfo", "pdftotext", "pdftoppm")), "Poppler is not installed")
    def test_pdf_without_text_falls_back_to_image_for_every_mode(self):
        for mode in ("text", "image", "image_text"):
            with self.subTest(mode=mode):
                result = self.library.extract(fields=FIELDS, pdf=pdf(""), mode=mode)
                self.assertEqual(result["checked"], {"seller": "unchecked"})
                self.assertEqual(result["answers"], {"seller": "Acme"})
                self.assertEqual(result["spans"], {})
                self.assertFalse(result["state"].strip())
                self.assertIn("messages", self.server.completion_requests()[-1])

    @unittest.skipUnless(all(shutil.which(tool) for tool in ("pdfinfo", "pdftotext", "pdftoppm")), "Poppler is not installed")
    def test_http_pdf_returns_the_same_state_and_spans_as_the_library(self):
        made, _, _ = self.capture_main(prompt="general-v7-en")
        request = {"fields": FIELDS, "pdf": encoded(pdf("Seller: Acme."))}
        status, response = self.dispatch(made[0].handler, "POST", "/v1/extract", request)
        self.assertEqual(status, 200, response)
        self.assertEqual(response, self.library.extract(**request))
        start, end = response["spans"]["seller"][0]
        self.assertEqual(response["state"][start:end], "Acme")

    @unittest.skipUnless(all(shutil.which(tool) for tool in ("pdfinfo", "pdftotext", "pdftoppm")), "Poppler is not installed")
    def test_http_and_library_pdf_null_page_and_mode_use_defaults(self):
        made, _, _ = self.capture_main(prompt="general-v7-en")
        body = {"fields": FIELDS, "pdf": encoded(pdf("Seller: Acme.")), "image": None, "page": None, "mode": None}
        status, response = self.dispatch(made[0].handler, "POST", "/v1/extract", body)
        self.assertEqual(status, 200, response)
        self.assertEqual(response, self.library.extract(**body))
        self.assertIn("messages", self.server.completion_requests()[-1])

    @unittest.skipUnless(all(shutil.which(tool) for tool in ("pdfinfo", "pdftotext")), "Poppler is not installed")
    def test_local_pdf_text_layer_works_but_blank_fallback_rejects_before_render(self):
        model_result = {"answers": {"seller": "Acme"}, "errors": [], "dropped": {},
                        "prompt_tokens": 20, "output_tokens": 5}
        for device in ("cpu", "cuda", "mps"):
            library = Extractor(self.tokenizer, object(), device, {"prompt_version": "general-v7-en"})
            with self.subTest(device=device), patch.object(extract, "extract", return_value=model_result) as generate, \
                 patch.object(serve.subprocess, "Popen", wraps=subprocess.Popen) as run:
                result = library.extract(fields=FIELDS, pdf=pdf("Seller: Acme."), mode="text")
            self.assertEqual(result["answers"], {"seller": "Acme"})
            self.assertEqual(result["checked"], {"seller": "text"})
            self.assertIn("Acme", generate.call_args.args[3])
            self.assertFalse(any(call.args[0][0].endswith("pdftoppm") for call in run.call_args_list))
            with patch.object(serve.subprocess, "Popen", wraps=subprocess.Popen) as run, \
                 patch.object(serve, "_decode_media", wraps=serve._decode_media) as decode, \
                 self.assertRaises(ExtractionError) as caught:
                library.extract(fields=FIELDS, pdf=pdf(""), mode="text")
            self.assertEqual((caught.exception.status, caught.exception.code), (400, "image_not_supported"))
            self.assertIn("fallback", caught.exception.message)
            self.assertFalse(any(call.args[0][0].endswith("pdftoppm") for call in run.call_args_list))
            self.assertEqual([call.args[1] for call in decode.call_args_list], ["pdf"])

    @unittest.skipUnless(all(shutil.which(tool) for tool in ("pdfinfo", "pdftotext")), "Poppler is not installed")
    def test_overlong_pdf_text_is_rejected_in_every_mode_before_render_or_model(self):
        run_poppler = serve._run_poppler
        def run(executable, arguments):
            if executable.endswith("pdftotext"):
                return subprocess.CompletedProcess([executable, *arguments], 0, ("漢" * 201).encode(), None)
            return run_poppler(executable, arguments)
        for mode in ("text", "image", "image_text"):
            with self.subTest(mode=mode), patch.object(serve, "MAX_BODY_BYTES", 200), \
                 patch.object(serve, "_run_poppler", side_effect=run) as calls, \
                 patch.object(extract, "extract") as text, patch.object(extract, "extract_image") as image, \
                 self.assertRaises(ExtractionError) as caught:
                self.library.extract(fields=FIELDS, pdf=pdf("Acme"), mode=mode)
            self.assertEqual((caught.exception.status, caught.exception.code), (413, "input_too_long"))
            self.assertEqual(caught.exception.extra, {"limit_characters": 200, "characters": 201})
            self.assertFalse(any(call.args[0].endswith("pdftoppm") for call in calls.call_args_list))
            text.assert_not_called()
            image.assert_not_called()

    @unittest.skipUnless(all(shutil.which(tool) for tool in ("pdfinfo", "pdftotext", "pdftoppm")), "Poppler is not installed")
    def test_oversized_pdf_page_is_rejected_before_render_but_text_mode_still_works(self):
        for dimension in (100_000, 1_000_000):
            document = pdf("Seller: Acme.", width=dimension, height=dimension)
            with self.subTest(dimension=dimension), patch.object(serve.subprocess, "Popen", wraps=subprocess.Popen) as run:
                self.assert_error(413, "pdf_page_too_large", pdf=document)
            self.assertFalse(any(call.args[0][0].endswith("pdftoppm") for call in run.call_args_list))
        result = self.library.extract(fields=FIELDS, pdf=document, mode="text")
        self.assertEqual(result["answers"], {"seller": "Acme"})

    @unittest.skipUnless(all(shutil.which(tool) for tool in ("pdfinfo", "pdftotext", "pdftoppm")), "Poppler is not installed")
    def test_small_cropbox_cannot_bypass_large_mediabox_precheck(self):
        for width, height in ((100_000, 100_000), (3000, 2000), (3600.004, 1)):
            # The second case exceeds the pixel limit while both edges remain below 10000.
            document = pdf("", width=width, height=height, page_extra="/CropBox [0 0 100 100]")
            with self.subTest(size=(width, height)), patch.object(serve.subprocess, "Popen", wraps=subprocess.Popen) as run:
                self.assert_error(413, "pdf_page_too_large", pdf=document)
            self.assertFalse(any(call.args[0][0].endswith("pdftoppm") for call in run.call_args_list))
            boxes = [call.args[0] for call in run.call_args_list if "-box" in call.args[0]]
            self.assertEqual(len(boxes), 1)
            self.assertIn("-f", boxes[0])
            self.assertIn("-l", boxes[0])

    @unittest.skipUnless(all(shutil.which(tool) for tool in ("pdfinfo", "pdftotext", "pdftoppm")), "Poppler is not installed")
    def test_mediabox_precheck_matches_poppler_userunit_rotation_and_origin(self):
        from PIL import Image
        for rotation in (0, 90, 180, 270):
            document = pdf("", width=72, height=144, origin=(10, 20),
                           page_extra=f"/CropBox [10 20 46 56] /UserUnit 2 /Rotate {rotation}")
            with self.subTest(rotation=rotation), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "input.pdf"
                path.write_bytes(document)
                info = serve._run_poppler(shutil.which("pdfinfo"), ["-box", "-f", "1", "-l", "1", str(path)]).stdout
                with patch.object(serve, "MAX_IMAGE_DIMENSION", 1), self.assertRaises(ExtractionError) as caught:
                    serve._check_pdf_page_size(info, 1)
                prefix = Path(directory) / "page"
                serve._run_poppler(shutil.which("pdftoppm"), ["-r", "200", "-png", "-singlefile", str(path), str(prefix)])
                with Image.open(prefix.with_suffix(".png")) as rendered:
                    expected = (400, 200) if rotation in (90, 270) else (200, 400)
                    self.assertEqual(rendered.size, expected)
                    bounds = (caught.exception.extra["width"], caught.exception.extra["height"])
                    self.assertTrue(all(actual <= bound <= actual + 1 for actual, bound in zip(rendered.size, bounds)))
                    self.assertEqual(bounds[0] > bounds[1], rotation in (90, 270))

    def test_mediabox_coordinate_difference_rounds_pixels_up(self):
        info = b"Page 2 MediaBox: -10.00 20.00 62.01 164.01\nPage 2 rot: 90\n"
        with patch.object(serve, "MAX_IMAGE_DIMENSION", 1), self.assertRaises(ExtractionError) as caught:
            serve._check_pdf_page_size(info, 2)
        self.assertEqual((caught.exception.extra["width"], caught.exception.extra["height"]), (401, 201))

    def test_api_reference_describes_media_bounds_and_failure_modes(self):
        reference = serve.__doc__
        self.assertIn(str(serve.MAX_MEDIA_BODY_BYTES), reference)
        for term in ("200000", "mode=text", "image_not_supported", "Pillow missing", "Poppler tool missing",
                     "limit_pixels, width, height", "timeout returns 400 invalid_pdf", "image=Path", "pdf=Path"):
            self.assertIn(term, reference)
        self.assertLess(reference.index("  501  "), reference.index("  502  "))

    def test_unreadable_page_dimensions_cannot_bypass_render_limits(self):
        with self.assertRaises(ExtractionError) as caught:
            serve._check_pdf_page_size(b"Page 1 size: unknown\n", 1)
        self.assertEqual((caught.exception.status, caught.exception.code), (400, "invalid_pdf"))


if __name__ == "__main__":
    unittest.main()
