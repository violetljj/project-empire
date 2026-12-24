"""Original profile, relief motif and material cards, in the order of production."""

from ordos import COATS, DESIGN, HERD


def card(n, unit):
    ink, felt, brass, leather, jade, field = (
        "#202c39",
        "#efe2c3",
        "#d8a65b",
        "#743621",
        "#08797a",
        "#265583",
    )
    accent = [jade, felt, leather, "#95402e", jade, "#aa4124", ink, felt, brass, jade][
        n
    ]
    coat = "#" + COATS[unit.mount]
    armor = (felt, leather, "#465b5f", ink)[unit.grade]
    f = [
        f"""<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="736" viewBox="0 0 1024 736">
<defs><linearGradient id="coat" x2="0.3" y2="1"><stop stop-color="{coat}"/>
<stop offset="1" stop-color="#1d2229" stop-opacity=".64"/></linearGradient></defs>
<rect width="1024" height="736" fill="#f4efe2"/><g font-family="Microsoft YaHei, sans-serif" fill="{ink}">
<text x="44" y="61" font-size="28" font-weight="bold">苍穹汗国　/　{unit.title}</text>
<text x="978" y="59" font-size="18" letter-spacing="4" text-anchor="end">ORDOS　{n + 1:02d} / 10</text>
<path d="M44 84H980M44 639H980M694 114V608" stroke="#c2b395"/>
<ellipse cx="357" cy="598" rx="246" ry="14" opacity=".1"/>
<g stroke="{ink}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">"""
    ]

    def p(d, c="none", line=ink, w=2):
        f.append(f'<path d="{d}" fill="{c}" stroke="{line}" stroke-width="{w}"/>')

    def spot(x, y, r, c):
        f.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" stroke-width="1"/>')

    def diamond(x, y, r):
        p(f"M{x} {y - r}l{r} {r}-{r} {r}-{r}-{r}Z", jade, brass, 3)
        for s in (-1, 1):
            p(
                f"M{x} {y + 6}q{s * 24}-17 {s * 38}-9q{s * 10} 12 {-s * 2} 10l{-s * 2}-4",
                "none",
                brass,
                3,
            )
        spot(x, y - 4, 4, felt)

    camel = unit.mount == "camel"
    for x, y, k in [(256, 394, 1), (462, 395, -1), (302, 410, 1), (515, 402, -1)]:
        z = -k * 14
        p(
            f"M{x} {y}q-10 40 {z} 80l{-z} 86-11 19-9 14h32l6-16-1-16-2-72q-1-11 13-40l8-45Z",
            coat,
        )
        p(f"M{x - 12} {y + 178}l-14 17q-3 5 3 5h33l4-22z", ink)
    p(
        "M520 344Q579 332 587 410T604 537Q549 527 552 445T520 344",
        coat if camel else ink,
    )
    if camel:
        skin = "M269 341Q304 201 347 332L429 336Q477 213 510 339Q551 350 548 397C548 493 388 434 293 445Q225 441 199 377C162 377 142 332 133 269L81 248Q55 233 70 214L122 207L120 187L137 201Q159 196 162 234C175 305 203 310 269 341Z"
        p("M131 227Q163 291 232 344", "none", brass, 12)
        spot(125, 221, 5, ink)
    else:
        skin = "M149 228Q229 246 282 325C347 346 372 343 475 331Q565 316 550 417C536 469 469 444 431 432Q370 450 316 445Q219 472 205 380L186 305L135 351Q117 377 93 348L81 335L128 246L121 209L143 232L158 206Z"
        p("M136 229Q224 194 300 336Q268 342 235 299Q172 241 136 229", ink)
    p(skin, coat)
    p(skin, "url(#coat)", "none")
    if not camel:
        p("M104 301L146 322M131 242L186 286L136 349M145 241L157 304", "none", brass, 4)
        spot(139, 268, 5, ink)
        p("M122 348Q203 390 318 297", "none", leather, 4)
    else:
        spot(123, 220, 4, ink)
        p("M95 212L84 249Q142 351 320 295", "none", leather, 4)
    p("M306 323L469 317L521 411L493 436L326 429L305 396Z", field, brass, 5)
    if unit.grade > 1:
        p("M210 306L294 339L296 459L222 450L190 362Z", ink, brass, 3)
        for i in range(5):
            p(f"M211 {342 + 18 * i}q41 26 84 13", "none", brass)
        diamond(254, 388, 22)
    diamond(452, 390, 28)
    p("M326 324Q388 354 434 312L432 352Q387 377 335 349Z", leather)
    p("M370 313Q334 313 317 369L355 441L334 448L334 462H382L367 378L418 343Z", ink)
    p("M324 387L340 437L316 445Q314 459 328 458L384 455L367 380Z", leather, brass, 3)
    p(
        "M349 212L394 208Q423 244 408 286L437 352L379 371L312 353Q313 328 344 291Z",
        armor,
    )
    p("M346 212Q402 280 413 271L411 247L366 206Z", jade, brass, 3)
    p("M337 288L409 287L415 304L331 302Z", leather, brass)
    if unit.grade > 0:
        for j in range(unit.grade + 1):
            p(
                f"M{332 - j * 3} {308 + j * 11}L{414 + j * 4} {306 + j * 11}",
                "none",
                brass,
            )
    if unit.tool == "bow":
        p("M400 337L432 235L459 243L432 355Z", leather, brass)
        for j in range(5):
            p(f"M{431 + 6 * j} 243L{434 + 10 * j} {186 + 6 * j}", "none", ink, 4)
        p(
            "M236 155Q218 157 231 195Q241 213 217 258Q208 281 223 326Q240 357 224 384",
            "none",
            brass,
            8,
        )
        p(
            "M236 155L336 249L224 384M368 250L132 250L148 244L148 256L132 250",
            "none",
            ink,
            2,
        )
    if unit.tool in ("spear", "banner"):
        p("M221 101L238 492", "none", leather, 8)
        p("M221 92L211 133L223 147L231 133Z", "#b6bab5")
        if unit.tool == "banner":
            p("M223 135Q280 100 429 119L388 140L425 161L224 183Z", field, brass, 4)
            diamond(287, 148, 20)
    if unit.tool == "sabre":
        p("M248 284Q191 186 202 124Q181 198 238 292Z", "#c1cdd0")
        p("M220 293L259 274M237 279L267 328", "none", brass, 6)
    if unit.tool == "gun":
        p("M303 265L193 252L187 270L269 279L269 296L324 285Z", leather, brass, 3)
        p("M236 254L119 239", "none", ink, 8)
    p("M367 228Q346 226 340 264L290 283L302 306L378 281L393 243Z", field, brass, 3)
    p("M309 276L252 272L238 287L241 303L317 305Z", leather, brass, 4)
    p("M345 178L337 197L345 200L349 216L369 215L375 224L396 214L398 173Z", "#b97b55")
    p("M352 190h5M340 184L360 186", "none", ink, 3)
    if unit.helm == "veil":
        p("M338 199L392 196L394 224L351 216Z", felt)
    p("M331 180L353 158L371 136L402 169L402 204L384 211L381 184Z", armor, brass)
    if unit.helm in ("plume", "fur", "cap"):
        p("M365 147Q355 89 462 167Q406 136 368 162", accent)
    if unit.helm in ("felt", "veil", "cap", "fur"):
        p("M323 184L337 161Q392 178 411 159L402 187Q364 180 323 184Z", accent, brass)
    else:
        p("M384 182L403 177L418 228L383 216Z", armor, brass)
    spot(381, 183, 6, brass)
    p("M725 220H946M725 416H946", "none", "#c2b395", 1)
    diamond(805, 322, 62)
    for i, c in enumerate([armor, accent, field, brass, coat]):
        spot(742 + 45 * i, 489, 17, c)
    f.append(f"""</g><text x="726" y="144" font-size="13" letter-spacing="2">01　/　FIELD MARK</text>
<text x="726" y="193" font-size="30">{unit.emblem}　{unit.code.upper()}</text>
<text x="726" y="450" font-size="13" letter-spacing="2">02　/　PLATE TO COAT</text>
<text x="726" y="554" font-size="16">肩甲　面饰　阵色　铜　毛色</text>
<text x="44" y="688" font-size="22">{unit.note}</text>
<text x="979" y="687" text-anchor="end" font-size="12" letter-spacing="2">ORDOS　/　MOUNTED</text></g></svg>""")
    return "".join(f)


if __name__ == "__main__":
    DESIGN.mkdir(exist_ok=True, parents=True)
    for n, u in enumerate(HERD):
        (DESIGN / (u.code + "Design.svg")).write_text(card(n, u), encoding="utf8")
