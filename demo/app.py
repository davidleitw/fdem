"""FDEM demo: fill typed fields from a page image, a PDF page or plain text.

FDEM_DEMO_MOCK=1 runs a canned backend (mock.py) so the page can be judged without a GPU. Otherwise both models are
downloaded and loaded on CUDA at import, and each extraction runs inside a ZeroGPU allocation.
"""

import base64
import html
import io
import json
import os
import time
from pathlib import Path

import gradio as gr
from PIL import Image

HERE = Path(__file__).parent
EXAMPLES = HERE / "examples"
PRESETS = {p["id"]: p for p in json.loads((EXAMPLES / "presets.json").read_text())}
MODELS = {"fdem-9b": "davidleitw/fdem-9b", "fdem-4b": "davidleitw/fdem-4b"}
TYPES = ("text", "number", "date", "time", "datetime", "duration", "list")
GITHUB = "https://github.com/davidleitw/fdem"
BENCHMARK = "https://huggingface.co/datasets/davidleitw/fdem-benchmark"

if os.environ.get("FDEM_DEMO_MOCK") == "1":
    from fdem import ExtractionError
    from mock import MockExtractor

    EXTRACTORS = {name: MockExtractor(name) for name in MODELS}

    def run_model(name, kwargs):
        return EXTRACTORS[name].extract(**kwargs)
else:
    try:  # ZeroGPU wants spaces imported before anything touches CUDA
        import spaces
    except ImportError:  # a local run without the ZeroGPU package
        spaces = None
    from huggingface_hub import snapshot_download

    from fdem import ExtractionError, Extractor

    EXTRACTORS = {name: Extractor.transformers(snapshot_download(repo), device="cuda") for name, repo in MODELS.items()}

    def run_model(name, kwargs):
        return EXTRACTORS[name].extract(**kwargs)

    if spaces is not None:
        # A page took a median 5 s (9 in 10 under 8.5 s) on an RTX 5090 (fdem-4b, 313 benchmark pages); 30 s leaves room
        # for a slower GPU slice without spending much of a visitor's daily allowance.
        run_model = spaces.GPU(duration=30)(run_model)


# ---------------------------------------------------------------- fields: table view <-> JSON view

def extra_of(spec):
    """What the table cannot show for a field, in a few words."""
    parts = []
    items = spec.get("items")
    if isinstance(items, dict):
        parts.append(f"{len(items)} columns")
    elif isinstance(items, str):
        parts.append(f"items: {items}")
    for key in ("unit", "format", "decimals", "min_confidence"):
        if key in spec:
            parts.append(f"{key}: {spec[key]}")
    return ", ".join(parts)


def spec_to_rows(spec):
    return [[name, f.get("type", "text"), f.get("instructions", ""), extra_of(f)] for name, f in spec.items()]


def rows_to_spec(rows, spec):
    """Table rows to a fields object, keeping table columns, units and formats set in the JSON view."""
    out = {}
    for row in rows or []:
        name, kind, instructions = (str(c or "").strip() for c in (list(row) + ["", "", ""])[:3])
        if not name:
            continue
        kind = kind.lower() or "text"
        if kind not in TYPES:
            raise gr.Error(f"Field “{name}”: the type must be one of {', '.join(TYPES)}.", title="Unknown type")
        if name in out:
            raise gr.Error(f"“{name}” is listed twice. Each field needs its own name.", title="Duplicate field")
        old = spec.get(name, {})
        field = dict(old) if old.get("type") == kind else {"type": kind}
        if kind == "duration":
            field.setdefault("unit", "hours")
        field.pop("instructions", None)
        if instructions:
            field["instructions"] = instructions
        out[name] = field
    return out


def parse_code(code):
    try:
        spec = json.loads(code or "{}")
    except json.JSONDecodeError as e:
        raise gr.Error(f"The fields JSON is not valid: {e.msg} (line {e.lineno}).", title="Invalid JSON") from e
    if not isinstance(spec, dict):
        raise gr.Error("The fields JSON must be an object of {name: spec}.", title="Invalid JSON")
    return spec


