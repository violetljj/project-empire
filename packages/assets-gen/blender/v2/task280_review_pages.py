"""Publish the photographs after measurement. Use --accept after inspection, --index last.

python task280_review_pages.py B01
python task280_review_pages.py --accept B01
python task280_review_pages.py --index
Use TASK280_BUILDING_PASS=rework on the second pass to preserve the approved first edition.
"""
import argparse
from hashlib import sha256
from html import escape
import json

from PIL import Image, ImageDraw

from task271_review_pages import txt
from task280_review_data import (BASE, GROUPS, HEAT, INDEX, OUT, PREFIX, REWORK, ROOT, STREET_IMAGE, WORK, archived, current,
                                 dump, roster, sha, signed)

CELL, SMALL = 244, 24
STRIDE = CELL + SMALL
TAGS = ("old-blue", "new-blue", "new-red", "old-red")
LABELS = ("旧版蓝方", "本轮蓝方", "本轮红方", "旧版红方")
PAPER = "#f7f4e9"
STYLE = """
:root{color-scheme:light;--ink:#292820;--sub:#57564c;--paper:#f7f4e9;--line:#cac4ae;--brick:#894730}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 system-ui,"Microsoft YaHei",sans-serif}
main{max-width:1320px;margin:auto;padding:32px clamp(15px,4vw,58px) 55px}a{color:#77402e;text-underline-offset:3px}
h1{font-size:clamp(29px,4.3vw,49px);line-height:1.17;margin:13px 0 10px;letter-spacing:-.045em}
h2{font-size:clamp(20px,2.3vw,28px);margin:0;letter-spacing:-.025em}p{max-width:75ch;margin:9px 0 16px}
header{border-bottom:2px solid var(--ink);padding-bottom:15px}nav{display:flex;flex-wrap:wrap;gap:4px 17px;margin-top:17px}
article{padding:23px 0 26px;border-bottom:1px solid var(--line);scroll-margin-top:10px}
.measure{font-size:14px;color:var(--sub);margin:3px 0 9px}.value{font-weight:700;color:var(--brick)}
.photos{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:7px}.cell{background:#e9e6d9;padding:7px 6px}
.cell b{font-size:14px;display:block;padding-left:5px}.photo{display:block;width:100%;aspect-ratio:1;background-repeat:no-repeat}
.samples{display:flex;gap:12px;align-items:center;min-height:76px;justify-content:center}.swatch{display:inline-block;background-repeat:no-repeat;image-rendering:pixelated}
.code{font-family:monospace;overflow-wrap:anywhere;color:var(--sub);font-size:12px}.facts{margin:6px 0;font-size:14px}
section{margin-top:26px}.street{display:block;max-width:100%;height:auto}.directory{margin-top:22px}.entry{display:block;border-top:1px solid var(--line);padding:12px 2px}
.entry strong{display:inline-block;min-width:60px}.entry small{color:var(--sub)}.method{color:var(--sub);margin-top:22px}
@media(max-width:700px){.photos{grid-template-columns:repeat(2,minmax(0,1fr))}.samples{min-height:57px}.cell{padding:4px}.code{font-size:11px}}
"""


def page(title, body):
    return (f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><title>{escape(title)}</title><style>{STYLE}</style>'
            f'</head><body><main>{body}</main></body></html>')


def script(data):
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return '<script id="signed-data" type="application/json">' + payload + "</script>"


def output(group):
    return OUT / f"{PREFIX}{group.lower()}.html"


def validate(item):
    key = item["id"]
    if item["sha256"] == item["oldSha256"] or sha(current(key)) != item["sha256"] or sha(archived(key)) != item["oldSha256"]:
        raise ValueError(f"{key}: changed or not yet revised")
    if not 0 < item["triangles"] <= 6000:
        raise ValueError(f"{key}: face budget")
    dyed, opaque = item["counts"]
    if item["pct"] != (dyed * 100 / opaque):
        raise ValueError(f"{key}: count/percentage mismatch")
    return 150 * opaque <= 10000 * dyed <= 400 * opaque and (key != HEAT or item["furnace24"]["ratio"] >= 1.8)


def draw_strip(group, index, items):
    width, height = CELL * 4, STRIDE * len(items)
    atlas = Image.new("RGBA", (width, height))
    for row, item in enumerate(items):
        for col, tag in enumerate(TAGS):
            for suffix, y in (("", 0), ("-24", CELL)):
                filename = tag + suffix + ".png"
                source = WORK / group / item["id"] / filename
                if sha(source) != item["raw"][filename]:
                    raise ValueError(f"Changed raw photograph: {source}")
                with Image.open(source) as im:
                    atlas.paste(im.convert("RGBA"), (col * CELL, row * STRIDE + y))
    # Lossless RGBA means the signed blue/red counts can be remeasured from the shipped plates.
    path = OUT / f"{PREFIX}{group.lower()}-{index:02d}.webp"
    atlas.save(path, lossless=True, exact=True, method=5)
    return path


