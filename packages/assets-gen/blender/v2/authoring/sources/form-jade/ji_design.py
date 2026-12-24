"""Paint the twin moons first. Ji helm, shoulder peaks and pierced blades in projection."""

import sys
from pathlib import Path


def design(folder):
    plate = """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1500" height="1020">
<defs>
<linearGradient id="iron"><stop stop-color="#14202b"/><stop offset=".48" stop-color="#52697b"/><stop offset="1" stop-color="#152332"/></linearGradient>
<linearGradient id="brass"><stop stop-color="#985f30"/><stop offset=".37" stop-color="#f1c980"/><stop offset="1" stop-color="#aa6c37"/></linearGradient>
<pattern id="scales" width="16" height="19" patternUnits="userSpaceOnUse"><path d="M0 0H16V16L8 19L0 16Z" fill="url(#iron)" stroke="#131a24"/><circle cx="8" cy="5" r="1.8" fill="#dfa454"/><path d="M3 11L6 15M10 15L13 11" stroke="#d04425" stroke-width="2"/></pattern>
<g id="blade">
<path d="M0 0L27 136L13 166V419H0Z" fill="#e7eff2" stroke="#253244" stroke-width="1.5"/>
<path d="M0 2L17 135L5 162V416H0Z" fill="#526679"/>
<path d="M9 183L96 144L107 166L9 208ZM9 320L99 346L106 330L9 291Z" fill="url(#brass)" stroke="#473320" stroke-width="2"/>
<path d="M55 81Q218 244 55 410Q145 244 55 81Z" fill="#f8f7ea" stroke="#263847" stroke-width="2"/>
<path d="M55 81Q185 244 55 410Q145 244 55 81Z" fill="url(#iron)"/>
<path d="M9 232L32 267L9 297Z" fill="#c4833b"/>
<path d="M0 377H27V415H0" fill="url(#brass)"/><circle cy="396" cx="11" r="6" fill="#a32713"/>
</g>
<g id="head"><path d="M0 405V537" stroke="#672d24" stroke-width="32"/><path d="M0 419Q44 472 66 567L26 551L22 575L-3 553L-30 566L-28 512L-45 542L-16 418Z" fill="#b8341f"/><use xlink:href="#blade"/><use xlink:href="#blade" transform="scale(-1 1)"/></g>
<g id="disc"><circle r="39" fill="url(#iron)" stroke="#e2af5b" stroke-width="5"/><path d="M-13 -32Q-53 0 -13 32Q32 38 34 -4Q8 41 -18 7Q-31 -13 -13 -32Z" fill="url(#brass)"/><circle cx="4" cy="-6" r="11" fill="#ad3921"/></g>
<g id="side">
<path d="M14 631L111 610L88 856L135 873L138 890H18Z" fill="#382622"/>
<path d="M19 719L101 711L90 826L16 843Z" fill="url(#scales)" stroke="#b43921" stroke-width="6"/>
<path d="M2 485L91 491L129 685L39 713L7 692Z" fill="#346482" stroke="#1e3043" stroke-width="4"/>
<path d="M16 492L92 498L125 652L43 684Z" fill="url(#scales)" stroke="#ac3a24" stroke-width="7"/>
<path d="M-3 495H39L61 701L10 724H-3Z" fill="#19587d"/>
<path d="M82 317L126 296L168 449L162 591L121 589L102 461Z" fill="#255f81"/>
<path d="M45 314Q120 270 146 342L165 402L87 417Z" fill="url(#scales)" stroke="#ad3824" stroke-width="6"/>
<path d="M58 308L118 285L160 265L146 310L164 349L103 344Z" fill="url(#iron)" stroke="#e1ac53" stroke-width="4"/>
<path d="M14 245Q41 96 133 206Q77 157 50 224L22 266Z" fill="#a83520"/>
<path d="M14 245Q41 96 133 206" stroke="#47231d" stroke-dasharray="7 5" stroke-width="6" fill="none"/>
</g>
</defs>
<rect width="1500" height="1020" fill="#f0e7d4"/>
<path d="M49 95H1451M49 925H1451M713 130V890" stroke="#9c825a"/>
<circle cx="400" cy="436" r="241" fill="#d4c9b1"/>
<g font-family="Microsoft YaHei, sans-serif" fill="#162838">
<text x="50" y="67" font-size="36" letter-spacing="7">玄曜皇朝　长戟兵</text>
<text x="1191" y="63" font-size="21" letter-spacing="5">JADE　/　JI　 06</text>
<text x="50" y="977" font-size="23" letter-spacing="4">双月　·　雉翎束髻，金钉翼肩，明光双护。立戟以待，架戟拒骑。</text>
<text x="1149" y="236" font-size="40">方天画戟</text>
<text x="1150" y="291" font-size="22">中脊破甲</text><text x="1150" y="334" font-size="22">双月开刃</text>
<text x="1150" y="377" font-size="22">透空铜枝</text><text x="1150" y="420" font-size="22">朱缨垂穗</text>
<text x="1150" y="745" font-size="22">掩心双镜</text><text x="1150" y="788" font-size="22">朱日照弦月</text>
</g>
<g transform="translate(393 0)"><ellipse cy="893" rx="241" ry="10" fill="#b8aa8a"/>
<use xlink:href="#side"/><use xlink:href="#side" transform="scale(-1 1)"/>
<path d="M-94 312L0 285L94 312L75 502H-75Z" fill="url(#scales)" stroke="#212932" stroke-width="3"/>
<use xlink:href="#disc" transform="translate(46 380)"/><use xlink:href="#disc" transform="translate(-46 380) scale(-1 1)"/>
<path d="M-82 463H82V504H-82Z" fill="#4a2d22" stroke="#dca14f" stroke-width="3"/><path d="M0 457L35 483L0 510L-35 483Z" fill="url(#brass)"/>
<path d="M-46 244L-55 328L0 310L55 328L46 244Z" fill="url(#scales)" stroke="#b73724" stroke-width="4"/>
<path d="M-26 245H26L22 292L0 305L-22 292Z" fill="#b78057"/>
<path d="M-22 265L-4 270M22 265L4 270M-17 293L0 285L17 293" stroke="#1b1716" stroke-width="4" fill="none"/>
<ellipse cy="206" rx="22" ry="20" fill="#181617"/><path d="M-35 210H35" stroke="#b8874c" stroke-width="6"/>
<path d="M-54 256Q-37 182 37 228L54 256L0 261Z" fill="url(#iron)" stroke="#d4a555" stroke-width="4"/>
<path d="M0 220L17 242L0 265L-17 242Z" fill="#c19a57"/>
<path d="M107 447L171 427L163 552L118 563Z" fill="url(#iron)" stroke="#c18947" stroke-width="4"/>
<path d="M122 554L163 542L174 590L130 609Z" fill="#4a3020"/>
<path d="M-109 433L-225 411L-240 455L-131 482Z" fill="url(#iron)" stroke="#d8a95e" stroke-width="5"/>
<g transform="translate(-235 119) scale(.30)"><path d="M0 407V2570" stroke="#682e21" stroke-width="38"/><use xlink:href="#head"/></g>
<ellipse cx="-235" cy="437" rx="23" ry="27" fill="#482f22"/></g>
<use xlink:href="#head" transform="translate(928 133) scale(1.28)"/>
<use xlink:href="#disc" transform="translate(1263 598) scale(2.35)"/></svg>"""
    (folder / "JiDesign.svg").write_text(plate, encoding="utf8")


if __name__ == "__main__":
    design(Path(sys.argv[1]))