def switch_view(view, rows, code, spec):
    if view == "JSON":
        spec = rows_to_spec(rows, spec)
        return gr.update(visible=False), gr.update(visible=True, value=json.dumps(spec, ensure_ascii=False, indent=2)), spec
    spec = parse_code(code)
    return gr.update(visible=True, value=spec_to_rows(spec)), gr.update(visible=False), spec


# ---------------------------------------------------------------- results rendering

NULL_WORDS = {
    "not_stated": ("Not in the document", "The model read the document and found no value for this field."),
    "items_removed": ("Every item removed", "Each item of this list failed a check. The notes below say why."),
    "conflict": ("Conflicting values", "The document states two or more different values and corrects none."),
    "low_confidence": ("Below your threshold", "The model's confidence is under the minimum you set."),
    "order_unclear": ("Day and month unclear", "An all-number date such as 05/03/2026 can be read two ways."),
    "no_year": ("Year not written", "Only a month and day are written. Set a reference date to fill in the year."),
    "no_day": ("Day not written", "Only a year and month are written, and the field's format needs a day."),
    "relative": ("Relative date", "Words such as “tomorrow” need a reference date. Weekday phrases are never resolved."),
    "am_pm_unclear": ("am or pm unclear", "A clock time is written without am/pm or a word such as evening."),
    "unparsed": ("Could not convert", "Something was found, but it cannot be read as a value of this type."),
    "not_in_source": ("Not found in the text", "The model gave a value that does not appear in the document, so it was removed."),
    "wrong_type": ("Wrong type", "The model's value does not fit the field's type, so it was removed."),
    "missing": ("Skipped by the model", "The model left this field out of its answer."),
    "unreadable": ("Unreadable answer", "The model's output for this field was not valid JSON."),
}
INFERRED_WORDS = {
    "am_pm": ("Guessed am/pm", "The document writes the hour without am/pm. Other readings: {readings}."),
    "year_from_reference": ("Year from reference date", "Only a month and day are written; the year comes from the reference date."),
}

ICON_PATHS = {
    "text": '<rect x="2" y="4.5" width="12" height="7" rx="2"/><path d="M5 8h4"/>',
    "number": '<path d="M6.5 2.5 5 13.5M11 2.5l-1.5 11M3 6h10.5M2.5 10h10.5"/>',
    "date": '<rect x="2.5" y="3.5" width="11" height="10" rx="1.5"/><path d="M2.5 6.5h11M5.5 2v3M10.5 2v3"/>',
    "time": '<circle cx="8" cy="8" r="5.5"/><path d="M8 5v3.2l2.2 1.4"/>',
    "datetime": '<rect x="2.5" y="3.5" width="11" height="10" rx="1.5"/><path d="M2.5 6.5h11M5.5 2v3M10.5 2v3M8 8.5v2h1.6"/>',
    "duration": '<path d="M4.5 2.5h7M4.5 13.5h7M5.5 2.5c0 3 5 3.2 5 5.5s-5 2.5-5 5.5M10.5 2.5c0 3-5 3.2-5 5.5s5 2.5 5 5.5"/>',
    "list": '<path d="M6 4.5h7.5M6 8h7.5M6 11.5h7.5"/><path d="M3 4.5h.01M3 8h.01M3 11.5h.01" stroke-width="2"/>',
}


def icon(kind):
    path = ICON_PATHS.get(kind, ICON_PATHS["text"])
    return (f'<svg class="fx-icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.3" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{path}</svg>')


def esc(value):
    return html.escape(str(value), quote=True)


def literal(value):
    return esc(json.dumps(value, ensure_ascii=False))