def sample(url, x, y, width, height, zoom):
    style = (f"width:{SMALL * zoom}px;height:{SMALL * zoom}px;background-image:url({url});"
             f"background-size:{width * zoom}px {height * zoom}px;background-position:{-x * zoom}px {-y * zoom}px")
    return f'<span class="swatch" title="原生 24 px ×{zoom}" style="{style}"></span>'


def panel(item, plate, row, sheet_rows):
    width, height = 4 * CELL, STRIDE * sheet_rows
    comparisons = []
    for col, tag in enumerate(LABELS):
        x, y = col * CELL, row * STRIDE
        style = (f"background-image:url({plate});background-size:400% {100 * height / CELL:.8f}%;"
                 f"background-position:{100 * x / (width - CELL):.8f}% {100 * y / (height - CELL):.8f}%")
        thumbs = "".join(sample(plate, x, y + CELL, width, height, zoom) for zoom in (1, 3))
        comparisons.append(f'<div class="cell"><b>{tag}</b><a class="photo" href="{plate}" style="{style}" '
                           f'aria-label="{escape(item["name"])}：{tag}原图"></a><div class="samples">{thumbs}</div></div>')
    n, total = item["counts"]
    extra = ""
    if item["id"] == HEAT:
        peak = item["furnace24"]
        def peak_text(v):
            return f'({v["xy"][0]}, {v["xy"][1]}) RGB {tuple(v["rgb"])} · R/G {v["ratio"]:.2f}'
        extra = (f'<p class="facts">蓝方原生 24 px，炉口最亮处：旧 {peak_text(peak["old"])}；'
                 f'<strong>新 {peak_text(peak)}</strong>。在源发光遮罩内按线性亮度选点，不按红绿比挑点。</p>')
    return (f'<article id="{item["id"]}"><h2>{escape(item["name"])}</h2>'
            f'<div class="measure">37° 可辨阵营色　旧 {item["oldPct"]:.2f}% → '
            f'<span class="value">{item["pct"]:.2f}%</span>（{n:,} / {total:,} 像素）'
            f'　·　{item["triangles"]:,} 实绘三角</div><div class="photos">{"".join(comparisons)}</div>{extra}'
            f'<div class="code">{item["id"]} · SHA256 {item["oldSha256"][:12]} → {item["sha256"][:12]}</div></article>')


