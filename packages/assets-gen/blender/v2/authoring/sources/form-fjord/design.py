"""Vector cut patterns: raised collars, offset wrist seats, and hand-edged seals."""

from math import sin


def draw(k, s, i):
    _, title, _rig, hood, ground, details, grip = s
    ink, sea, blue, pale, white = "#233039", "#193f4b", "#306188", "#a4bcc0", "#f4eacd"
    rust, tan, pitch, fur, amber = "#944634", "#87583d", "#453131", "#9a8970", "#d1a55e"
    skin = "#cc9070"
    cloth = {
        "quilt": sea,
        "hide": tan,
        "cream": white,
        "clay": rust,
        "green": "#426758",
        "mail": "#4b5454",
    }[ground]
    hero = k in ("Ulf", "Skald")
    b = [
        """<svg xmlns="http://www.w3.org/2000/svg" width="970" height="1080" viewBox="0 0 970 1080">
    <rect width="970" height="1080" fill="#efebde"/><path fill="#dddacc" d="M32 941V251L332 153 632 251V941Z"/>
    <g stroke="#233039" stroke-width="2" stroke-linejoin="round" stroke-linecap="round">"""
    ]

    def P(d, f="none", e=ink, w=2):
        b.append(f'<path d="{d}" fill="{f}" stroke="{e}" stroke-width="{w}"/>')

    def C(x, y, r, c, e=ink, w=2):
        b.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" stroke="{e}" stroke-width="{w}"/>')

    def T(x, y, t, n=18, c=ink):
        b.append(
            f'<text x="{x}" y="{y}" stroke="none" font-family="Microsoft YaHei,sans-serif" font-size="{n}" fill="{c}">{t}</text>'
        )

    def G(t):
        b.append('<g transform="' + t + '">')

    def E():
        b.append("</g>")

    def ring(x, y, f=amber):
        C(x, y, 19, pitch)
        C(x, y, 15, f)
        C(x, y, 8, sea)
        P(f"M{x - 9} {y - 9}l18 18", e=white, w=3)

    def braid(d):
        P(d, e=pitch, w=13)
        P(d, e=amber, w=7)
        b.append(f'<path d="{d}" fill="none" stroke="{tan}" stroke-width="9" stroke-dasharray="3 6"/>')

    T(36, 52, "霜 狼 公 国   /   船 团 旗 下", 19, sea)
    T(34, 109, title, 43)
    T(670, 100, f"{i + 1:02}    /    " + k.upper(), 31, sea)
    P("M34 136H936M652 159V941M34 964H936", e=fur, w=1)
    T(36, 1014, details, 24)
    T(36, 1048, "FJORD    /    霜狼军备纹样册     ·     形制  II", 15, sea)
    T(678, 228, "01     穿戴", 18, rust)
    T(678, 591, "02     器物", 18, rust)
    T(672, 887, grip, 17)
    for j, c in enumerate([ink, pitch, cloth, blue, amber, white]):
        C(684 + j * 43, 922, 14, c)

    # Foot wraps and short hem. No sabatons or eye-line antlers.
    def figure():
        C(317, 315, 46, pitch)
        P(
            "M245 541L215 738 236 863 283 856 295 758 329 645 364 756 368 856 418 866 435 747 411 542Z",
            ink,
        )
        for x, f in [(214, 1), (435, -1)]:
            G(f"translate({x} 745) scale({f} 1)")
            P("M2 0L82 4 72 138 76 165 0 165Q-38 164 -20 143L14 123Z", pitch)
            P("M7 18L78 41 14 68 72 94 22 116M77 10L10 40 76 67 17 96 72 118", e=fur, w=7)
            P("M-4 -5H86V13H2Z", fur)
            P("M-16 159H74", e=amber, w=3)
            E()
        if k in ("Jarl", "Rune", "Gull", "Skald"):
            P(
                "M220 348Q236 554 150 818L265 848 389 799 517 839Q448 611 439 344Z",
                blue if k != "Rune" else pitch,
            )
        hem = 810 if k in ("Jarl", "Rune") else 626 if hero else 665
        P(
            f"M230 362L204 519 179 {hem} 306 {hem + 11} 324 {hem - 60} 344 {hem + 9} 460 {hem - 5} 422 500 435 354Z",
            cloth,
        )
        P(f"M183 {hem - 16}L303 {hem - 6} 324 {hem - 80} 349 {hem - 8} 453 {hem - 22}", e=amber, w=5)
        if k in ("Tar", "Adze", "Keel", "Gull"):
            P("M247 483L208 624 322 654 378 509Z", tan if k != "Tar" else pitch)
            P("M247 557L315 572 303 616 235 600Z", pitch)
            C(274, 582, 6, amber)
        for x, f in [(240, 1), (412, -1)]:
            G(f"translate({x} 0) scale({f} 1)")
            P(
                "M40 333Q-62 311 -76 494L-60 592 -13 596 -7 492 48 381Z",
                rust if k in ("Skald", "Adze") else blue,
            )
            P("M-82 489L-4 475 -14 575 -65 583Z", tan)
            P("M-76 502L-12 490M-65 571L-18 563", e=amber, w=6)
            P("M-57 579L-22 575 -20 619 -42 635 -61 623Z", pitch)
            E()
        P("M197 367L245 313 356 305 447 346 398 554 242 549Z", cloth)
        if ground in ("mail", "quilt"):
            for j in range(9):
                y = 376 + j * 17
                P(f"M{215 + 4 * j} {y}l{209 - j * 7} 3", e=fur, w=3)
                for n in range(7):
                    x = 253 + n * 23 + 8 * (j % 2)
                    P(f"M{x} {y}l9 11 -9 5", e=pale, w=1)
        P("M222 377L389 546M380 369L245 553", e=blue if ground == "mail" else pitch, w=21)
        ring(299, 460)
        P("M226 531Q317 547 411 524L416 559Q315 576 226 565Z", pitch)
        ring(344, 549)
        x = 397 if k == "Ulf" else 230
        ring(x, 383)

    def head():
        wool = white if k in ("Skald", "Jarl", "Gull", "Pine") else fur
        # Windward fur follows a detached arc; uneven lengths show nap.
        points = []
        for j in range(37):
            a = (j - 18) / 18
            y = 401 - 35 * abs(a) + 9 * sin(23 * a) + 7 * sin(81 * a)
            if k == "Ulf":
                y -= 42 * a
            if k == "Skald":
                y += 17
            points.append(f"{317 + (162 if hero else 144) * a:.0f} {y:.0f}")
        P("M174 354Q194 303 296 303L358 302Q461 323 459 365L" + " ".join(points[::-1]) + "Z", wool)
        for j in range(7):
            P(f"M{245 + 28 * j} 346l{-19 + 5 * j} 32", e=tan if wool == fur else fur, w=2)
        if k == "Ulf":
            P("M301 313L393 329 474 334 494 395 420 409Z", tan)
        if k == "Skald":
            P("M147 397L167 335 242 318 212 391Z", blue)
        ring(378, 366)
        P("M274 248Q273 209 320 207Q365 212 363 263L351 315 317 338 283 312Z", skin)
        P("M284 271L305 274M331 274L351 271M316 277L311 291L323 291", e=pitch, w=4)
        C(298, 279, 3, ink)
        C(339, 279, 3, ink)
        if k not in ("Pine", "Gull"):
            P(
                "M278 279L292 301Q318 290 347 301L359 282 350 335 319 358 282 328Z",
                rust if k in ("Ulf", "Keel") else tan,
            )
            braid("M314 316L316 357 309 375")
        if hood in ("wolf", "bare", "band", "linen", "fold", "dock", "wrap", "hood"):
            col = (
                rust
                if k == "Ulf"
                else white
                if k == "Gull"
                else blue
                if k in ("Pine", "Spray")
                else pitch
            )
            P("M267 282Q252 187 319 201Q386 185 370 283L344 245 297 255 280 241Z", col)
            if hood not in ("bare", "wolf"):
                P("M262 239L368 226 372 246 265 260Z", fur)
            if k in ("Pine", "Gull", "Ulf"):
                braid("M278 255Q250 298 256 335L238 361")
            if hood == "wolf":
                for j in range(5):
                    P(f"M{277 + 17 * j} 250l20 -42", e=tan, w=7)
            if hood == "wrap":
                P("M274 294L362 287 347 341 284 340Z", ink)
            if hood == "hood":
                P(
                    "M235 323L249 230 308 178 389 235 405 344 363 292 362 231 298 221 268 251 270 300Z",
                    sea,
                )
        elif hood == "crown":
            P("M266 255L248 198 294 225 321 180 347 219 390 194 369 257Z", amber)
            ring(320, 240)
        else:
            P("M258 262Q269 201 317 198Q374 200 381 263Z", ink)
            P("M313 196H325L333 253H308Z", pale)
            if hood == "crest":
                P("M301 204L310 168 326 162 337 199Z", rust)
            w = 97 if hood == "rim" else 63
            P(
                f"M{317 - w} 252q{w} -18 {2 * w} 0v14q-{w} -18 {-2 * w} 0Z",
                amber if k == "Skald" else pale,
            )
            if hood in ("nasal", "mask", "gilt"):
                P("M310 254L324 254 328 308 311 306Z", pale)
            if hood in ("mask", "gilt"):
                P("M258 261L272 289 302 293 317 282 341 292 363 289 381 261", e=amber, w=9)

    figure()
    head()
    G("translate(551 156) scale(.78)")
    head()
    E()
    from tokens_fjord import mark

    mark(k, P, C, G, E)
    b.append("</g></svg>")
    return "".join(b)