def render_value(value, spec):
    if value is None:
        return None
    if isinstance(value, list):
        if not value:
            return '<span class="fx-val">[]</span><span class="fx-aside">The document says there are none</span>'
        if any(isinstance(v, dict) for v in value):
            columns = list(spec.get("items") or {}) if isinstance(spec.get("items"), dict) else []
            for row in value:
                for key in row or {}:
                    if key not in columns:
                        columns.append(key)
            head = "".join(f"<th>{esc(c)}</th>" for c in columns)
            body = ""
            for row in value:
                if row is None:
                    body += f'<tr class="fx-removed"><td colspan="{len(columns)}">removed</td></tr>'
                    continue
                cells = ""
                for c in columns:
                    v = row.get(c)
                    cls = ' class="num"' if isinstance(v, (int, float)) else ""
                    cells += f"<td{cls}>{'<span class=fx-nullcell>null</span>' if v is None else esc(v)}</td>"
                body += f"<tr>{cells}</tr>"
            return f'<div class="fx-table-wrap"><table class="fx-table"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'
        return '<div class="fx-chips">' + "".join(
            f'<span class="fx-item">{"null" if v is None else literal(v)}</span>' for v in value) + "</div>"
    unit = f'<span class="fx-aside">{esc(spec["unit"])}</span>' if spec.get("unit") and spec.get("type") == "duration" else ""
    return f'<span class="fx-val">{literal(value)}</span>{unit}'


def confidence_cell(conf, is_null):
    if conf is None:
        return '<div class="fx-conf fx-conf-none" title="No confidence for this answer">–</div>'
    tip = ("How sure the model was that the document does not state this field" if is_null
           else "Read from the model's own token probabilities. It ranks answers; it is not the chance of being right.")
    level = "hi" if conf >= 0.85 else "mid" if conf >= 0.6 else "lo"
    return (f'<div class="fx-conf fx-{level}" title="{esc(tip)}"><span class="fx-bar"><i style="width:{conf * 100:.0f}%">'
            f'</i></span><span class="fx-num">{conf:.2f}</span></div>')


def notes_for(name, body):
    """Badges for a field: unresolved, inferred and dropped entries on the field and on its items and cells."""
    notes = []
    for path, entry in body.get("unresolved", {}).items():
        if path != name and not path.startswith(name + "["):
            continue
        word, tip = NULL_WORDS.get(entry.get("reason"), (entry.get("reason"), ""))
        detail = []
        if entry.get("found"):
            detail.append("Found " + ", ".join(f"“{esc(f)}”" for f in entry["found"]))
        if entry.get("candidates"):
            detail.append("could be " + " or ".join(f"<code>{esc(c)}</code>" for c in entry["candidates"]))
        if entry.get("reason") == "low_confidence" and "value" in entry:
            detail.append(f"would have been <code>{literal(entry['value'])}</code>")
        where = "" if path == name else f"<code>{esc(path[len(name):])}</code> "
        notes.append(f'<span class="fx-badge fx-warn" title="{esc(tip)}">Unresolved</span>'
                     f'<span class="fx-note">{where}{"; ".join(detail) or esc(word)}</span>')
    for path, entries in body.get("inferred", {}).items():
        if path != name and not path.startswith(name + "["):
            continue
        for entry in entries:
            word, tip = INFERRED_WORDS.get(entry.get("reason"), (entry.get("reason", "Guess"), ""))
            readings = ", ".join(entry.get("readings", []))
            found = ", ".join(entry.get("found", []))
            notes.append(f'<span class="fx-badge fx-guess" title="{esc(tip.format(readings=readings))}">Inferred</span>'
                         f'<span class="fx-note">{esc(word)}{f" from “{esc(found)}”" if found else ""}</span>')
    for path, reason in body.get("dropped", {}).items():
        if path == name or not path.startswith(name + "["):
            continue  # a dropped whole field already shows its reason in the value cell
        word, tip = NULL_WORDS.get(reason, (reason, ""))
        notes.append(f'<span class="fx-badge fx-drop" title="{esc(tip)}">Dropped</span>'
                     f'<span class="fx-note"><code>{esc(path[len(name):])}</code> {esc(word.lower())}</span>')
    return "".join(f'<div class="fx-noteline">{n}</div>' for n in notes)


def highlight(text, spans, fields):
    """The document text with every answer span marked; overlapping spans keep the first."""
    marks = sorted((s, e, path) for path, ranges in spans.items() for s, e in ranges)
    out, pos = [], 0
    for start, end, path in marks:
        if start < pos:
            continue
        top = path.split("[")[0]
        out.append(esc(text[pos:start]))
        out.append(f'<mark title="{esc(path)}" data-f="{esc(top)}">{esc(text[start:end])}</mark>')
        pos = end
    out.append(esc(text[pos:]))
    return "".join(out)


