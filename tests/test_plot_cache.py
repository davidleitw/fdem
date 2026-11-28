"""The cache-speed chart is deterministic and exposes its benchmark labels."""

import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "benchmark" / "speed" / "plot_cache.py"
SVG = "{http://www.w3.org/2000/svg}"


def test_plot_cache(tmp_path):
    command = [sys.executable, str(SCRIPT), "--out-dir", str(tmp_path)]
    paths = [tmp_path / f"cache-speed-{theme}.svg" for theme in ("light", "dark")]

    subprocess.run(command, check=True)
    originals = [path.read_bytes() for path in paths]
    for contents in originals:
        root = ET.fromstring(contents)
        assert root.tag == f"{SVG}svg"
        labels = {element.text for element in root.iter(f"{SVG}text")}
        assert {
            "6.7", "12.3  ·  1.84x",
            "21.7", "32.3  ·  1.49x",
            "27.2", "31.5  ·  1.16x",
        } <= labels

    subprocess.run(command, check=True)
    assert [path.read_bytes() for path in paths] == originals