def publish(group):
    items = []
    for key, _ in roster(group):
        source = WORK / group / key / "measurement.json"
        items.append(json.loads(source.read_text(encoding="utf-8")))
    failed = {item["id"]: item for item in items if not validate(item)}
    dump(WORK / group / "metrics.json", dict(items=items, failed=list(failed)))
    if failed:
        raise ValueError("Outside target: " + "; ".join(
            f'{k} {v["counts"]} {v["pct"]:.4f}% R/G={v.get("furnace24", {}).get("ratio","—")}' for k,v in failed.items()))
    items_public, plates, sections = [], {}, []
    for offset in range(0, len(items), 3):
        members = items[offset:offset + 3]
        path = draw_strip(group, offset // 3 + 1, members)
        plates[path.name] = sha(path)
        for row, item in enumerate(members):
            sections.append(panel(item, path.name, row, len(members)))
            info = {k:v for k,v in item.items() if k != "raw"}
            info["plate"] = dict(file=path.name, row=row, cell=CELL, stride=STRIDE)
            items_public.append(info)
    links = "".join(f'<a href="#{r["id"]}">{escape(r["name"])}</a>' for r in items)
    header = (f'<header><a href="{INDEX}">赤铁建筑总览</a><h1>赤铁建筑 · {group}</h1>'
              f'<p>旧版取自 {BASE}，同镜头与灯光拍摄。每幅主图下方是原生 24 像素及其 3 倍最近邻放大。</p>'
              f'<nav>{links}</nav></header>')
    evidence = dict(baseline=BASE, group=group, items=items_public, plates=plates)
    output(group).write_text(page("赤铁建筑 · " + group, header + "".join(sections) + script(evidence)), encoding="utf-8")


def verify(group):
    data = signed(output(group))
    if data["baseline"] != BASE or list(dict(roster(group))) != [r["id"] for r in data["items"]]:
        raise ValueError(f"Unexpected roster: {group}")
    for file, signature in data["plates"].items():
        if sha(OUT / file) != signature:
            raise ValueError(file)
    for row in data["items"]:
        if not validate(row):
            raise ValueError(row["id"])
        plate = row["plate"]
        y = STRIDE * plate["row"]
        with Image.open(OUT / plate["file"]) as im:
            for blue_col, red_col, field in ((1, 2, "counts"), (0, 3, "oldCounts")):
                blue, red = [im.crop((col * CELL, y, (col+1) * CELL, y+CELL)).convert("RGBA")
                             for col in (blue_col, red_col)]
                pairs = [(b, r) for b,r in zip(blue.get_flattened_data(),red.get_flattened_data(),strict=True)
                         if min(b[3],r[3]) >= 192]
                counts = [sum(r[0]-b[0]>=10 and b[2]-r[2]>=10 for b,r in pairs), len(pairs)]
                if counts != row[field]:
                    raise ValueError(f'{row["id"]}: delivered portrait no longer matches {field}')
            if row["id"] == HEAT:
                peak = row["furnace24"]
                for col, fixture in ((0, peak["old"]), (1, peak)):
                    px, py = fixture["xy"]
                    rgb = im.getpixel((col*CELL+px, y+CELL+py))[:3]
                    if list(rgb) != fixture["rgb"] or rgb[0]/rgb[1] != fixture["ratio"]:
                        raise ValueError("Inconsistent printed 24px furnace readback")
    return data


def accept(group):
    data = verify(group)
    dump(WORK / group / "qa.json", dict(group=group, pageSha256=sha(output(group)),
         accepted={r["id"]:r["sha256"] for r in data["items"]}, needsFix={}))


def street_plate():
    data = json.loads((WORK / "street.json").read_text(encoding="utf-8"))
    sheet = Image.new("RGB", (1480, 595), PAPER)
    draw = ImageDraw.Draw(sheet)
    for col, (nation, name) in enumerate((("ironforge_guild", "赤铁 · 工坊邦"), ("west_europe", "圣盾 · 王国"))):
        for entry in data["entries"][nation]:
            model = entry["id"]
            source = current(model) if col == 0 else archived(model)
            if sha(source) != entry["sha256"]:
                raise ValueError(f"Stale district: {source}")
        source = WORK / (nation + "-street.png")
        if sha(source) != data["photos"][nation]:
            raise ValueError(source)
        x = col * 740
        txt(draw, x + 25, 12, name, 27, bold=True)
        with Image.open(source) as im:
            rgb = im.convert("RGBA")
            sheet.paste(rgb, (x, 57), rgb.getchannel("A"))
    destination = OUT / STREET_IMAGE
    sheet.save(destination, optimize=True)
    data.update(file=destination.name, sha256=sha(destination))
    return data


def index():
    parts = []
    batches = {}
    for group in GROUPS:
        info = verify(group)
        report = json.loads((WORK / group / "qa.json").read_text(encoding="utf-8"))
        if report["pageSha256"] != sha(output(group)) or report["needsFix"]:
            raise ValueError(f"Final visual inspection missing for {group}")
        checksum = sha256(output(group).read_bytes().replace(b"\r\n", b"\n")).hexdigest() if REWORK else sha(output(group))
        batches[group] = dict(file=output(group).name, sha256=checksum)
        names = "、".join(i["name"] for i in info["items"])
        parts.append(f'<a class="entry" href="{output(group).name}"><strong>{group}</strong> {escape(names)}</a>')
    street = street_plate()
    title = "赤铁工坊邦 · 建筑返修"
    evidence = dict(baseline=BASE, groups=batches, street=street)
    roof_section = ""
    if REWORK:
        from task280_roof_review import SHEET, gallery
        roof_section = gallery()
        shot = json.loads((WORK / "roofs" / "shot.json").read_text(encoding="utf8"))
        evidence.update(pageDigest="sha256(lf)", roofs=dict(shot, file=SHEET, sha256=sha(OUT / SHEET)))
    body = (f'<header><h1>{title}</h1><p>41 件建筑与 1 件热态高炉。逐件对照 {BASE} 旧版，全部用同一 37° 机位与光照检查。'
            '停炉态不在本轮改动中。</p></header><section><h2>同一条街，两个国家</h2>'
            '<p>兵营、铁匠铺、军械库和城堡按相同的世界坐标摆放；两个街区共用蓝方、地面、镜头和光照，未单独缩放。</p>'
            f'<a href="{STREET_IMAGE}"><img class="street" src="{STREET_IMAGE}" width="1480" height="595" '
            f'alt="赤铁和圣盾同职能、同尺度建筑街景并排"></a></section>{roof_section}<section class="directory"><h2>逐件对照</h2>'
            + "".join(parts) + '</section><p class="method">阵营占比是在原始无损蓝红图中，取两者 alpha ≥ 192 的像素作分母；'
            '红增、蓝减均 ≥ 10 的像素计入分子。验收范围 1.5%–4%。炉口另以原生 24 px 测量 R/G。</p>' + script(evidence))
    (OUT / INDEX).write_text(page(title, body), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("groups", nargs="*")
    parser.add_argument("--accept", action="store_true")
    parser.add_argument("--index", action="store_true")
    args = parser.parse_args()
    if not args.groups and not args.index:
        parser.error("Select a batch or --index")
    for group in args.groups:
        if args.accept:
            accept(group)
        else:
            publish(group)
    if args.index:
        index()