def image_data_url(path, max_side=1400):
    with Image.open(path) as im:
        im = im.convert("RGB")
        im.thumbnail((max_side, max_side))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def render_result(body, fields, doc, seconds, model_name):
    answers, reasons, conf = body["answers"], body["null_reasons"], body.get("confidence", {})
    rows = []
    for name, spec in fields.items():
        value, reason = answers.get(name), reasons.get(name)
        if value is None:
            word, tip = NULL_WORDS.get(reason, (reason or "Empty", ""))
            kind = "fx-null-stated" if reason == "not_stated" else "fx-null-other"
            cell = f'<span class="fx-null {kind}" title="{esc(tip)}"><b>null</b>{esc(word)}</span>'
        else:
            cell = render_value(value, spec)
        rows.append(f'''<div class="fx-row{' is-null' if value is None else ''}">
  <div class="fx-name" title="{esc(spec.get('instructions', ''))}">{icon(spec.get('type'))}<span>{esc(name)}</span></div>
  <div class="fx-value">{cell}</div>
  {confidence_cell(conf.get(name), value is None)}
  {notes_for(name, body)}
</div>''')
    filled = sum(answers.get(n) is not None for n in fields)
    empty = len(fields) - filled
    usage = body.get("usage", {})
    tokens = []
    if usage.get("prompt_tokens") is not None:
        tokens.append(f"<span>{usage['prompt_tokens']:,} prompt tokens</span>")
    if usage.get("cached_tokens"):
        tokens.append(f"<span>{usage['cached_tokens']:,} cached</span>")
    tokens.append(f"<span>{usage.get('output_tokens', 0):,} output tokens</span>")
    unchecked = all(v == "unchecked" for v in body.get("checked", {}).values())

    if doc["kind"] == "image":
        page = f'<div class="fx-sheet fx-sheet-image"><img src="{doc["src"]}" alt="The page that was read"></div>'
        caption = "Page image. Values from an image without text are not checked against the page."
    elif doc.get("text"):
        page = f'<div class="fx-sheet fx-sheet-text"><pre>{highlight(doc["text"], body.get("spans", {}), fields)}</pre></div>'
        caption = "Document text. Marked passages are where each value was found; hover a mark for its field."
    else:
        page = '<div class="fx-sheet fx-sheet-empty"><p>This PDF page was read as an image, so there is no text to mark.</p></div>'
        caption = "PDF page"
    return f'''<div class="fx-result">
<section class="fx-doc" aria-label="Document">
  <p class="fx-caption">{caption}</p>
  {page}
</section>
<section class="fx-card" aria-label="Extracted fields">
  <header class="fx-card-head">
    <span class="fx-chip fx-route"><b>POST</b> /v1/extract</span>
    <span class="fx-sum">{filled} filled, {empty} empty</span>
    <span class="fx-chip">{esc(model_name)}</span>
  </header>
  <div class="fx-cols" aria-hidden="true"><span>Field</span><span>Value</span><span>Confidence</span></div>
  {''.join(rows)}
  <div class="fx-foot">
    <span>{esc(model_name)}</span><span>prompt {esc(body.get('model', {}).get('prompt_version', '?'))}</span>
    {''.join(tokens)}<span>{seconds:.1f} s</span>{'<span>image only, not checked against text</span>' if unchecked else ''}
  </div>
</section>
</div>'''


EMPTY_RESULT = '''<div class="fx-empty">
  <p class="fx-empty-title">Results appear here</p>
  <p>Pick an example above, or add your own document and fields, then press <b>Extract fields</b>.
  Each field comes back typed, with a confidence score and, for text, where it was found.
  A field marked <span class="fx-null fx-null-stated"><b>null</b>Not in the document</span> means the page does not state it.</p>
</div>'''


# ---------------------------------------------------------------- actions

