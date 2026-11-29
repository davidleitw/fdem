"""Every number on the site pages must appear in the README of the same language."""

import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGES = [
    ("site/index.html", "README.md"),
    ("site/zh-TW/index.html", "README.zh-TW.md"),
    ("site/assets/flow-phone.svg", "README.md"),
    ("site/assets/flow-phone-zh.svg", "README.zh-TW.md"),
    ("site/assets/cache-speed-phone.svg", "README.md"),
    ("site/assets/cache-speed-phone-zh.svg", "README.zh-TW.md"),
    ("site/assets/src/card-en.html", "README.md"),
    ("site/assets/src/card-zh.html", "README.zh-TW.md"),
]
# site/assets/src/video-cover-dark.html is left out: it repeats docs/images/video-cover.jpg,
# whose totals are sums of docs/results.md rows (the sums are written in that file).
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


class _Text(HTMLParser):
    """Collects visible text plus alt and title attributes; skips style and script."""

    def __init__(self):
        super().__init__()
        self.parts, self._skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script"):
            self._skip += 1
        self.parts += [v for k, v in attrs if k in ("alt", "title", "aria-label") and v]

    def handle_endtag(self, tag):
        if tag in ("style", "script"):
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def numbers(text):
    return set(NUMBER.findall(text))


def page_text(html):
    parser = _Text()
    parser.feed(html)
    return " ".join(parser.parts)


@pytest.mark.parametrize("page, readme", PAGES)
def test_site_numbers_come_from_readme(page, readme):
    shown = numbers(page_text((ROOT / page).read_text(encoding="utf-8")))
    known = numbers((ROOT / readme).read_text(encoding="utf-8"))
    assert shown, page
    assert not shown - known, f"{page} has numbers not in {readme}: {sorted(shown - known)}"
