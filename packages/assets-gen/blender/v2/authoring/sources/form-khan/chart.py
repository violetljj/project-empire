"""Draw the original garment pattern cards before fitting them to the stage rigs."""

from tribes import catalog, concepts


def draw(key, r, idx):
    hat = r.cap in ("铁盔", "钵盔", "高缨")
    height = int(540 - (r.length - 0.5) * 300)
    flare = 102 - int(90 * (r.length - 0.5))
    c = "#c9aa71" if r.cap == "金顶" else "#344755" if hat else "#bb9564"
    hem = (
        "#ac542d"
        if key in ("Pioneer", "Min", "Petard")
        else "#e1ccb0"
        if key in ("Chan", "Order")
        else "#236979"
    )
    p = 82 if r.cap in ("羊皮", "钵盔") else 115
    tip = 159 - p
    tool = {
        "Gong": '<path d="M-140 174q-54 53-45 109t-10 103q-17 50 55 209" stroke-width="10" stroke="#875727" fill="none"/><path d="M-140 174v421"/>',
        "Min": '<path d="M-160 440l31-134-17-73q80 18 70 73l-34-33-8 31z" fill="#657688"/>',
        "Dun": '<path d="M-171 255q80-32 146 0l-11 134-68 66-65-69z" fill="#6d3824"/><path d="M-101 259l55 68-55 82-54-82Z" fill="#d0af74"/>',
        "Nu": '<path d="M-174 520l43-331 15 6-35 334Z" fill="#833f26"/><path d="M-239 331q81-83 185 6" fill="none" stroke="#663618" stroke-width="11"/><path d="M-239 331l71 103 114-97" fill="none"/>',
        "Petard": '<path d="M-169 277q38-32 79 0v142q-40 23-79 0Z" fill="#7c4123"/><path d="M-169 296h79m0 105h-79" stroke-width="12" stroke="#c4a167"/>',
        "Pioneer": '<path d="M-145 521l12-331" stroke-width="11"/><path d="M-223 225l131-33 50 47-93-21-76 45Z" fill="#556571"/>',
        "Chan": '<circle cx="-149" cy="175" r="39" fill="none" stroke="#c18c34" stroke-width="8"/><path d="M-149 210v426" stroke-width="9"/>',
        "Di": '<path d="M-149 250v260" stroke-width="11"/><circle cx="-149" cy="206" r="39" fill="#cfad53"/><circle cx="-149" cy="206" r="20" fill="#3d7777"/>',
    }.get(
        key,
        '<path d="M-149 109v551" stroke="#714329" stroke-width="9"/><path d="M-148 16l-11 63 11 39 10-39Z" fill="#8c9ea0"/>',
    )
    if key in ("HeraldPike", "Order"):
        tool += '<path d="M-210 81h128l-14 212-48-27-52 27z" fill="#236979"/><path d="M-146 104l43 70-43 70-43-70z" fill="#dfcd9e"/>'
    if key == "Ji":
        tool += '<path d="M-151 122l-32-46q-42 72 13 117zM-144 122l32-46q42 72-13 117z" fill="#99a4a6"/>'
    breast = ""
    for j in range(r.armour):
        for i in range(9):
            x = -67 + 15 * i
            y = 299 - j * 22
            breast += f'<path d="M{x} {y}h13v20l-6 4-7-4z" fill="{["#874028", "#5f311e", "#35414a", "#405462"][j]}" stroke-width="1"/><circle cx="{x + 6}" cy="{y + 5}" r="2" fill="#ffcf8c" stroke="none"/>'
    tuft = (
        '<path d="M0 57Q-25 9 0 6q23 7 0 51" fill="#a04729"/>'
        if r.cap in ("金顶", "高缨", "祭冠")
        else ""
    )
    pair = ["#184458", "#c39653", "#663824", "#e0cbac", "#338d95"]
    swatches = "".join(
        f'<rect x="{654 + i * 64}" y="475" width="54" height="56" fill="{v}"/>'
        for i, v in enumerate(pair)
    )
    b = int(161 + r.beard * 335)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1030" height="780" viewBox="0 0 1030 780">
    <rect width="1030" height="780" fill="#f3ede2"/>
    <path d="M35 60h960M35 723h960" stroke="#b09974"/>
    <g font-family="Microsoft YaHei, sans-serif" fill="#163442">
    <text x="40" y="42" font-size="17" letter-spacing="4">苍穹汗国　/　漠北诸卫</text><text x="948" y="42" font-size="18">{idx:02d}</text>
    <text x="648" y="177" font-size="44" font-weight="bold">{r.cn}</text>
    <text x="652" y="212" font-size="14">{r.part.upper().replace("_", " ")}</text>
    <text x="652" y="291" font-size="23">{r.cap}　/　右衽袍</text>
    <text x="652" y="336" font-size="17">{r.note.replace("；", '</text><text x="652" y="366" font-size="17">')}</text>
    <text x="652" y="458" font-size="14" letter-spacing="3">织染与金工</text>{swatches}
    <text x="652" y="580" font-size="15">草场　·　礼铜　·　栗革　·　白毡　·　绿松石</text>
    <text x="40" y="754" font-size="15" letter-spacing="2">KHANATE     /     FIGURE STUDY     {idx:02d}</text>
    <text x="650" y="754" font-size="12">{r.asset}</text></g>
    <g transform="translate(344,54) scale(.95)" stroke="#3e3029" stroke-width="2.2" stroke-linejoin="round">
    <ellipse cx="0" cy="655" rx="159" ry="9" fill="#dacdb8" stroke="none"/>
    <path d="M-77 199q-40 4-44 59l-7 104 42 6 39-132 90 5 56 138 35-7-29-141-32-31z" fill="{hem}"/>
    <path d="M-126 363l-3 36 26 9 11-41M101 372l10 40 27-2-4-45" fill="#bc7754"/>
    <path d="M-81 369l10 185 58 1 15-150 13 150h59l4-186z" fill="#54493b"/>
    <path d="M-73 522h64l-9 112v22h-77l5-17 25-20zM10 522h62l-1 96 30 24v14H19z" fill="#673922"/>
    <path d="M-74 532h65m20 1h60" stroke="#c99758" stroke-width="8"/>
    <path d="M-29 177l-55 27 22 129 -{flare - 62} {height - 333}Q-10 {height + 16} {flare} {height}L62 333l22-129-55-27z" fill="{hem}"/>
    <path d="M-31 180L59 272M34 182l-25 37" stroke="#cfb078" stroke-width="13"/>{breast}
    <path d="M-67 326h135v21H-67z" fill="#623220"/><path d="M-21 338l22-15 22 15-22 15z" fill="#c49955"/>
    <path d="M44 349l18 {height - 352}M-{flare - 4} {height - 10}q{flare} 16 {2 * flare - 8} 0" fill="none" stroke="#cfac76" stroke-width="8"/>
    <path d="M-29 177l-5-64 68 1-8 62-24 12Z" fill="#c48d61"/>
    <path d="M-31 142l12 27 21 4 24-12 5-19-8 35-22 {max(6, b - 170)}-27 -{max(8, b - 172)}z" fill="#452c21" opacity="{int(r.beard > 0)}"/>
    <path d="M-44 113L0 {tip} 44 113z" fill="{c}"/><path d="M-46 95q41 20 92 0l-4 26-41 7-42-7z" fill="#dfcaab"/>
    <path d="M-12 112l12-11 12 11-12 12z" fill="#36a49a"/>{tuft}
    <path d="M-22 137l14 2m16 0 13-2" stroke-width="4"/>{tool}
    </g></svg>"""


if __name__ == "__main__":
    for i, (key, row) in enumerate(catalog.items(), 1):
        (concepts / (key + "Design.svg")).write_text(draw(key, row, i), encoding="utf8")