def extract(kind, image, text, pdf, page, mode, view, rows, code, spec, model_name, min_conf, ref_date):
    fields = rows_to_spec(rows, spec) if view == "Table" else parse_code(code)
    if not fields:
        raise gr.Error("Add at least one field: a name and a type.", title="No fields")
    kwargs = {"fields": fields}
    if kind == "image":
        if not image:
            raise gr.Error("Upload a page image, or pick one of the examples above.", title="No page image")
        kwargs["image"] = Path(image).read_bytes()
        doc = {"kind": "image", "src": image_data_url(image)}
    elif kind == "pdf":
        if not pdf:
            raise gr.Error("Upload a PDF, then choose the page to read.", title="No PDF")
        kwargs |= {"pdf": Path(pdf).read_bytes(), "page": int(page or 1), "mode": mode}
        doc = {"kind": "pdf"}
    else:
        if not (text or "").strip():
            raise gr.Error("Paste the document text, or pick one of the examples above.", title="No text")
        kwargs["state"] = text
        doc = {"kind": "text", "text": text}
    if (ref_date or "").strip():
        kwargs["reference_date"] = ref_date.strip()
    if min_conf:
        kwargs["min_confidence"] = float(min_conf)
    started = time.perf_counter()
    try:
        body = run_model(model_name, kwargs)
    except ExtractionError as e:
        raise gr.Error(e.message, title=e.code.replace("_", " ").capitalize()) from e
    seconds = time.perf_counter() - started
    if kind == "pdf":
        doc["text"] = body.get("state", "")
    return render_result(body, fields, doc, seconds, model_name), json.dumps(body, ensure_ascii=False, indent=2), fields


def load_preset(preset_id):
    p = PRESETS[preset_id]
    image = str(EXAMPLES / p["image"]) if p["kind"] == "image" else None
    text = p.get("state", "")
    return (gr.Tabs(selected=p["kind"]), p["kind"], image, text, gr.update(visible=True, value=spec_to_rows(p["fields"])),
            gr.update(visible=False, value=json.dumps(p["fields"], ensure_ascii=False, indent=2)),
            p["fields"], "Table", EMPTY_RESULT, "")


# ---------------------------------------------------------------- page

LOGO = '''<svg class="fx-logo" viewBox="0 0 40 44" aria-hidden="true">
<path d="M8 3h17l10 10v25a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3z" fill="none" stroke="currentColor" stroke-width="3" stroke-linejoin="round"/>
<path d="M25 3v10h10" fill="none" stroke="currentColor" stroke-width="3" stroke-linejoin="round"/>
<g fill="var(--fx-accent)"><rect x="11" y="15" width="11" height="3" rx="1.5"/><rect x="11" y="31" width="16" height="3" rx="1.5"/>
<circle cx="12.5" cy="24.5" r="1.5"/><circle cx="17.5" cy="23" r="1.2"/><circle cx="21.5" cy="25.5" r="1.2"/><circle cx="25.5" cy="23.5" r="1.2"/><circle cx="28.5" cy="26" r="1.2"/></g>
</svg>'''

HEADER = f'''<header class="fx-header">
  <div class="fx-brand">{LOGO}<span class="fx-word">FDEM</span><span class="fx-full">Field-level Data Extraction Model</span></div>
  <nav class="fx-links">
    <a href="{GITHUB}" target="_blank" rel="noopener">GitHub</a>
    <a href="https://huggingface.co/davidleitw/fdem-9b" target="_blank" rel="noopener">fdem-9b</a>
    <a href="https://huggingface.co/davidleitw/fdem-4b" target="_blank" rel="noopener">fdem-4b</a>
    <a href="{BENCHMARK}" target="_blank" rel="noopener">Benchmark</a>
  </nav>
</header>
<div class="fx-hero">
  <h1>Read the page. Fill what's there. <span>Say what isn't.</span></h1>
  <p>Give it a page image, a PDF page or plain text, and the fields you want. Each field comes back typed, with a
  confidence score and where it was found. Empty means the document does not state it: FDEM leaves a field blank rather than guess.</p>
</div>'''

FOOTER = f'''<p class="fx-pagefoot">Runs on a shared GPU with a small daily allowance per visitor; one extraction takes a few seconds.
Code and weights are Apache-2.0. The example pages keep <a href="{GITHUB}/blob/master/demo/examples/SOURCES.md" target="_blank" rel="noopener">their sources' licences</a>.</p>'''


def color(name, values):
    keys = ("c50", "c100", "c200", "c300", "c400", "c500", "c600", "c700", "c800", "c900", "c950")
    return gr.themes.Color(name=name, **dict(zip(keys, values)))


