"""Build the bundled display serif (Noto Serif SC, SIL OFL 1.1) as a woff2 subset.

The HUD, the desktop HUD page and menus set names in --font-display. Only glyphs that appear in the project's
source text are kept, so the file stays small; anything newer falls back to the system serif.

    python tools/font-subset/subset_display_font.py [path/to/NotoSerifSC-VF.ttf]

Requires fonttools + brotli. Re-run after adding new Chinese names to content packs.
"""
import pathlib, re, sys
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from fontTools import subset

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else r"C:\Windows\Fonts\NotoSerifSC-VF.ttf")
OUT = ROOT / "packages/assets-gen/interface/fonts/empire-serif.woff2"
SCAN = ["packages/client/src", "packages/client/index.html", "packages/data/src", "packages/contracts/src",
        "crates/empire-hud/src/webview/web"]

chars = set(chr(c) for c in range(0x20, 0x7F)) | set("·—…“”‘’「」『』《》〈〉、。，．：；！？（）【】〔〕～￥％＋－×÷＝ⅠⅡⅢⅣⅤ✦◆")
for rel in SCAN:
    p = ROOT / rel
    for f in ([p] if p.is_file() else p.rglob("*")):
        if f.suffix in {".ts", ".js", ".html", ".json", ".css"} and f.is_file():
            chars |= set(re.findall(r"[\u3000-\u303f\u4e00-\u9fff\uff00-\uffef]", f.read_text(encoding="utf-8", errors="ignore")))

font = TTFont(SRC, lazy=False)
opts = subset.Options(); opts.layout_features = ["*"]; opts.name_IDs = ["*"]
sub = subset.Subsetter(opts); sub.populate(text="".join(sorted(chars))); sub.subset(font)
font = instancer.instantiateVariableFont(font, {"wght": (400, 700)})
OUT.parent.mkdir(parents=True, exist_ok=True)
font.flavor = "woff2"; font.save(OUT)
print(f"{len(chars)} chars -> {OUT.relative_to(ROOT)} ({OUT.stat().st_size // 1024} KB)")
