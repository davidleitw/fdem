"""fdem HTTP API, v1. POST /v1/extract fills a list of fields from a document; GET /v1/health reports readiness.
At startup the server loads the model and runs one warm-up request; it accepts requests only if that succeeds.

Usage: python -m fdem.serve --model <model dir> [--backend vllm|chat|transformers] [--port 8000]
       Start vLLM as in examples/serve_vllm.sh, then:
       python -m fdem.serve --backend vllm --model <model dir> --vllm-url http://127.0.0.1:8091
       Or start an OpenAI-compatible chat server (llama-server, Ollama, mlx-vlm or LM Studio), then:
       python -m fdem.serve --backend chat --model <model dir> --server-url http://127.0.0.1:8080/v1
The model directory's fdem.json names the prompt version the model was trained on; --prompt overrides it.
For vLLM, max-model-len must be >=16384 (MAX_TOTAL_TOKENS), vision must be enabled, and the local tokenizer directory must match the served model. Confidence requires returned logprobs; for image input, confidence can be missing when the returned tokens cannot be matched to the answer text.
Call: curl -s localhost:8000/v1/extract -d '{"state": "Seller: Kobayashi Bookstore. Total: 320 dollars. Pick up by August 5.",
        "fields": {"seller": {"type": "text", "instructions": "Seller name"}, "total": {"type": "number"},
                   "pickup_by": {"type": "date", "format": "%d/%m/%Y"}}, "reference_date": "2026-07-20", "min_confidence": 0.5}'
Library:
  from pathlib import Path
  from fdem import Extractor
  extractor = Extractor.vllm("/path/to/model")
  result = extractor.extract("Seller: Acme.", {"seller": {"type": "text"}})
  result = extractor.extract(fields={"seller": {"type": "text"}}, image=Path("receipt.jpg").read_bytes())
  result = extractor.extract(fields={"seller": {"type": "text"}}, pdf=Path("invoice.pdf").read_bytes(), page=2, mode="text")

GET /v1/health -> 200 {"status": "ready", "model": {...}}. Any other path -> 404 not_found.

Request, POST /v1/extract (JSON object, at most 200000 bytes for text, 34603008 bytes (33 MiB) with image/pdf, at most 20 fields):
The media body limit allows 32 MiB of base64 for 24 MiB of decoded media plus 1 MiB for JSON, fields, state and whitespace.
The entire encoded request must still fit this limit. Null image, pdf, page and mode are treated as absent.
  state           the document text, a nonempty string when supplied; required unless image or pdf is supplied. For image it may accompany the image.
                  A pdf cannot be combined with state or image. Supplied state and extracted PDF text are limited to 200000
                  Python characters in every mode, before tokenization or model work; longer text returns 413 input_too_long.
  image           one PNG, JPEG or WebP. HTTP: base64 or data URL; library: bytes, base64 or data URL. Decoded bytes are at most
                  25165824, each edge at most 10000 pixels, and the image at most 40000000 pixels. The image is decoded and
                  checked against its file signature before it reaches the model. JPEG includes camera JPEGs identified as MPO.
                  Standard base64 may contain whitespace. Image input needs vLLM, a chat server whose model reads images,
                  or the transformers backend on a model folder with its image processor (preprocessor_config.json),
                  such as the released models.
  pdf             one PDF. HTTP: base64 or data URL; library: bytes, base64 or data URL. Decoded bytes are at most 25165824.
                  Only the selected page's text is extracted; each Poppler call has a 30-second timeout and a
                  25165824-byte stdout cap. Stderr is discarded. A timeout returns 400 invalid_pdf. No OCR is run.
  page            pdf only: positive 1-based page number, default 1
  mode            pdf only: text, image or image_text, default image_text. text uses the page text layer; image sends the
                  rendered page; image_text sends the page image followed by its text. A page with no text falls back to image.
                  Pages are rendered at 200 DPI only when a mode or blank text needs an image. Rendering uses MediaBox;
                  the same edge and pixel limits apply before rendering. A conservative margin for pdfinfo's rounded
                  coordinates may reject a page within one pixel of a limit. A backend that does not read images accepts
                  mode=text only when the page has text; other modes and blank-page fallback return 400 image_not_supported.
  fields          (required) {name: spec}; names are English (ASCII, at least one letter). spec:
                    type          text, number, date, time, datetime, duration or list
                    instructions  optional string for the model
                    decimals      number fields or items: integer 0-6, rounds half up
                    unit          duration fields or items (required there): seconds, minutes, hours, days, weeks, months, years
                    items         list only: a scalar type name (default text) or an object {column: spec} of cell specs
                                  (cells take type, instructions, decimals, unit, format; no nested lists)
                    format        date, time, datetime fields or items: how the answer is written. Directives %Y %m %d %H %M %S
                                  (date: %Y %m %d, time: %H %M %S, datetime: all); any other % sequence is invalid. Literal
                                  characters are kept ("%d/%m/%Y"). Absent: ISO (YYYY-MM-DD, HH:MM or HH:MM:SS, YYYY-MM-DDTHH:MM).
                                  Applies to everything the API writes for that value: answers, candidates, readings,
                                  low_confidence values. On a list spec it applies to the items; row cells carry their own.
                    min_confidence  this field's gate, overriding the top-level one (top-level fields only)
  reference_date  optional YYYY-MM-DD, the document's date: resolves dates without a year and words such as "tomorrow"
  min_confidence  optional number from 0 to 1: a field whose confidence is below it becomes null (see low_confidence). No gate by default.
Only type, instructions and items reach the model; decimals, unit, format and min_confidence are applied by the API after the model answers.

Response 200: {"answers", "confidence", "null_reasons", "spans", "unresolved", "inferred", "dropped", "checked", "model", "usage"}, every section always present. PDF responses also include "state".
  usage      {"prompt_tokens": int|null, "cached_tokens": int|null, "output_tokens": int}: text calls count prompt tokens locally;
             image calls use vLLM's reported prompt-token count, or null when unavailable. cached_tokens is null when unavailable
             and always null for the transformers backend; output_tokens includes a terminal stop token.
  checked    {field: "text"|"unchecked"} for every field: the source check uses the supplied state or PDF text when nonempty;
             image-only input with no text is unchecked. OCR is not run.
  state      PDF responses include the exact selected-page text extracted by Poppler, for use with spans.
A path names a value: "field", "field[i]" (list item) or "field[i].col" (row cell). i counts the model's list, so field[i] is
answers[field][i] in every section.
  answers     Every field. Typed values are normalized (see format). Null means no usable value: not in the document, or listed in
              unresolved/dropped. In a list of a typed item (items: number, date, ...) or a table, an item or cell that was
              removed (source check, conversion) leaves a null at its index; when every item of a nonempty list is removed
              the whole field is null (items_removed). A text list (no items, or items "text") passes the source check
              whole or not at all: one item without evidence makes the field null (not_in_source). [] always means the
              document says there are none.
  confidence  {field: number|null} from 0 to 1, read from the model's own output probabilities, rounded to 4 decimals. For an
              answer that is not null: exp(lowest log-probability among the tokens of the field's value); a list's value is
              the whole list. For a null the model itself wrote (null_reasons: not_stated): the probability it gave to null
              at that point, so a low number means it saw something it might have filled. It ranks answers; it is not a
              calibrated probability of being right. With vLLM and transformers a field has no entry when there is no
              score: a null with any other reason, or output token ids that cannot be lined up with the text. With the chat
              backend every field has an entry, null when there is no score.
  null_reasons {field: reason} for every top-level field whose answer is null, exactly one reason each:
                not_stated     the model read the document and gave no value (see confidence[field])
                a reason of unresolved (conflict, low_confidence, order_unclear, no_year, no_day, relative, am_pm_unclear,
                               unparsed): the document has something for this field; details in unresolved[field]
                a reason of dropped (not_in_source, wrong_type, missing, unreadable): the model's answer was not usable
                items_removed  a list whose every item was removed; see dropped and unresolved under field[i]
  spans       {path: [[start, end], ...]} for answers whose source position is known: Python str indices into state, end
              exclusive, every occurrence in order. text: the value, also where the document writes it with other spacing or
              line breaks (an ISO date given for a text field: where the date is written); number: the number written (with its multiplier unit);
              date, time, datetime: the written expression grounding matched (for a resolved date such as 1/15 or 明天, the
              copied expression; for a full date, each way the document writes it, also month and day alone when the year is
              written elsewhere); datetime written as separate date and time: one span only if both are written once on one
              line. No path: durations, 0 read from words such as free, clock times spelled with English words, anything
              not located exactly.
  unresolved  {path: entry}, null in answers. Every entry has "reason" and, except low_confidence, "found" (the document's
              wording, in a list), plus the keys named below. Reasons:
                conflict         {"found": [...]} the document states two or more different values and corrects none
                                 (whole fields only)
                low_confidence   {"value": the answer as it would have appeared in answers, "confidence": c} c is below min_confidence,
                                 or null when no confidence could be read (whole fields only; runs after the source check and conversion; its spans and inferred are dropped)
              A date, time or datetime the model copied as written, which cannot be converted. The reason is the first
              that matches. date: order_unclear, no_year, no_day (a year and month only, and the field's format needs a day), relative, unparsed. time: am_pm_unclear, unparsed. datetime: the
              date part as for date, then the clock (am_pm_unclear), then unparsed.
                order_unclear    {"candidates": [month-first, day-first]} an all-numeric date such as 05/03/2026; for a datetime
                                 only when the clock is settled (candidates are datetimes)
                no_year          {"parts": {"month": 8, "day": 5}} one month and day, nothing else written, and no
                                 reference_date. With one, the year comes from it (see inferred).
                relative         a relative word (today, tomorrow, 明天, 3天後) or a weekday phrase (next Friday, 下週三, 週五).
                                 Weekday phrases are never resolved; relative words are, but only with reference_date
                am_pm_unclear    {"candidates": [...]} one clock time without am/pm or a period word, e.g. 8點: both readings
                                 (datetime: the date is settled, candidates are datetimes)
                unparsed         anything else: garbled text such as 2O25 年, several dates, a range, an invalid date, a
                                 duration that cannot change unit
              Candidates are written in the field's format.
  inferred    {path: [entry, ...]} values kept in answers that rest on a guess. check them when the choice matters.
                am_pm                {"found": [...], "readings": [...]} the document writes the hour without am/pm, a period
                                     word or a 24-hour form (晚餐8點 -> 20:00); found = that wording, readings = every
                                     reading it allows (datetime: full datetimes), in the field's format
                year_from_reference  {"found": [raw]} a month and day without a year took its year from reference_date, the
                                     nearest one (1/15 on a 2026-07-20 document -> 2027-01-15). Relative words such as 明天 are
                                     resolved from the reference date too, but are not flagged.
  dropped     {path: reason} values the model gave that were set to null or removed: wrong_type, missing (the model omitted the
              field), unreadable (the model's value was not valid JSON), not_in_source (no evidence in the document)
  model       the model and the prompt version in use (the same for text and image calls).

Errors: {"error": {"code", "message", ...}}
  400  invalid_json | invalid_request (bad body, modality, page, state, fields or top-level min_confidence) | invalid_field (+ field) |
       too_many_fields | invalid_format (+ field) | invalid_reference_date | invalid_image | invalid_pdf | image_not_supported |
       page_out_of_range (+ page, pages)
  404  not_found
  413  body_too_large (+ limit_bytes, bytes) | image_too_large (+ limit_bytes, bytes or limit_pixels, width, height when known) |
       pdf_too_large (+ limit_bytes, bytes when known) | pdf_page_too_large (+ limit_bytes, bytes or limit_pixels, width, height:
       conservative raster bounds) |
       input_too_long (+ limit_characters, characters when known for text bound; limit_tokens, tokens when known for context bound)
  500  internal_error (a bug; the server log has the traceback)
  501  image_support_unavailable (Pillow missing) | pdf_support_unavailable (required Poppler tool missing)
  502  model_output_not_json (+ errors, raw_output) | model_server_error
"""