BLUE = color("fdem_blue", ["#f0f5fb", "#dde8f6", "#c2d6ee", "#9cbde3", "#6fa8f5", "#3f78bf", "#1c4e9c", "#183f7f",
                           "#153466", "#112a52", "#0b1b36"])
SLATE = color("fdem_slate", ["#f5f8fc", "#eaf0f7", "#d5e2f0", "#b6c5d9", "#8a9bb4", "#5f7190", "#44597a", "#2e3f5a",
                             "#1b2e49", "#0e1a2e", "#08111f"])

THEME = gr.themes.Base(
    primary_hue=BLUE, secondary_hue=BLUE, neutral_hue=SLATE, radius_size=gr.themes.sizes.radius_md,
    font=[gr.themes.GoogleFont("Public Sans"), "ui-sans-serif", "system-ui", "sans-serif"],
    font_mono=[gr.themes.GoogleFont("JetBrains Mono"), "ui-monospace", "SFMono-Regular", "monospace"],
).set(
    body_background_fill="#eaf0f7", body_background_fill_dark="#08111f",
    body_text_color="#0b1220", body_text_color_dark="#e6eef9",
    body_text_color_subdued="#44597a", body_text_color_subdued_dark="#93a8c6",
    background_fill_primary="#ffffff", background_fill_primary_dark="#0e1a2e",
    background_fill_secondary="#f5f8fc", background_fill_secondary_dark="#0b1628",
    block_background_fill="#ffffff", block_background_fill_dark="#0e1a2e",
    block_border_color="#d5e2f0", block_border_color_dark="#1e3252",
    border_color_primary="#d5e2f0", border_color_primary_dark="#1e3252",
    block_label_text_color="#44597a", block_label_text_color_dark="#93a8c6",
    block_title_text_color="#0b1220", block_title_text_color_dark="#e6eef9",
    block_shadow="none", block_shadow_dark="none",
    input_background_fill="#f7f9fd", input_background_fill_dark="#0a1526",
    input_border_color="#c9d6e8", input_border_color_dark="#22385a",
    input_border_color_focus="#1c4e9c", input_border_color_focus_dark="#6fa8f5",
    button_primary_background_fill="#1c4e9c", button_primary_background_fill_dark="#6fa8f5",
    button_primary_background_fill_hover="#183f7f", button_primary_background_fill_hover_dark="#93bdf7",
    button_primary_text_color="#ffffff", button_primary_text_color_dark="#08111f",
    button_secondary_background_fill="#ffffff", button_secondary_background_fill_dark="#0e1a2e",
    button_secondary_background_fill_hover="#f0f5fb", button_secondary_background_fill_hover_dark="#16294a",
    button_secondary_border_color="#c9d6e8", button_secondary_border_color_dark="#22385a",
    button_secondary_text_color="#1c4e9c", button_secondary_text_color_dark="#a9cbfa",
    color_accent="#1c4e9c", color_accent_soft="#dde8f6", color_accent_soft_dark="#16294a",
    slider_color="#1c4e9c", slider_color_dark="#6fa8f5",
    table_even_background_fill="#ffffff", table_even_background_fill_dark="#0e1a2e",
    table_odd_background_fill="#f5f8fc", table_odd_background_fill_dark="#0b1628",
    table_border_color="#dbe5f1", table_border_color_dark="#1e3252",
    table_row_focus="#dde8f6", table_row_focus_dark="#16294a",
    checkbox_label_background_fill_selected="#1c4e9c", checkbox_label_background_fill_selected_dark="#6fa8f5",
    checkbox_label_text_color_selected="#ffffff", checkbox_label_text_color_selected_dark="#08111f",
)

CSS = (HERE / "style.css").read_text()

