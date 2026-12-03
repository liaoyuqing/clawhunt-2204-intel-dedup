"""The README example must run and reproduce its documented output."""

from __future__ import annotations

import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_usage_example_runs(capsys):
    runpy.run_path(str(ROOT / "examples" / "usage.py"), run_name="__main__")
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[0] == "https://news.example.com/Story/9?a=1&b=2"
    assert lines[1] == lines[0]
    assert lines[2] == "https://other.example.net/Story/9"
    assert lines[3] == "ignored: https://news.example.com/Story/9?a=1&b=2"
    assert lines[4] == "entries: 1 merged: True sources: 2"
    assert lines[5] == "same body hash: True"