import argparse
import base64
import binascii
import io
import json
import logging
import math
import os
import re
import selectors
import shutil
import subprocess
import tempfile
import threading
import time
import traceback
import warnings
from collections.abc import Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal, ROUND_HALF_UP, localcontext
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Self

from fdem import extract
from fdem.grounding import (DURATION_UNITS, ISO, NUMERIC_DATE, YEAR_MONTH, YEARLESS, clock_inference, conflict_values,
                                   dates_in, duration_in, parse_time, resolve_date, source_spans, unresolved_reading,
                                   valid_datetime, valid_time, year_from_reference)

MAX_BODY_BYTES = 200_000
MAX_MEDIA_BYTES = 24 * 1024 * 1024
MAX_MEDIA_BODY_BYTES = 4 * ((MAX_MEDIA_BYTES + 2) // 3) + 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000
MAX_IMAGE_DIMENSION = 10_000
PDF_TIMEOUT_SECONDS = 30
MAX_FIELDS = 20
FORMAT_DIRECTIVES = {"date": "Ymd", "time": "HMS", "datetime": "YmdHMS"}
PDF_DEFAULT_MODE = "image_text"
PDF_MODES = ("text", "image", "image_text")


def invalid(code, message, field=None):
    return {"code": code, "message": message} | ({} if field is None else {"field": field})


def format_error(fmt, value_type):
    """Why a format cannot apply to values of this type, or None."""
    if value_type not in FORMAT_DIRECTIVES:
        return "is only allowed on date, time and datetime fields or items"
    if not isinstance(fmt, str) or not fmt:
        return "must be a nonempty string"
    allowed = FORMAT_DIRECTIVES[value_type]
    for directive in re.findall(r"%.?", fmt):
        if len(directive) == 1 or directive[1] not in allowed:
            return f"allows only {' '.join('%' + c for c in allowed)} on a {value_type}; got {directive!r}"
    return None


def valid_confidence(value):
    return type(value) in (int, float) and 0 <= value <= 1


def validate(body):
    """Validate a request; return None if valid, otherwise {"code", "message", "field"?} for the error response."""
    if not isinstance(body, dict):
        return invalid("invalid_request", "request must be a JSON object")
    state, fields = body.get("state"), body.get("fields")
    has_image, has_pdf = body.get("image") is not None, body.get("pdf") is not None
    if has_image and has_pdf:
        return invalid("invalid_request", "provide either image or pdf, not both")
    if has_pdf and "state" in body:
        return invalid("invalid_request", "state is not allowed with pdf; the selected PDF page supplies the material")
    if "state" in body and not isinstance(state, str):
        return invalid("invalid_request", "state must be a nonempty string")
    if has_image and "state" in body and not state.strip():
        return invalid("invalid_request", "state must be a nonempty string when supplied with image")
    if not has_image and not has_pdf and (not isinstance(state, str) or not state.strip()):
        return invalid("invalid_request", "state must be a nonempty string")
    if has_image and not isinstance(body["image"], str | bytes):
        return invalid("invalid_image", "image must be PNG, JPEG or WebP bytes, base64, or a data URL")
    if has_pdf and not isinstance(body["pdf"], str | bytes):
        return invalid("invalid_pdf", "pdf must be PDF bytes, base64, or a data URL")
    if has_pdf:
        if body.get("page") is not None and (type(body["page"]) is not int or body["page"] < 1):
            return invalid("invalid_request", "page must be a positive 1-based integer")
        if body.get("mode") is not None and body["mode"] not in PDF_MODES:
            return invalid("invalid_request", f"mode must be one of {', '.join(PDF_MODES)}")
    elif body.get("page") is not None or body.get("mode") is not None:
        return invalid("invalid_request", "page and mode are only allowed with pdf")
    if not isinstance(fields, dict) or not fields:
        return invalid("invalid_request", "fields must be a nonempty object")
    if len(fields) > MAX_FIELDS:
        return invalid("too_many_fields", f"fields must contain at most {MAX_FIELDS} entries")
    if "min_confidence" in body and not valid_confidence(body["min_confidence"]):
        return invalid("invalid_request", "min_confidence must be a number from 0 to 1")

    def check_spec(top, name, spec, cell=False):
        def fail(message, code="invalid_field"):
            return invalid(code, message, top)

        # Field names must be English: the model was trained only on English names; material and answers may use any language
        if not cell and (not isinstance(name, str) or not (name.isascii() and any(c.isalpha() for c in name))):
            return fail(f"field names must be English (ASCII characters), e.g. invoice_number; got: {name}")
        types = tuple(t for t in extract.TYPES if not cell or t != "list")
        if not isinstance(spec, dict) or spec.get("type") not in types:
            return fail(f"fields.{name}.type must be one of {', '.join(types)}")
        if not isinstance(spec.get("instructions", ""), str):
            return fail(f"fields.{name}.instructions must be a string")
        t = spec["type"]
        items = spec.get("items", "text")
        if "items" in spec:
            if t != "list":
                return fail(f"fields.{name}.items is only allowed on list fields")
            if isinstance(items, dict):
                if not items:
                    return fail(f"fields.{name}.items must be a nonempty object of cell specs")
                for col, sub in items.items():
                    if not isinstance(col, str) or not (col.isascii() and any(c.isalpha() for c in col)):
                        return fail(f"field names must be English (ASCII characters), e.g. invoice_number; got: {col}")
                    if err := check_spec(top, f"{name}.items.{col}", sub, cell=True):
                        return err
            elif not isinstance(items, str) or items not in extract.TYPES or items == "list":
                return fail(f"fields.{name}.items must be a scalar type name or an object of cell specs")
        value_type = items if t == "list" and isinstance(items, str) else t
        if "decimals" in spec and (value_type != "number" or type(spec["decimals"]) is not int or not 0 <= spec["decimals"] <= 6):
            return fail(f"fields.{name}.decimals must be an integer from 0 to 6 on a number field or item")
        if value_type == "duration" and spec.get("unit") not in DURATION_UNITS:
            return fail(f"fields.{name}.unit must be one of {', '.join(DURATION_UNITS)}")
        if "unit" in spec and value_type != "duration":
            return fail(f"fields.{name}.unit is only allowed on duration fields or items")
        if "format" in spec and (err := format_error(spec["format"], value_type)):
            return fail(f"fields.{name}.format {err}", "invalid_format")
        if "min_confidence" in spec and (cell or not valid_confidence(spec["min_confidence"])):
            return fail(f"fields.{name}.min_confidence must be a number from 0 to 1 on a top-level field")
        return None

    for name, spec in fields.items():
        if err := check_spec(name, name, spec):
            return err
    if "reference_date" in body:
        try:
            if not ISO.fullmatch(body["reference_date"]):
                raise ValueError
            date.fromisoformat(body["reference_date"])
        except (TypeError, ValueError):
            return invalid("invalid_reference_date", "reference_date must be YYYY-MM-DD")
    return None


def model_spec(spec):
    """The part of a field spec the model was trained on; unit, decimals, format and min_confidence are applied by finish."""
    items = spec.get("items")
    return {"type": spec["type"], "instructions": spec.get("instructions", "")} | (
        {} if items is None else {"items": {k: model_spec(v) for k, v in items.items()} if isinstance(items, dict) else items})


def render(value, kind, fmt):
    """Write a normalized date, time or datetime (ISO) in the field's format; fmt None leaves it unchanged."""
    if fmt is None:
        return value
    day, clock = value.split("T") if kind == "datetime" else (value, None) if kind == "date" else (None, value)
    parts = dict(zip("Ymd", day.split("-"))) if day else {}
    parts |= dict(zip("HMS", [*clock.split(":"), "00", "00"])) if clock else {}
    return re.sub(r"%(.)", lambda m: parts[m[1]], fmt)


def finish(answers, dropped, fields, state, reference, confidence=None, min_confidence=None,
           include_unknown_confidence=False):
    """Check sources, convert typed values, then gate on confidence (confidence: {field: number} from the model's
    log-probabilities, None when unknown). Return the response sections. Original item indices are kept in every section."""
    originals = answers
    if state.strip():
        answers, changed = extract.ground(answers, fields, state)
    else:
        answers, changed = dict(answers), []
    dropped = dropped | dict.fromkeys(changed, "not_in_source")
    unresolved, inferred, spans = {}, {}, {}
    for name in changed:  # a standard-form date the source writes as 03/04/2022: the source has it, its order is open
        spec = fields.get(name)
        if spec and spec["type"] == "date" and isinstance(originals[name], str) and ISO.fullmatch(originals[name]):
            for written in NUMERIC_DATE.finditer(state):
                reason = unresolved_reading("date", written[0], None)
                if reason["reason"] == "order_unclear" and originals[name] in reason["candidates"]:
                    reason["candidates"] = [render(c, "date", spec.get("format")) for c in reason["candidates"]]
                    unresolved[name] = reason
                    del dropped[name]
                    break

    def convert(value, spec, path):
        if value is None:
            return None
        t, fmt, result, notes = spec["type"], spec.get("format"), value, []
        if t == "number" and isinstance(value, float) and not math.isfinite(value):  # NaN, Infinity, 1e400: not JSON
            dropped[path] = "wrong_type"
            return None
        if t == "date" and (ISO.fullmatch(value) or YEAR_MONTH.fullmatch(value)) and not extract.standard_date(value):
            result = None  # shaped like a standard date but not on the calendar (2026-02-30): unparsed below
        elif t == "date" and YEAR_MONTH.fullmatch(value):  # general-v8-en: no day stated; a format with a day cannot be written
            if fmt is not None and "%d" in fmt:
                unresolved[path] = {"reason": "no_day", "found": [value]}
                return None
        elif t == "date" and not ISO.fullmatch(value):
            expr = value[2:] if YEARLESS.fullmatch(value) else value  # general-v8-en --MM-DD reads as month-day
            result = resolve_date(expr, reference)
            if result and year_from_reference(expr):
                notes.append({"reason": "year_from_reference", "found": [value]})
            if result is None and expr is not value:
                unresolved[path] = unresolved_reading(t, expr, reference) | {"found": [value]}
                return None
        elif t == "time":
            result = value if valid_time(value) else parse_time(value)
        elif t == "datetime" and not valid_datetime(value):
            clock = parse_time(value)
            complete = dates_in(value)
            day = next(iter(complete)) if len(complete) == 1 else resolve_date(value, reference) if not complete else None
            result = f"{day}T{clock[:5]}" if day and clock else None
            if result and not complete and year_from_reference(value):
                notes.append({"reason": "year_from_reference", "found": [value]})
        elif t == "duration":
            result = duration_in(value, spec["unit"])
        elif t == "number" and "decimals" in spec:
            number = Decimal(str(value))
            with localcontext() as context:
                context.prec = max(28, len(number.as_tuple().digits) + abs(number.adjusted()) + 8)
                rounded = number.quantize(Decimal(1).scaleb(-spec["decimals"]), rounding=ROUND_HALF_UP)
            result = int(rounded) if spec["decimals"] == 0 else float(rounded)
            if isinstance(result, float) and not math.isfinite(result):  # too large for a float: Infinity is not JSON
                dropped[path] = "wrong_type"
                return None
        if result is None:
            reason = unresolved_reading(t, value, reference)
            if "candidates" in reason:
                reason["candidates"] = [render(c, t, fmt) for c in reason["candidates"]]
            unresolved[path] = reason
            return None
        if t in ("time", "datetime") and (open_ := clock_inference(result[-5:] if t == "datetime" else result, state)):
            readings = [f"{result[:10]}T{r[:5]}" if t == "datetime" else r for r in open_["readings"]]
            notes.append({"reason": "am_pm", "found": open_["found"], "readings": [render(r, t, fmt) for r in readings]})
        if notes:
            inferred[path] = notes
        if found := source_spans(value, spec, state):
            spans[path] = [list(span) for span in found]
        return render(result, t, fmt) if t in FORMAT_DIRECTIVES else result

    for name, spec in fields.items():
        value, items = answers[name], spec.get("items", "text")
        if (found := conflict_values(value)) is not None:
            answers[name] = None
            unresolved[name] = {"reason": "conflict", "found": found}
        elif value is not None and spec["type"] == "list":
            if isinstance(items, dict):
                answers[name] = [{col: convert(row[col], cell, f"{name}[{i}].{col}") for col, cell in items.items()}
                                 for i, row in enumerate(value)]
            else:
                item_spec = spec | {"type": items}
                indices = [i for i in range(len(originals[name])) if f"{name}[{i}]" not in changed]
                slots = [None] * len(originals[name])
                for i, item in zip(indices, value):
                    slots[i] = convert(item, item_spec, f"{name}[{i}]")
                # Items that could not be converted must not turn into [] ("explicitly none").
                answers[name] = slots if any(x is not None for x in slots) or not slots else None
        else:
            answers[name] = convert(value, spec, name)

    kept = {}
    for name, spec in fields.items():
        c, floor = (confidence or {}).get(name), spec.get("min_confidence", min_confidence)
        if answers[name] is None:
            if include_unknown_confidence and name in (confidence or {}):
                kept[name] = None
            continue
        if floor is not None and (c is None or c < floor):  # no reading: the gate cannot vouch for the value
            unresolved[name] = {"reason": "low_confidence", "value": answers[name], "confidence": c}
            answers[name] = None
            if include_unknown_confidence:
                kept[name] = c
            for section in (spans, inferred):
                for path in [p for p in section if p == name or p.startswith(f"{name}[")]:
                    del section[path]
        elif c is not None:
            kept[name] = c
        elif include_unknown_confidence:
            kept[name] = None
    null_reasons = {}
    for name in fields:
        if answers[name] is not None:
            continue
        if name in unresolved:
            null_reasons[name] = unresolved[name]["reason"]
        elif name in dropped:
            null_reasons[name] = dropped[name]
        elif originals[name] is None:
            null_reasons[name] = "not_stated"
            if (c := (confidence or {}).get(name)) is not None:  # the probability of the model's own null
                kept[name] = c
        else:
            null_reasons[name] = "items_removed"
    checked = {name: "text" if state.strip() else "unchecked" for name in fields}
    return {"answers": answers, "confidence": kept, "null_reasons": null_reasons, "spans": spans, "unresolved": unresolved,
            "inferred": inferred, "dropped": dropped, "checked": checked}


# The standard library's listen backlog is 5: at 32 concurrent clients the kernel reset connections.
class APIServer(HTTPServer):
    request_queue_size = 128


class ThreadingAPIServer(ThreadingHTTPServer):
    request_queue_size = 128


class ExtractionError(Exception):
    """An extraction failure carrying ``status``, ``code``, ``message`` and HTTP-body ``extra`` attributes."""

    def __init__(self, status, code, message, **extra):
        super().__init__(message)
        self.status, self.code, self.message, self.extra = status, code, message, extra


def _media_failure(status, code, message, **extra):
    raise ExtractionError(status, code, message, **extra)


def _check_state_length(state):
    if len(state) > MAX_BODY_BYTES:
        _media_failure(413, "input_too_long", f"material exceeds {MAX_BODY_BYTES} characters",
                       limit_characters=MAX_BODY_BYTES, characters=len(state))


def _decode_media(value, kind):
    """Decode bytes or standard base64/data URL (allowing whitespace) and enforce its byte cap."""
    mime_type = None
    if isinstance(value, bytes):
        data = value
    elif isinstance(value, str):
        payload = value
        if value[:5].lower() == "data:":
            header, comma, payload = value.partition(",")
            parts = header[5:].split(";")
            if not comma or len(parts) != 2 or parts[1].lower() != "base64":
                _media_failure(400, "invalid_image" if kind == "image" else "invalid_pdf",
                               f"{kind} data URL must contain a base64 payload")
            mime_type = parts[0].lower()
            if kind == "image" and mime_type not in {"image/png", "image/jpeg", "image/webp"}:
                _media_failure(400, "invalid_image", "image data URL MIME type must be image/png, image/jpeg or image/webp")
            if kind == "pdf" and mime_type not in {"application/pdf", "application/x-pdf"}:
                _media_failure(400, "invalid_pdf", "pdf data URL MIME type must be application/pdf")
        payload = "".join(payload.split())
        max_encoded = 4 * ((MAX_MEDIA_BYTES + 2) // 3)
        if len(payload) > max_encoded:
            _media_failure(413, "image_too_large" if kind == "image" else "pdf_too_large",
                           f"decoded {kind} exceeds {MAX_MEDIA_BYTES} bytes", limit_bytes=MAX_MEDIA_BYTES)
        try:
            data = base64.b64decode(payload, validate=True)
        except (binascii.Error, ValueError):
            _media_failure(400, "invalid_image" if kind == "image" else "invalid_pdf",
                           f"{kind} must be valid base64 or a supported data URL")
    else:
        _media_failure(400, "invalid_image" if kind == "image" else "invalid_pdf",
                       f"{kind} must be supplied as bytes, base64 or a data URL")

    if len(data) > MAX_MEDIA_BYTES:
        _media_failure(413, "image_too_large" if kind == "image" else "pdf_too_large",
                       f"decoded {kind} exceeds {MAX_MEDIA_BYTES} bytes",
                       limit_bytes=MAX_MEDIA_BYTES, bytes=len(data))
    if not data:
        _media_failure(400, "invalid_image" if kind == "image" else "invalid_pdf", f"{kind} is empty")
    if kind == "pdf":
        if b"%PDF-" not in data[:1024]:
            _media_failure(400, "invalid_pdf", "pdf does not have a valid PDF header")
        return data, "application/pdf"

    try:
        from PIL import Image, UnidentifiedImageError
    except ImportError:
        _media_failure(501, "image_support_unavailable", "Image input requires Pillow")

    formats = {"PNG": "image/png", "JPEG": "image/jpeg", "MPO": "image/jpeg", "WEBP": "image/webp"}
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            # Pillow's JPEG factory also opens MPO; MPO has no separate registered decoder.
            with Image.open(io.BytesIO(data), formats=("PNG", "JPEG", "WEBP")) as decoded:
                detected = formats.get(decoded.format)
                if detected is None or (mime_type is not None and mime_type != detected):
                    _media_failure(400, "invalid_image", "image bytes must match PNG, JPEG or WebP magic")
                width, height = decoded.size
                if (width < 1 or height < 1 or width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION or
                        width * height > MAX_IMAGE_PIXELS):
                    _media_failure(413, "image_too_large", "image dimensions or pixel count exceed the limit",
                                   limit_pixels=MAX_IMAGE_PIXELS, width=width, height=height)
                decoded.load()
    except Image.DecompressionBombError:
        _media_failure(413, "image_too_large", "image dimensions exceed the safe decoder limit",
                       limit_pixels=MAX_IMAGE_PIXELS)
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        _media_failure(400, "invalid_image", "image could not be decoded as a complete PNG, JPEG or WebP")
    return data, detected


def _poppler(command):
    executable = shutil.which(command)
    if not executable:
        _media_failure(501, "pdf_support_unavailable",
                       "PDF extraction requires Poppler tools: pdfinfo, pdftotext, and pdftoppm for image modes")
    return executable


def _run_poppler(executable, arguments):
    command = [executable, *arguments]
    process = None
    output = bytearray()
    try:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        deadline = time.monotonic() + PDF_TIMEOUT_SECONDS
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    _media_failure(400, "invalid_pdf", "PDF processing exceeded its time limit")
                for key, _ in selector.select(remaining):
                    chunk = os.read(key.fd, min(65536, MAX_MEDIA_BYTES - len(output) + 1))
                    if not chunk:
                        selector.unregister(key.fileobj)
                        key.fileobj.close()
                        continue
                    if len(output) + len(chunk) > MAX_MEDIA_BYTES:
                        _media_failure(413, "pdf_page_too_large", "Poppler stdout exceeded the byte limit",
                                       limit_bytes=MAX_MEDIA_BYTES, bytes=len(output) + len(chunk))
                    output.extend(chunk)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            _media_failure(400, "invalid_pdf", "PDF processing exceeded its time limit")
        returncode = process.wait(timeout=remaining)
    except subprocess.TimeoutExpired:
        _media_failure(400, "invalid_pdf", "PDF processing exceeded its time limit")
    except OSError:
        _media_failure(400, "invalid_pdf", "PDF could not be processed by Poppler")
    finally:
        if process is not None:
            try:
                if process.poll() is None:
                    process.kill()
            except OSError:
                pass
            try:
                process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass
            for stream in (process.stdout, process.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
    if returncode != 0:
        _media_failure(400, "invalid_pdf", "PDF is malformed, encrypted, or unreadable")
    return subprocess.CompletedProcess(command, returncode, bytes(output), None)


def _check_pdf_page_size(pdfinfo, page):
    """Reject a page whose 200-DPI raster would exceed decoder bounds before rendering it."""
    output = pdfinfo.decode("utf-8", "replace")
    number = r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?"
    match = re.search(rf"^Page\s+{page}\s+MediaBox:\s*({number})\s+({number})\s+({number})\s+({number})\s*$",
                      output, re.M)
    if not match:
        _media_failure(400, "invalid_pdf", "Poppler could not determine the selected page dimensions")
    try:
        left, bottom, right, top = map(float, match.groups())
        width_points, height_points = right - left, top - bottom
        width_dpi, height_dpi = width_points * 200 / 72, height_points * 200 / 72
    except (OverflowError, ValueError):
        _media_failure(400, "invalid_pdf", "Poppler returned invalid selected page dimensions")
    if (not math.isfinite(width_dpi) or not math.isfinite(height_dpi) or width_dpi <= 0 or height_dpi <= 0):
        _media_failure(400, "invalid_pdf", "Poppler returned invalid selected page dimensions")
    # pdfinfo rounds each box coordinate to two decimals, so their difference can understate an edge by 0.01 pt.
    width = math.ceil((width_points + 0.01) * 200 / 72)
    height = math.ceil((height_points + 0.01) * 200 / 72)
    rotation = re.search(rf"^Page\s+{page}\s+rot:\s*([+-]?\d+)\s*$", output, re.M)
    # pdftoppm uses MediaBox without -cropbox, ignores UserUnit, and swaps edges for quarter turns.
    if rotation and int(rotation.group(1)) % 360 in {90, 270}:
        width, height = height, width
    if width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION or width * height > MAX_IMAGE_PIXELS:
        _media_failure(413, "pdf_page_too_large", "PDF page raster would exceed the image dimension or pixel limit",
                       limit_pixels=MAX_IMAGE_PIXELS, width=width, height=height)


def _extract_pdf(data, page, mode, image_supported=True):
    """Read one untrusted PDF page with bounded Poppler calls; render only when the selected mode needs an image."""
    pdfinfo, pdftotext = _poppler("pdfinfo"), _poppler("pdftotext")
    with tempfile.TemporaryDirectory(prefix="fdem-") as directory:
        path = Path(directory) / "input.pdf"
        path.write_bytes(data)
        info = _run_poppler(pdfinfo, [str(path)]).stdout.decode("utf-8", "replace")
        pages = re.search(r"^Pages:\s+(\d+)\s*$", info, re.M)
        if not pages:
            _media_failure(400, "invalid_pdf", "Poppler could not determine the PDF page count")
        page_count = int(pages.group(1))
        if page > page_count:
            _media_failure(400, "page_out_of_range", f"PDF has {page_count} pages; page must be from 1 to {page_count}",
                           page=page, pages=page_count)
        try:
            text_result = _run_poppler(pdftotext, ["-layout", "-f", str(page), "-l", str(page), str(path), "-"])
        except ExtractionError as e:
            # The stdout cap exceeds four UTF-8 bytes per allowed character; overflowing text is necessarily too long.
            if e.status == 413 and e.code == "pdf_page_too_large":
                _media_failure(413, "input_too_long", f"material exceeds {MAX_BODY_BYTES} characters",
                               limit_characters=MAX_BODY_BYTES)
            raise
        state = text_result.stdout.decode("utf-8", "replace")
        _check_state_length(state)
        needs_image = mode in {"image", "image_text"} or not state.strip()
        if not needs_image:
            return state, None, None
        if not image_supported:
            _media_failure(400, "image_not_supported", "PDF page has no text; its image fallback needs a backend that reads images")
        page_info = _run_poppler(pdfinfo, ["-box", "-f", str(page), "-l", str(page), str(path)]).stdout
        _check_pdf_page_size(page_info, page)
        pdftoppm = _poppler("pdftoppm")
        prefix = Path(directory) / "page"
        _run_poppler(pdftoppm, ["-r", "200", "-png", "-f", str(page), "-l", str(page), "-singlefile",
                               str(path), str(prefix)])
        image_path = prefix.with_suffix(".png")
        try:
            image_size = image_path.stat().st_size
        except OSError:
            _media_failure(400, "invalid_pdf", "Poppler did not create the requested page image")
        if image_size > MAX_MEDIA_BYTES:
            _media_failure(413, "pdf_page_too_large", f"rendered PDF page image exceeds {MAX_MEDIA_BYTES} bytes",
                           limit_bytes=MAX_MEDIA_BYTES, bytes=image_size)
        try:
            image_data = image_path.read_bytes()
        except OSError:
            _media_failure(400, "invalid_pdf", "Poppler did not create the requested page image")
        image_data, mime_type = _decode_media(image_data, "image")
        return state, image_data, mime_type


def prompt_version_of(model_dir):
    """The prompt version a released model was trained on, from fdem.json in its directory."""
    path = Path(model_dir) / "fdem.json"
    try:
        version = json.loads(path.read_text())["prompt_version"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ValueError(f"{path} must name the model's prompt_version; otherwise pass --prompt (prompt_version in Python)") from e
    if not isinstance(version, str) or version not in extract.PROMPTS:
        raise ValueError(f"{path}: unknown prompt_version {version!r}")
    return version


class Extractor:
    """Full extraction without HTTP. Construct with vllm(), chat() or transformers().

    Concurrent extract() calls on one instance are supported for vLLM and chat servers.
    The prompt version comes from the model directory's fdem.json unless given.
    """

    _VLLM_PRIMER_MIN_TOKENS = 64
    _VLLM_PRIMER_CACHE_LIMIT = 256
    _VLLM_PRIMER_SENTINELS = ("A", "Z")

    def __init__(self, tokenizer, model, device, info):
        self.tokenizer, self.model, self.device, self.info = tokenizer, model, device, info
        if device == "vllm":
            self._vllm_primer_lock = threading.Lock()
            self._vllm_primer_openings = {}
            self._vllm_primed_openings = {}
            self._vllm_primer_inflight = {}
        # vLLM serves images; a PyTorch model does when it was loaded with its image processor (released folders)
        self.reads_images = device in ("vllm", "chat") or hasattr(model, "fdem_processor")

    @classmethod
    def _load(cls, model_dir, device, backend, prompt_version=None, vllm_url=extract.VLLM_URL,
              chat_url=extract.CHAT_URL, chat_model=None, chat_server_kind="chat", chat_kwargs=None,
              chat_api_key=None):
        model_dir = str(model_dir)
        if prompt_version is None:
            prompt_version = prompt_version_of(model_dir)
        elif prompt_version not in extract.PROMPTS:
            raise ValueError(f"unknown prompt_version {prompt_version!r}")
        if device == "vllm":
            tokenizer, model = extract.load_model(model_dir, device, vllm_url)
        elif device == "chat":
            tokenizer, model = extract.load_model(model_dir, device, chat_url=chat_url, chat_model=chat_model,
                                                  chat_server_kind=chat_server_kind, chat_kwargs=chat_kwargs,
                                                  chat_api_key=chat_api_key)
        else:
            tokenizer, model = extract.load_model(model_dir, device)
        info = {"model_id": model_dir, "prompt_version": prompt_version, "backend": backend}
        if backend == "vllm":
            info |= {"vllm_url": vllm_url, "served_model_id": model.model_id}
        elif backend == "chat":
            info |= {"server_url": chat_url, "server_kind": chat_server_kind, "served_model_id": model.model_id}
        return cls(tokenizer, model, device, info)

    @classmethod
    def vllm(cls, model_dir: str | os.PathLike[str], vllm_url=extract.VLLM_URL, prompt_version=None) -> Self:
        """Load a local tokenizer and generate through the matching vLLM server.

        The first text request with a new field list sends the shared start of its prompt ahead with
        ``max_tokens=1`` when it is at least 64 tokens long so vLLM can reuse it.
        """
        return cls._load(model_dir, "vllm", "vllm", prompt_version, vllm_url)

    @classmethod
    def chat(cls, model_dir: str | os.PathLike[str], server_url=extract.CHAT_URL, model_id=None, server_kind="chat",
             chat_kwargs=None, api_key=None, prompt_version=None) -> Self:
        """Load a local tokenizer and generate through an OpenAI-compatible chat server.

        Args:
            model_dir: Local tokenizer/model directory.
            server_url: Chat server base URL; ``/v1`` is added when absent.
            model_id: Served model id; discovered from ``/v1/models`` when absent.
            server_kind: Server runtime used to send its switch for turning thinking off.
            chat_kwargs: Extra fields merged into each chat-completions request.
            api_key: Optional API key sent as a Bearer token.
            prompt_version: Prompt version, or the version named by ``fdem.json``.
        """
        return cls._load(model_dir, "chat", "chat", prompt_version, chat_url=server_url, chat_model=model_id,
                         chat_server_kind=server_kind, chat_kwargs=chat_kwargs, chat_api_key=api_key)

    @classmethod
    def transformers(cls, model_dir: str | os.PathLike[str], device=None, prompt_version=None) -> Self:
        """Load with PyTorch; choose CUDA, MPS, then CPU when device is omitted."""
        if device is None:
            import torch

            device = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
        return cls._load(model_dir, device, "transformers", prompt_version)

    def extract(self, state: str | None = None, fields: dict[str, dict[str, Any]] | None = None,
                reference_date: str | None = None, min_confidence: float | None = None,
                image: bytes | str | None = None, pdf: bytes | str | None = None,
                page: int | None = None, mode: str | None = None) -> dict[str, Any]:
        """Extract fields from text, an image, or one PDF page.

        Args:
            state: Document text; required alone or optional with an image.
            fields: Field specifications to extract.
            reference_date: YYYY-MM-DD date used to resolve incomplete dates.
            min_confidence: Confidence gate from 0 to 1.
            image: Image bytes, base64, or a data URL; may be supplied with state.
            pdf: PDF bytes, base64, or a data URL; cannot be combined with state or image.
            page: 1-based PDF page number.
            mode: PDF mode: ``text``, ``image``, or ``image_text``.

        Valid combinations are state alone, image with or without state, and PDF alone.
        Returns the full success response dictionary.
        Raises:
            ExtractionError: The HTTP-style failure, with ``status``, ``code``, ``message``, and ``extra`` attributes.
        """
        body = {"fields": fields}
        if state is not None:
            body["state"] = state
        if image is not None:
            body["image"] = image
        if pdf is not None:
            body["pdf"] = pdf
        if page is not None:
            body["page"] = page
        if mode is not None:
            body["mode"] = mode
        if reference_date is not None:
            body["reference_date"] = reference_date
        if min_confidence is not None:
            body["min_confidence"] = min_confidence
        if err := validate(body):
            raise ExtractionError(400, **err)
        if "state" in body:
            _check_state_length(body["state"])
        pdf_mode = body.get("mode", PDF_DEFAULT_MODE)
        if not self.reads_images and ("image" in body or ("pdf" in body and pdf_mode != "text")):
            raise ExtractionError(400, "image_not_supported",
                                  "image input needs vLLM or a model folder with its image processor; "
                                  "for PDFs with text, pass mode='text'")
        fields = {k: v | {"instructions": v.get("instructions", "")} for k, v in body["fields"].items()}
        generation_usage = {}
        image_data = mime_type = None
        if "pdf" in body:
            image_data_bytes, _ = _decode_media(body["pdf"], "pdf")
            state, image_data, mime_type = _extract_pdf(image_data_bytes, body.get("page", 1), pdf_mode,
                                                       image_supported=self.reads_images)
            model_state = state if pdf_mode == "text" or (pdf_mode == "image_text" and state.strip()) else ""
        elif "image" in body:
            image_data, mime_type = _decode_media(body["image"], "image")
            state = body.get("state", "")
            model_state = state if state.strip() else ""
        else:
            model_state = state
        try:
            model_fields = {k: model_spec(v) for k, v in fields.items()}
            if image_data is not None:
                result = extract.extract_image(self.model, self.tokenizer, model_state, model_fields, image_data,
                                               mime_type, self.info["prompt_version"], logprobs=True, usage=generation_usage)
            else:
                if self.device == "vllm" and "image" not in body and "pdf" not in body:
                    self._prime_vllm_text(model_state, model_fields)
                result = extract.extract(self.model, self.tokenizer, self.device, model_state, model_fields,
                                         self.info["prompt_version"], logprobs=True, usage=generation_usage)
        except extract.InputTooLongError as e:
            limit = extract.MAX_TOTAL_TOKENS - extract.MAX_NEW_TOKENS
            material = "material plus image" if image_data is not None else "material plus schema"
            raise ExtractionError(413, "input_too_long", f"{material} exceeds {limit} tokens",
                                  limit_tokens=limit) from e
        except extract.ModelServerError as e:
            raise ExtractionError(502, "model_server_error", str(e))
        if result["errors"] == ["input_too_long"]:
            limit = extract.MAX_TOTAL_TOKENS - extract.MAX_NEW_TOKENS
            raise ExtractionError(413, "input_too_long", f"material plus schema exceeds {limit} tokens",
                                  limit_tokens=limit, tokens=result["prompt_tokens"])
        if result["answers"] is None:
            raise ExtractionError(502, "model_output_not_json", "model output is not a JSON object",
                                  errors=result["errors"], raw_output=result["raw_output"])
        # A general-v8-en model that copied a value as written instead of its standard form: the exam counts that as
        # blank (enforce_contract), the API converts it in code as it always has.
        for path, value in result.get("contract_nulled", {}).items():
            if path in fields:
                result["answers"][path] = value
            elif cell := re.fullmatch(r"(.+)\[(\d+)\]\.(.+)", path):
                result["answers"][cell[1]][int(cell[2])][cell[3]] = value
        reference = date.fromisoformat(body["reference_date"]) if "reference_date" in body else None
        if self.device == "chat":
            confidence = {name: (round(math.exp(result.get("lp_min", {}).get(name)), 4)
                                 if result.get("lp_min", {}).get(name) is not None else None)
                          for name in fields}
        else:
            confidence = {k: round(math.exp(lp), 4) for k, lp in result.get("lp_min", {}).items() if lp is not None}
        response = finish(result["answers"], result["dropped"], fields, state, reference,
                           confidence, body.get("min_confidence"), include_unknown_confidence=self.device == "chat") | {
                          "model": self.info.copy(),
                          "usage": {"prompt_tokens": result["prompt_tokens"],
                                    "cached_tokens": generation_usage.get("cached_tokens"),
                                    "output_tokens": result["output_tokens"]},
                      }
        if "pdf" in body:
            response["state"] = state
        return response

    @staticmethod
    def _vllm_lcp(first, second):
        length = 0
        for left, right in zip(first, second):
            if left != right:
                break
            length += 1
        return tuple(first[:length])

    def _vllm_opening(self, model_fields):
        """Return the prompt prefix that is independent of the material for this field list."""
        prompt_version = self.info["prompt_version"]
        cache_key = (prompt_version, extract.fields_json(model_fields))
        with self._vllm_primer_lock:
            if cache_key in self._vllm_primer_openings:
                return self._vllm_primer_openings[cache_key]
            sentinel_ids = []
            for sentinel in self._VLLM_PRIMER_SENTINELS:
                prompt = extract.build_prompt(self.tokenizer, sentinel, model_fields, prompt_version)
                sentinel_ids.append(extract._vllm_prompt_ids(self.tokenizer, prompt))
            opening = self._vllm_lcp(*sentinel_ids)
            self._vllm_primer_openings[cache_key] = opening
            if len(self._vllm_primer_openings) > self._VLLM_PRIMER_CACHE_LIMIT:
                del self._vllm_primer_openings[next(iter(self._vllm_primer_openings))]
            return opening

    def _prime_vllm_opening(self, opening):
        """Send one prefix request, allowing concurrent requests for the same prefix to share it."""
        # ponytail: an opening stays marked primed after vLLM evicts it; re-prime when usage shows fewer cached tokens if that matters.
        with self._vllm_primer_lock:
            if opening in self._vllm_primed_openings:
                return
            event = self._vllm_primer_inflight.get(opening)
            owner = event is None
            if owner:
                event = threading.Event()
                self._vllm_primer_inflight[opening] = event
        if not owner:
            event.wait()
            return
        try:
            self.model._request("/v1/completions", {
                "model": self.model.model_id, "prompt": list(opening), "max_tokens": 1, "temperature": 0,
            })
        except Exception:
            logging.getLogger(__name__).debug("vLLM prompt cache primer failed", exc_info=True)
        else:
            with self._vllm_primer_lock:
                self._vllm_primed_openings[opening] = None
                if len(self._vllm_primed_openings) > self._VLLM_PRIMER_CACHE_LIMIT:
                    del self._vllm_primed_openings[next(iter(self._vllm_primed_openings))]
        finally:
            with self._vllm_primer_lock:
                self._vllm_primer_inflight.pop(opening, None)
                event.set()

    def _prime_vllm_text(self, state, model_fields):
        prompt_version = self.info["prompt_version"]
        prompt = extract.build_prompt(self.tokenizer, state, model_fields, prompt_version)
        request_ids = extract._vllm_prompt_ids(self.tokenizer, prompt)
        if len(request_ids) + extract.MAX_NEW_TOKENS > extract.MAX_TOTAL_TOKENS:
            return
        opening = self._vllm_lcp(self._vllm_opening(model_fields), request_ids)
        if len(opening) >= self._VLLM_PRIMER_MIN_TOKENS:
            self._prime_vllm_opening(opening)

    def extract_many(self, fields: dict[str, dict[str, Any]], documents: Iterable[str | Mapping[str, Any]],
                     max_workers: int | None = None) -> list[dict[str, Any] | Exception]:
        """Extract one shared field list from documents, preserving input order.

        A document may be a state string, or a mapping of the document arguments accepted by
        :meth:`extract` (for example ``{"state": text}`` or ``{"image": data}``).  Each
        slot contains either the response returned by ``extract`` or the exception raised for
        that document. vLLM dispatches all documents with up to ``max_workers`` concurrent
        workers. Chat runs the first document alone, then runs the rest with the same worker
        limit. ``None`` selects the backend default: 32 for vLLM and 8 for chat. Transformers
        stays sequential.
        """
        if isinstance(documents, (str, bytes, Mapping)):
            raise TypeError("documents must be an iterable of documents (strings or mappings); use extract() for one document")
        if max_workers is None:
            max_workers = 32 if self.device == "vllm" else 8
        if type(max_workers) is not int or max_workers < 1:
            raise ValueError("max_workers must be a positive integer")
        documents = list(documents)
        if not documents:
            return []

        def one(document):
            try:
                if isinstance(document, Mapping):
                    request = dict(document)
                    request["fields"] = fields
                    return self.extract(**request)
                return self.extract(state=document, fields=fields)
            except Exception as error:
                return error

        if self.device not in ("vllm", "chat"):
            return [one(document) for document in documents]

        results = []
        if self.device == "chat":
            results.append(one(documents[0]))
            documents = documents[1:]
        if documents:
            workers = min(max_workers, len(documents))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                results.extend(pool.map(one, documents))
        return results


def main():
    parser = argparse.ArgumentParser(description="Extract typed fields from document text, images, or PDF pages.")
    parser.add_argument("--model", required=True, help="model directory (merged weights, tokenizer, fdem.json)")
    parser.add_argument("--backend", choices=["vllm", "chat", "transformers"], default="vllm",
                        help="inference backend: vLLM, OpenAI-compatible chat, or Transformers")
    parser.add_argument("--vllm-url", help="vLLM base URL (default http://127.0.0.1:8091)")
    parser.add_argument("--server-url", help="OpenAI-compatible chat base URL (default http://127.0.0.1:8080/v1)")
    parser.add_argument("--server-model", help="served chat model id; otherwise discover it from /v1/models")
    parser.add_argument("--server-kind", choices=extract.CHAT_SERVER_KINDS, default="chat",
                        help="the runtime behind --server-url, so fdem sends its switch for turning thinking off")
    parser.add_argument("--chat-api-key", help="API key sent to the chat server as a Bearer token")
    parser.add_argument("--prompt", choices=extract.PROMPTS, help="override the prompt version named in fdem.json")
    parser.add_argument("--port", type=int, default=8000, help="HTTP port (default: 8000)")
    parser.add_argument("--host", default="127.0.0.1", help="HTTP bind host (default: 127.0.0.1)")
    args = parser.parse_args()

    try:
        if args.backend == "vllm":
            extractor = Extractor.vllm(args.model, args.vllm_url or extract.VLLM_URL, args.prompt)
        elif args.backend == "chat":
            extractor = Extractor.chat(args.model, args.server_url or args.vllm_url or extract.CHAT_URL,
                                       args.server_model, args.server_kind, api_key=args.chat_api_key,
                                       prompt_version=args.prompt)
        else:
            extractor = Extractor.transformers(args.model, prompt_version=args.prompt)
    except (OSError, ValueError, extract.ModelServerError) as e:
        raise SystemExit(f"fdem-serve: {e}") from e
    info = extractor.info
    warmup = extract.extract(extractor.model, extractor.tokenizer, extractor.device, "賣家：小林書店。",
                             {"seller": {"type": "text", "instructions": "賣家名稱"}}, info["prompt_version"])
    if not warmup["format_ok"]:
        raise SystemExit(f"Warmup failed; server not started: {warmup}")

    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, payload):
            data = json.dumps(payload, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def fail(self, status, code, message, **extra):
            self.reply(status, {"error": {"code": code, "message": message} | extra})

        def do_GET(self):
            if self.path == "/v1/health":
                return self.reply(200, {"status": "ready", "model": info})
            self.fail(404, "not_found", f"no such path: {self.path}")

        def do_POST(self):
            if self.path != "/v1/extract":
                return self.fail(404, "not_found", f"no such path: {self.path}")
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                return self.fail(400, "invalid_json", "Content-Length must be a nonnegative integer")
            if length < 0:
                return self.fail(400, "invalid_json", "Content-Length must be a nonnegative integer")
            if length > MAX_MEDIA_BODY_BYTES:
                return self.fail(413, "body_too_large", f"request exceeds {MAX_MEDIA_BODY_BYTES} bytes",
                                 limit_bytes=MAX_MEDIA_BODY_BYTES, bytes=length)
            # Modality is known only after JSON parsing: even rejected text-only bodies may now be read and
            # parsed up to the media limit, increasing per-request memory and CPU over the text-only API.
            try:
                body = json.loads(self.rfile.read(length))
            except (UnicodeDecodeError, json.JSONDecodeError):
                if length > MAX_BODY_BYTES:
                    return self.fail(413, "body_too_large", f"request exceeds {MAX_BODY_BYTES} bytes",
                                     limit_bytes=MAX_BODY_BYTES, bytes=length)
                return self.fail(400, "invalid_json", "request is not valid JSON")
            if length > MAX_BODY_BYTES and not (isinstance(body, dict) and
                                                (body.get("image") is not None or body.get("pdf") is not None)):
                return self.fail(413, "body_too_large", f"request exceeds {MAX_BODY_BYTES} bytes",
                                 limit_bytes=MAX_BODY_BYTES, bytes=length)
            if err := validate(body):
                return self.fail(400, **err)
            try:
                response = extractor.extract(body.get("state"), body["fields"],
                                             body.get("reference_date"), body.get("min_confidence"),
                                             image=body.get("image"), pdf=body.get("pdf"), page=body.get("page"),
                                             mode=body.get("mode"))
            except ExtractionError as e:
                return self.fail(e.status, e.code, e.message, **e.extra)
            except Exception:
                traceback.print_exc()
                return self.fail(500, "internal_error", "unexpected server error; see the server log")
            self.reply(200, response)

    # Limitation: the transformers backend handles one request at a time; vLLM batches concurrent requests.
    server_class = ThreadingAPIServer if args.backend in ("vllm", "chat") else APIServer
    server = server_class((args.host, args.port), Handler)
    print(f"ready: http://{args.host}:{args.port}  {info}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
