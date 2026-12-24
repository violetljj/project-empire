"""Cut sheet for the Son of Heaven, before fitting to the Form II master."""

import os
from pathlib import Path

svg = """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1550" height="1040" viewBox="0 0 1550 1040">
<defs>
<path id="star" d="M0-53 9-19 26-26 19-9 53 0 19 9 26 26 9 19 0 53 -9 19 -26 26 -19 9 -53 0 -19-9 -26-26 -9-19Z" fill="#e8bd72"/>
<g id="mount" fill="none" stroke="#dbb473" stroke-width="4">
<path d="M-68 23L-40-10L-25 2L0-37L27 2L42-11L68 23M-24 21L0-15L25 21"/>
<path d="M-68 30q17-14 34 0t34 0t34 0t34 0M-68 40q17-14 34 0t34 0t34 0t34 0"/></g>
<g id="bi"><circle r="66" stroke="#b18e4b" stroke-width="4" fill="#213e3c"/>
<circle r="47" fill="none" stroke="#95cdad" stroke-width="31"/>
<circle r="29" stroke="#caa568" stroke-width="5"/><use xlink:href="#star" transform="scale(.47)"/></g>
<g id="wing"><path d="M0 271L126 287Q170 293 191 454L170 620 73 566 54 405Z" fill="#224966"/>
<path d="M11 268 Q168 275 169 352 L93 329 64 365 0 355" fill="#191d26" stroke="#d9ad5f" stroke-width="6"/>
<path d="M116 358 Q183 437 149 541L112 515 95 441" fill="#1b354d"/>
<path d="M153 502L198 526 175 650 96 607Z" fill="#d2a07d"/>
<path d="M95 464L199 499 182 603 75 558Z" fill="#222931" stroke="#9e3824" stroke-width="13"/>
<path d="M77 544L186 590M88 494L189 531" stroke="#d5ab5e" stroke-width="4"/></g>
<g id="beads" stroke="#f5da9c"><path stroke-width="2" d="M0 0V67"/><path d="M0 3V67" stroke-width="8" stroke-dasharray="5 6"/><circle cy="68" r="6" fill="#91bea8"/></g>
</defs>
<rect width="1550" height="1040" fill="#f0e8d5"/>
<g stroke="#a9926f" opacity=".6"><path d="M50 70H1500M50 971H1500M750 90V953"/><path d="M58 284H727M58 512H727M58 911H727" stroke-dasharray="8 6"/></g>
<g transform="translate(420 -9)" fill="#171c22">
<path d="M-100 773H100V887L125 920H42L29 800H-29L-42 920H-125L-100 887Z"/>
<path d="M-74 478L-157 810Q0 861 157 810L78 478Z" fill="#92311d" stroke="#c99450" stroke-width="7"/>
<path d="M-57 487L-96 827 -67 827 -31 493M29 488L51 834 81 825 47 485" fill="#711f1b"/>
<path d="M-78 479L-133 729 137 729 78 479Z" fill="#22506d" stroke="#d4ac68" stroke-width="6"/>
<use xlink:href="#wing"/><use xlink:href="#wing" transform="scale(-1 1)"/>
<path d="M-83 491L-103 312 0 267 103 312 83 491Z" fill="#222831"/>
<path d="M-58 490L-67 764 0 781 67 764 58 490" stroke="#ad442a" stroke-width="9"/>
<use xlink:href="#mount" transform="translate(0 698) scale(.88)"/>
<use xlink:href="#star" transform="translate(0 594) scale(.65)"/>
<circle cy="408" r="61" stroke="#d4ab64" fill="#a63822" stroke-width="6"/><use xlink:href="#star" y="408"/>
<path d="M-93 494H93" stroke="#cea55d" stroke-width="34"/><path d="M-84 494H84" stroke="#91c9af" stroke-width="24" stroke-dasharray="28 7"/>
<path d="M-41 172V244L0 277 41 244V172Z" fill="#bf865f"/>
<path d="M-42 213L0 249 42 213 30 280 0 342 -31 283Z M-6 233L-35 245 -18 230 0 226 18 230 35 245 7 233Z"/>
<path d="M-35 203L-7 207M7 207L35 203" stroke="#171c22" stroke-width="6"/>
<path d="M-49 189H49L41 125H-41Z"/><rect x="-74" y="111" width="148" height="17" stroke="#b18f4a" stroke-width="5"/>
"""
for x in [-68, -51, -34, -17, 0, 17, 34, 51, 68]:
    svg += f'<use xlink:href="#beads" x="{x}" y="126"/>'
svg += """
<path d="M-177 305V870" stroke="#8a3522" stroke-width="18"/>
<path d="M-177 356V432M-177 572V633M-177 842V881" stroke="#cea663" stroke-width="21"/>
<use xlink:href="#bi" transform="translate(-177 316) scale(.8)"/>
<path d="M-208 498L-167 489 -151 508 -161 547 -211 544Z" fill="#583421"/>
</g>
<g font-family="Microsoft YaHei" fill="#292932">
<text x="815" y="196" font-size="68" letter-spacing="10">山河奉璧</text>
<text x="818" y="251" fill="#9a3724" font-size="24" letter-spacing="6">玄曜皇朝  /  君主</text>
<path d="M817 298H1484" stroke="#a08b66"/>
<g font-size="24">
<text x="819" y="369">玄漆平冕   ·   前低后高</text><text x="819" y="416">珠旒截于眉上，翼簪垂耳</text>
<text x="819" y="542">青玉承星   ·   以璧为节</text><text x="819" y="589">执节俯身，不作兵刃挥舞</text>
<text x="819" y="713">玄衣纁裳   ·   山海绣蔽膝</text><text x="819" y="760">朱缘哑金，队色入袖与襕</text></g>
<g transform="translate(1345 370) rotate(-7)"><rect x="-61" y="-11" width="122" height="65" fill="#222935"/><rect x="-107" y="-22" width="214" height="15" fill="#181c25" stroke="#be954d" stroke-width="4"/><use xlink:href="#beads" x="-99" y="-6"/><use xlink:href="#beads" x="99" y="-6"/></g>
<use xlink:href="#bi" transform="translate(1345 559) scale(1.1)"/>
<rect x="1244" y="674" width="202" height="121" fill="#1a2029"/><use xlink:href="#mount" transform="translate(1345 735) scale(1.23)"/>
<path d="M818 887H961" stroke="#18212c" stroke-width="45"/><path d="M977 887H1120" stroke="#ae3923" stroke-width="45"/>
<path d="M1136 887H1279" stroke="#cb9e4e" stroke-width="45"/><path d="M1295 887H1438" stroke="#21516b" stroke-width="45"/>
<text x="51" y="1012" letter-spacing="6" font-size="19">JADE    /    DI      •      THE MOUNTAIN AND THE SEA</text>
</g></svg>"""
out = Path(os.environ.get("EMPIRE_ATELIER", "F:/Atelier")) / "Jade"
(out / "DiDesign.svg").write_text(svg, encoding="utf8")
