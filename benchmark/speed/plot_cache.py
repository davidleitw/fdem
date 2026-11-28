"""Render the prefix-cache benchmark as one deterministic SVG that follows the reader's light or dark setting.

One file instead of a light/dark pair: the GitHub mobile app does not render <picture>.
"""

import argparse
import json
from html import escape
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DATA = Path(__file__).with_name("cache-20261128.json")
FONT = '-apple-system, "Segoe UI", Helvetica, Arial, sans-serif'
MODELS = (("fdem-9b", "fdem-9b"), ("fdem-4b", "fdem-4b"), ("nuextract3", "NuExtract3"))
WIDTH, HEIGHT = 720, 300
X0, X_MAX, SCALE = 116, 35, 14
BAR_HEIGHT, BAR_GAP = 20, 2
GROUP_TOPS = (94, 154, 214)
LIGHT = {"bg": "#ffffff", "no": "#eb6834", "yes": "#2a78d6", "primary": "#0b0b0b", "secondary": "#52514e",
         "muted": "#898781", "grid": "#e1e0d9", "baseline": "#c3c2b7"}
DARK = {"bg": "#0d1117", "no": "#d95926", "yes": "#3987e5", "primary": "#f0efec", "secondary": "#c3c2b7",
        "muted": "#898781", "grid": "#30363d", "baseline": "#484f58"}


def values_from_json():
    rows = json.loads(DATA.read_text(encoding="utf-8"))["rows"]
    speeds = {
        (row["model"], row["setting"], row["mode"]): row["docs_per_s"]
        for row in rows if row["batch"] == "en-receipts-text"
    }
    return [
        (label, speeds[model, "off", "cold-32"], speeds[model, "fine", "primer-32"])
        for model, label in MODELS
    ]


def bar_path(x_end, y):
    radius = 4
    bottom = y + BAR_HEIGHT
    return (f"M {X0} {y} H {x_end - radius:.2f} "
            f"A {radius} {radius} 0 0 1 {x_end:.2f} {y + radius} "
            f"V {bottom - radius} A {radius} {radius} 0 0 1 "
            f"{x_end - radius:.2f} {bottom} H {X0} Z")


def css(colors):
    return "".join(f".f-{name}{{fill:{value}}}.s-{name}{{stroke:{value}}}" for name, value in colors.items())


def svg(values):
    colors = {name: f'class="f-{name}"' for name in LIGHT}  # fill classes; strokes use s-<name>

    title = "One field list, 30 receipts as text"
    subtitle = "Documents per second · one RTX 5090 · vLLM 0.33.0 · 32 requests in flight"
    description = " ".join(
        f"{label}: {off:.1f} documents per second without cache, {fine:.1f} with cache ({fine / off:.2f}x)."
        for label, off, fine in values
    )
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="title desc">',
        f"  <title id=\"title\">{escape(title)}</title>",
        f"  <desc id=\"desc\">{escape(description)}</desc>",
        f"  <style>{css(LIGHT)}@media (prefers-color-scheme: dark){{{css(DARK)}}}</style>",
        f'  <rect width="{WIDTH}" height="{HEIGHT}" rx="8" {colors["bg"]}/>',
        f'  <g font-family="{escape(FONT)}">',
        f'    <text x="32" y="26" {colors["primary"]} font-size="16" font-weight="600">'
        f"{escape(title)}</text>",
        f'    <text x="32" y="47" {colors["secondary"]} font-size="13">{escape(subtitle)}</text>',
        f'    <rect x="32" y="66" width="12" height="12" rx="3" {colors["no"]}/>',
        f'    <text x="50" y="76" {colors["secondary"]} font-size="12">No cache</text>',
        f'    <rect x="128" y="66" width="12" height="12" rx="3" {colors["yes"]}/>',
        f'    <text x="146" y="76" {colors["secondary"]} font-size="12">'
        "With cache (serve_vllm.sh flags + one priming request)</text>",
    ]

    plot_top = GROUP_TOPS[0] - 4
    plot_bottom = GROUP_TOPS[-1] + 2 * BAR_HEIGHT + BAR_GAP
    for tick in (0, 10, 20, 30):
        x = X0 + tick * SCALE
        ink = "s-grid" if tick else "s-baseline"
        out.append(f'    <line x1="{x}" y1="{plot_top}" x2="{x}" y2="{plot_bottom}" '
                   f'class="{ink}" stroke-width="1" shape-rendering="crispEdges"/>')

    for y, (label, off, fine) in zip(GROUP_TOPS, values):
        ratio = fine / off
        out.append(f'    <text x="32" y="{y + BAR_HEIGHT + 1}" dominant-baseline="middle" '
                   f'{colors["primary"]} font-size="14">{escape(label)}</text>')
        for bar_y, amount, color, value_label in (
            (y, off, colors["no"], f"{off:.1f}"),
            (y + BAR_HEIGHT + BAR_GAP, fine, colors["yes"], f"{fine:.1f}  ·  {ratio:.2f}x"),
        ):
            end = X0 + amount * SCALE
            out.append(f'    <path d="{bar_path(end, bar_y)}" {color}/>')
            out.append(f'    <text x="{end + 8:.2f}" y="{bar_y + BAR_HEIGHT / 2 + 1:.0f}" '
                       f'dominant-baseline="middle" {colors["primary"]} font-size="13" '
                       f'xml:space="preserve">{escape(value_label)}</text>')

    for tick in (0, 10, 20, 30):
        x = X0 + tick * SCALE
        out.append(f'    <line x1="{x}" y1="{plot_bottom}" x2="{x}" y2="{plot_bottom + 4}" '
                   f'class="s-muted" stroke-width="1" shape-rendering="crispEdges"/>')
        out.append(f'    <text x="{x}" y="274" text-anchor="middle" {colors["muted"]} '
                   f'font-size="12">{tick}</text>')
    out.append(f'    <text x="{X0 + X_MAX * SCALE / 2:g}" y="294" text-anchor="middle" {colors["muted"]} '
               'font-size="12">documents per second</text>')
    out.extend(["  </g>", "</svg>"])
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "docs" / "images")
    args = parser.parse_args()
    values = values_from_json()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "cache-speed.svg").write_bytes(svg(values).encode("utf-8"))


if __name__ == "__main__":
    main()