with gr.Blocks(title="FDEM: field extraction demo") as demo:
    kind = gr.State("image")
    spec = gr.State({})
    gr.HTML(HEADER)
    with gr.Row(elem_classes="fx-presets"):
        gr.HTML('<span class="fx-presets-label">Try an example</span>', elem_classes="fx-presets-lead")
        preset_buttons = {pid: gr.Button(p["label"], size="sm", variant="secondary", elem_classes="fx-preset")
                          for pid, p in PRESETS.items()}
    with gr.Row(equal_height=False, elem_classes="fx-work"):
        with gr.Column(scale=5, min_width=300, elem_classes="fx-panel"):
            gr.HTML('<h2 class="fx-panel-title">Document</h2>')
            with gr.Tabs(selected="image", elem_classes="fx-tabs") as tabs:
                with gr.Tab("Page image", id="image") as tab_image:
                    image = gr.Image(type="filepath", sources=["upload", "clipboard"], show_label=False, height=520,
                                     buttons=[], placeholder="Drop a page image here, or click to upload (PNG, JPEG or WebP)")
                with gr.Tab("Text", id="text") as tab_text:
                    text = gr.Textbox(lines=22, max_lines=30, show_label=False, placeholder="Paste the document text",
                                      elem_classes="fx-doctext")
                with gr.Tab("PDF", id="pdf") as tab_pdf:
                    pdf = gr.File(file_types=[".pdf"], type="filepath", show_label=False, height=200)
                    with gr.Row():
                        page = gr.Number(1, label="Page", precision=0, minimum=1, min_width=90, scale=1)
                        mode = gr.Radio([("Image and text", "image_text"), ("Text layer", "text"), ("Image", "image")],
                                        value="image_text", label="Read the page as", scale=4)
        with gr.Column(scale=6, min_width=300, elem_classes="fx-panel"):
            with gr.Row(elem_classes="fx-fields-head"):
                gr.HTML('<h2 class="fx-panel-title">Fields</h2>')
                view = gr.Radio(["Table", "JSON"], value="Table", show_label=False, container=False,
                                elem_classes="fx-toggle", min_width=0, scale=0)
            table = gr.Dataframe(headers=["name", "type", "instructions", "extra"], datatype="str", type="array",
                                 column_count=4, static_columns=[3], show_label=False, max_height=340,
                                 buttons=[], elem_classes="fx-fieldtable")
            code = gr.Code(language="json", visible=False, show_label=False, lines=14, max_lines=24)
            gr.HTML('<p class="fx-hint">Types: <code>text</code> <code>number</code> <code>date</code> <code>time</code> '
                    '<code>datetime</code> <code>duration</code> <code>list</code>. Click a cell to edit it. Table columns, '
                    'units and date formats are set in the JSON view and kept when you switch back.</p>')
            model = gr.Radio(list(MODELS), value="fdem-9b", label="Model", elem_classes="fx-toggle fx-model",
                             info="fdem-9b is more accurate; fdem-4b is smaller and faster.")
            with gr.Accordion("Options", open=False, elem_classes="fx-options"):
                ref_date = gr.Textbox(label="Reference date", placeholder="YYYY-MM-DD",
                                      info="The document's date, used to resolve “tomorrow” or a date without a year.")
                min_conf = gr.Slider(0, 1, value=0, step=0.05, label="Minimum confidence",
                                     info="Answers below it come back empty. 0 turns it off.")
            run = gr.Button("Extract fields", variant="primary", size="lg", elem_classes="fx-run")
    result = gr.HTML(EMPTY_RESULT, elem_classes="fx-result-block")
    with gr.Accordion("Raw response (JSON)", open=False, elem_classes="fx-raw"):
        raw = gr.Code(language="json", interactive=False, show_label=False, max_lines=40)
    gr.HTML(FOOTER)

    tab_image.select(lambda: "image", None, kind)
    tab_text.select(lambda: "text", None, kind)
    tab_pdf.select(lambda: "pdf", None, kind)
    view.input(switch_view, [view, table, code, spec], [table, code, spec])
    for pid, button in preset_buttons.items():
        button.click(lambda pid=pid: load_preset(pid), None,
                     [tabs, kind, image, text, table, code, spec, view, result, raw])
    run.click(extract, [kind, image, text, pdf, page, mode, view, table, code, spec, model, min_conf, ref_date],
              [result, raw, spec], scroll_to_output=True)
    demo.load(lambda: load_preset("invoice"), None, [tabs, kind, image, text, table, code, spec, view, result, raw])

if __name__ == "__main__":
    demo.launch(theme=THEME, css=CSS, footer_links=[], allowed_paths=[str(EXAMPLES)])
