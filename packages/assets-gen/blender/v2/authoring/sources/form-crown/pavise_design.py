"""Pavise — concept elevation and construction drawing, in millimetres."""

import sys
from pathlib import Path


def plate():
    art = [
        """<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="960" viewBox="0 0 1160 960">
    <defs>
    <linearGradient id="iron"><stop stop-color="#252637"/><stop offset=".19" stop-color="#747688"/><stop offset=".43" stop-color="#cacdd0"/><stop offset=".5" stop-color="#eff0e3"/><stop offset=".51" stop-color="#636673"/><stop offset=".75" stop-color="#505265"/><stop offset="1" stop-color="#242631"/></linearGradient>
    <linearGradient id="gilt"><stop stop-color="#815534"/><stop offset=".45" stop-color="#edc781"/><stop offset="1" stop-color="#ac712b"/></linearGradient>
    <linearGradient id="cloth"><stop stop-color="#101c40"/><stop offset=".2" stop-color="#344c81"/><stop offset=".36" stop-color="#1a2952"/><stop offset=".85" stop-color="#355584"/><stop offset="1" stop-color="#111d37"/></linearGradient>
    <g id="pavise" stroke-linejoin="round">
    <path d="M-125 5V-425Q-120 -547 0 -585Q120 -547 125 -425V5Z" fill="url(#cloth)" stroke="url(#gilt)" stroke-width="14"/>
    <path d="M-112 -10V-425Q-102 -535 0 -570Q102 -535 112 -425V-10Z" stroke="#c3924b" fill="none"/>
    <path d="M0 -581V0" stroke="url(#gilt)" stroke-width="17"/>
    <path d="M0 -581V0" stroke="#ffdea2" stroke-width="2"/>
    <path d="M-103 -68L0 -125L103 -68V-93L0 -150L-103 -93Z" fill="#d2a55f"/>
    <path d="M-103 -112L0 -169L103 -112" fill="none" stroke="#d2a55f" stroke-width="4"/>
    <g transform="translate(0,-377)"><circle r="74" fill="none" stroke="#d2a55f" stroke-width="5"/>
    <path d="M-37 -95Q0 -85 37 -95Q14 -68 14 -14Q67 -14 96 -37Q86 0 96 37Q65 14 14 14Q14 67 37 95Q0 85 -37 95Q-14 67 -14 14Q-67 14 -96 37Q-86 0 -96 -37Q-67 -14 -14 -14Q-14 -67 -37 -95" stroke="#d6ae68" stroke-width="2" fill="#fff6dc"/>
    <circle r="15" fill="url(#gilt)"/></g>"""
    ]
    for sign in (1, -1):
        for i in range(11):
            art.append(
                f'<circle cx="{125 * sign}" cy="{-i * 42}" r="3.7" fill="#ffe6a9" stroke="#794a26"/>'
            )
    art.append("""</g></defs>
    <rect width="1160" height="960" fill="#f4f0e7"/>
    <path d="M48 101H1110M48 886H1110M622 125V850" stroke="#ad9463" fill="none"/>
    <g font-family="SimSun,serif" fill="#172945">
    <text x="50" y="70" font-size="36" letter-spacing="5">圣盾王国　·　塔盾卫士</text>
    <text x="865" y="68" font-size="19" fill="#9b6536" letter-spacing="3">CROWN　 /　 02</text>
    <text x="50" y="926" font-size="19">造型设计　/　高拱塔盾与棱脊板甲</text>
    <text x="898" y="926" font-size="17" letter-spacing="2">PAVISE  WARDEN</text>
    <ellipse cx="334" cy="836" rx="233" ry="10" fill="#e3d9c6"/>
    <g transform="translate(278,838)" stroke="#222036" stroke-width="2" stroke-linejoin="round">
    <path d="M-103 -559Q0 -600 103 -559L63 -398H-63Z" fill="url(#iron)"/>
    <path d="M-84 -500L0 -540L84 -500M-76 -456L0 -515L76 -456M-69 -425L0 -475L69 -425" fill="none" stroke="#d7ab69" stroke-width="3"/>
    <path d="M-77 -560L-41 -621H41L77 -560L0 -525Z" fill="url(#iron)" stroke="#c49250" stroke-width="3"/>
    <path d="M-49 -620Q-51 -683 0 -713Q51 -685 49 -620L0 -575Z" fill="url(#iron)"/>
    <path d="M-44 -644Q0 -659 44 -644V-632Q0 -650 -44 -632Z" fill="#16151c"/>
    <path d="M0 -713V-652M-47 -646L0 -654L47 -646M-41 -631L0 -640L41 -631" stroke="#d4a55b" fill="none" stroke-width="4"/>
    <path d="M-76 -397L-99 -256H99L76 -397Z" fill="#575255"/>""")
    for sign in (-1, 1):
        art.append(f'<g transform="scale({sign},1)">')
        art.append("""<path d="M18 -263H91L73 -40L97 -12V0H30V-52Z" fill="url(#iron)"/>
        <path d="M23 -216L58 -243L97 -207L60 -171Z M29 -169L59 -143L82 -171M31 -147L59 -121L79 -150" fill="url(#iron)" stroke="#b28044" stroke-width="3"/>
        <path d="M14 -401L78 -405L103 -258L34 -221Z" fill="url(#cloth)" stroke="#d8ac64" stroke-width="5"/>
        <path d="M78 -520L110 -490L138 -407L112 -350L94 -436Z" fill="url(#iron)"/>
        <path d="M104 -420L137 -427L144 -345L109 -339Z" fill="url(#iron)"/>""")
        for i in range(4):
            art.append(
                f'<path transform="translate(0,{-i * 14})" d="M70 -484L73 -523Q140 -527 150 -479L125 -462Z" fill="url(#iron)" stroke="#c9944e" stroke-width="3"/>'
            )
        art.append("</g>")
    art.append("""<path d="M-75 -400L75 -400M-74 -371L72 -405" stroke="#5a3523" stroke-width="18"/>
    <rect x="-14" y="-409" width="28" height="20" stroke="#e1b876" fill="none" stroke-width="4"/>
    <g transform="translate(-125,-364)rotate(21)"><path d="M0 -55V184" stroke="#553122" stroke-width="12"/>
    <path d="M-13 147L-31 182L-10 215H10L31 182L13 147Z" fill="url(#iron)"/>
    <path d="M0 144V214M-14 132H14M-12 102H12M-13 -47H13" stroke="#dfad53" stroke-width="5"/>
    <path d="M-20 -19Q-9 -31 17 -21V21L-20 19Z" fill="url(#iron)"/></g>
    <use href="#pavise" transform="translate(159,-21)"/></g>
    <use href="#pavise" transform="translate(783,658)scale(.83)"/>
    <path d="M919 175V660M909 175H928M909 660H928" fill="none" stroke="#ad9463"/>
    <text x="945" y="386" font-size="22">1 515 mm</text><text x="945" y="421" font-size="18">脊高 32 mm</text>
    <text x="945" y="452" font-size="18">九片椴木</text><text x="945" y="484" font-size="18">青金漆面</text>
    <text x="672" y="727" font-size="22">尖顶闭面盔　/　八翼棱锤</text>
    <text x="672" y="764" font-size="18">双金线压边，象牙白十字叠日轮。</text>""")
    for i, c in enumerate(
        ("#1e315c", "#d8ac64", "#fff6dc", "#343541", "#686876", "#583622")
    ):
        art.append(
            f'<rect x="{672 + 70 * i}" y="795" width="61" height="44" fill="{c}"/>'
        )
    return "".join(art) + "</g></svg>"


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(plate(), encoding="utf8")
