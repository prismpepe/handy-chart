"""説明書に版番号を直に書いていないか（書き換え忘れの元になる）"""
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def test_取扱説明書は版番号を直に書かない():
    s = (DOCS / "取扱説明書.md").read_text(encoding="utf-8")
    assert not re.search(r"v\d+\.\d+\.\d+", s)


def test_説明書の画像は実在する():
    s = (DOCS / "取扱説明書.md").read_text(encoding="utf-8")
    for rel in re.findall(r"\]\((images/[^)]+)\)", s):
        assert (DOCS / rel).exists(), rel


def test_配布zipは列挙どおりの中身になる():
    import sys
    sys.path.insert(0, str(DOCS.parent / "tools"))
    import make_release
    names = [n for _, n in make_release.FILES]
    assert "HandyChart.exe" in names and "簡易仕様書.md" in names and "LICENSE" in names
    assert not any(n.endswith((".log", "settings.json")) for n in names)
    assert make_release.zip_name().startswith("HandyChart_v0.")
