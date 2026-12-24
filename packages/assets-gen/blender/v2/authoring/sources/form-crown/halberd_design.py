"""Concept plate: python halberd_design.py <output>."""

import sys
from pathlib import Path


def design():
    pieces = [
        """<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="960" viewBox="0 0 1160 960">
    <defs><linearGradient id="plate">
    <stop stop-color="#3e404e"/><stop offset=".22" stop-color="#ebe6d6"/><stop offset=".44" stop-color="#9da8b6"/>
    <stop offset=".56" stop-color="#61657a"/><stop offset=".8" stop-color="#e8e0ce"/><stop offset="1" stop-color="#464964"/></linearGradient>
    <linearGradient id="wool"><stop stop-color="#18223c"/><stop offset=".22" stop-color="#375589"/>
    <stop offset=".43" stop-color="#10234a"/><stop offset=".64" stop-color="#476399"/><stop offset="1" stop-color="#091531"/></linearGradient>
    </defs>
    <rect width="1160" height="960" fill="#f4f0e7"/>
    <path d="M49 100H1110M49 886H1110M620 126V850" stroke="#ad9463" fill="none"/>
    <g fill="#132340" font-family="SimSun,serif"><text x="50" y="71" font-size="36" letter-spacing="5">圣盾王国　·　重戟禁卫</text>
    <text x="866" y="69" font-size="19" letter-spacing="3" fill="#9b6536">CROWN　 /　 01</text>
    <text x="51" y="926" font-size="19">造型设计　/　正面与分件构想</text><text x="916" y="926" font-size="17" letter-spacing="2">HALBERDIER</text></g>
    <ellipse cx="353" cy="838" rx="208" ry="10" fill="#dacfb7"/>
    <g stroke="#282535" stroke-width="1.7" stroke-linejoin="round">
    <g id="blade">
    <path d="M146 126L138 234H153Z M142 209Q77 208 115 151Q18 216 113 286Q80 224 143 226L161 222L199 231L180 214L158 210Z" fill="url(#plate)"/>
    <path d="M103 168Q43 217 102 267L90 239L132 221V215L91 201Z" fill="#2b3652" stroke="#be893c" stroke-width="3"/>
    <path d="M90 206L80 225L100 220Z" fill="#e0ad56"/><rect x="139" y="204" width="14" height="47" fill="url(#plate)"/>
    <path d="M135 209H156M135 228H156M135 246H156" stroke="#cd9643" stroke-width="6"/></g>
    <path d="M146 249V835" stroke="#41281f" stroke-width="12"/>
    <path d="M143 249V830" stroke="#9e633a" stroke-width="3"/>
    <path d="M146 263V286M146 440V527M146 803V838" stroke="#23283b" stroke-width="14"/>
    <path d="M137 275H155M137 439H155M137 528H155M137 803H155M137 830H155" stroke="#c9974f" stroke-width="5"/>
    <g id="armor" transform="translate(362 0)">
    <path d="M-9 294Q-3 222 45 236Q93 240 103 289Q65 268 67 288Q33 252 13 295" fill="url(#wool)"/>
    <path d="M-38 328Q-32 278 0 270Q32 275 38 328L53 364H-53Z" fill="url(#plate)"/>
    <path d="M-38 327L0 312L38 327L15 357H-16Z" fill="#261c22"/>
    <path d="M-34 340L0 331L34 340V367L67 390L0 415L-67 390L-34 367Z" fill="url(#plate)" stroke="#b68137" stroke-width="4"/>
    <path d="M0 270V313M-38 324L0 306L38 324M0 336V410" stroke="#c38c36" stroke-width="6" fill="none"/>
    <path d="M-85 374L-56 501H56L85 374L0 413Z" fill="url(#plate)"/>
    <path d="M-44 398L0 410L44 398L30 503H-30Z" fill="url(#wool)" stroke="#c99949" stroke-width="3"/>
    <path d="M-68 509L-95 662L-9 680L0 572L9 680L95 662L68 509Z" fill="url(#wool)" stroke="#c49347" stroke-width="6"/>"""
    ]
    for sign in [-1, 1]:
        pieces.append(f'<g transform="scale({sign} 1)">')
        for k in range(3):
            pieces.append(
                f'<path d="M17 {521 + 18 * k}L80 {510 + 18 * k}L96 {538 + 18 * k}L22 {560 + 18 * k}Z" fill="url(#plate)" stroke="#b67b33" stroke-width="3"/>'
            )
        for k in reversed(range(3)):
            pieces.append(
                f'<path transform="translate(0 {k * 16})" d="M61 406L79 362Q135 363 140 420L108 432Z" fill="url(#plate)" stroke="#bd8934" stroke-width="4"/>'
            )
        pieces.append("""<path d="M24 675L42 795L78 791L84 677Z M21 693Q48 659 84 683L100 716L56 731L25 715Z M43 787L34 827L37 838H106L99 813L76 790Z" fill="url(#plate)" stroke="#9d6a38" stroke-width="3"/>
        <path d="M14 661L29 603L47 620L70 597L81 649L46 638Z" fill="none" stroke="#d4ac5e" stroke-width="2"/></g>""")
    pieces.append("""<rect x="-69" y="494" width="138" height="22" fill="#4c2d22"/>
    <path d="M-9 417H9L5 437L27 433V455L5 451L10 477H-10L-5 451L-27 455V433L-5 437Z" fill="#fbf2d9"/>
    <path d="M-13 492H13V517H-13Z" stroke="#d1a357" stroke-width="5" fill="none"/>
    <path d="M-135 460L-109 476L-142 514L-198 505V464L-152 478Z M111 458L135 451L153 550L114 561Z" fill="url(#plate)"/>
    <path d="M-232 468L-207 461L-195 466L-197 504L-225 508L-235 497Z M118 558L150 552L158 592L139 613L137 584L121 588Z" fill="#9c6c36"/>
    <path d="M-230 476H-200M-230 487H-200M-230 498H-200" stroke="#623820" stroke-width="3"/>
    </g>
    <use href="#blade" transform="translate(593 -81) scale(1.52)"/></g>
    <g fill="#1d3459" font-family="SimSun,serif"><text x="915" y="204" font-size="26">月牙重戟</text>
    <text x="915" y="249" font-size="18">银锋 · 金线嵌槽</text><text x="915" y="283" font-size="18">黑钢倒钩 · 胡桃木柄</text>
    <text x="665" y="441" font-size="25">01　缨盔与立领</text><text x="665" y="480" font-size="19">马鬃蓝缨后掠，面甲只露眼眶。</text>
    <text x="665" y="547" font-size="25">02　扇骨胸甲</text><text x="665" y="586" font-size="19">扇形压棱分出亮暗，正中白十字蓝绶带。</text>
    <text x="665" y="655" font-size="25">03　裙甲与护胫</text><text x="665" y="694" font-size="19">三层浮动甲片，开衩长袍，护膝外翻。</text></g>""")
    for i, c in enumerate(("#1a3059", "#d4ad62", "#dadde2", "#ebe3c9", "#333441", "#592f21")):
        pieces.append(f'<rect x="{666 + 70 * i}" y="758" width="60" height="60" fill="{c}"/>')
    return "".join(pieces) + "</svg>"


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(design(), encoding="utf8")
