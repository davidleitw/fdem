"""The cache-speed chart is one deterministic SVG with both themes and its benchmark labels."""

import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "benchmark" / "speed" / "plot_cache.py"
SVG = "{http://www.w3.org/2000/svg}"


def test_plot_cache(tmp_path):
    command = [sys.executable, str(SCRIPT), "--out-dir", str(tmp_path)]
    path = tmp_path / "cache-speed.svg"

    subprocess.run(command, check=True)
    original = path.read_bytes()
    root = ET.fromstring(original)
    assert root.tag == f"{SVG}svg"
    labels = {element.text for element in root.iter(f"{SVG}text")}
    assert {
        "6.7", "12.3  ·  1.84x",
        "21.7", "32.3  ·  1.49x",
        "27.2", "31.5  ·  1.16x",
    } <= labels
    assert b"@media (prefers-color-scheme: dark)" in original

    subprocess.run(command, check=True)
    assert path.read_bytes() == original
