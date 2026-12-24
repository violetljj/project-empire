"""Fuhu — front elevation and plan, before the high model."""

import os
from pathlib import Path

plate = """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1560" height="1040" viewBox="0 0 1560 1040">
<defs>
<linearGradient id="ink"><stop stop-color="#151f28"/><stop offset=".58" stop-color="#425268"/><stop offset="1" stop-color="#121b24"/></linearGradient>
<pattern id="plates" width="19" height="26" patternUnits="userSpaceOnUse"><rect width="19" height="26" fill="url(#ink)"/><path d="M0 24H19" stroke="#af3524" stroke-width="3"/><circle cx="10" cy="17" r="2.5" fill="#e3b762"/></pattern>
<g id="seal" stroke="#d79d4b" stroke-width="3"><circle r="32" fill="url(#ink)"/><circle r="26" fill="#8d251e"/><path fill="#ffd674" d="M0 -24L5 -10L14 -14L10 -5L24 0L10 5L14 14L5 10L0 24L-5 10L-14 14L-10 5L-24 0L-10 -5L-14 -14L-5 -10Z"/></g>
<g id="half">
<path d="M14 577L108 557L114 714L96 810H30L20 717Z" fill="#484449"/>
<path d="M26 760L105 753L108 919L156 944L152 963H38Z" fill="url(#ink)"/>
<path d="M36 780L98 804L36 833L99 858L38 884M36 758H110" fill="none" stroke="#b4311f" stroke-width="9"/>
<path d="M0 530H92L132 734L45 752L5 672Z" fill="#264f76" stroke="#ac2819" stroke-width="8"/>
<path d="M18 530H92L145 699L54 715Z" fill="url(#plates)" stroke="#da994b"/>
<path d="M85 326L124 314L183 450L131 479L99 431" fill="#295a80"/>
<path d="M76 310L148 284L180 392L110 411Z" fill="url(#plates)"/>
<path d="M80 293L134 297L165 277L177 317L91 335Z" fill="url(#ink)" stroke="#e2a85d"/>
<use xlink:href="#seal" transform="translate(145 323) scale(.65)"/>
</g>
<g id="limb">
<path d="M0 0C116 -68 237 116 332 40L316 73C244 134 85 26 0 50Z" fill="url(#ink)" stroke="#bd842d" stroke-width="4"/>
<path d="M42 0L38 44M127 18L118 59M249 52L245 93M299 54L307 79" stroke="#a52716" stroke-width="17"/>
<path d="M328 46L0 312" stroke="#29232a" fill="none"/>
</g></defs>
<rect width="1560" height="1040" fill="#e7dfca"/>
<path d="M748 58V984M812 171H1493M812 759H1493" stroke="#847b63"/>
<g font-family="Microsoft YaHei, sans-serif" fill="#212933"><text x="809" y="118" font-size="60" font-weight="bold">伏 虎　 •　 蹶 张</text>
<text x="812" y="154" font-size="19" letter-spacing="4">XUANYAO  /  ARBALEST     —     JADE   06</text>
<text x="816" y="814" font-size="25">玄漆鱼鳞札　　朱丝束梢　　铜牙悬刀</text>
<text x="816" y="854" font-size="19">足镫前挑，乌角长翼反曲；提弩不遮目，托手避弦。</text>
<text x="816" y="890" font-size="19">额冠与肩吞同饰八芒，胸前双护心，腿侧开衩。</text></g>
<g stroke="#201e20" stroke-width="3.5" stroke-linejoin="round">
<g transform="translate(374 0)"><ellipse cy="967" rx="235" ry="14" fill="#c9b896" stroke="none"/>
<use xlink:href="#half"/><use xlink:href="#half" transform="scale(-1 1)"/>
<path d="M-105 317L0 269L105 317L93 532H-93Z" fill="url(#plates)"/>
<path d="M-81 301L0 285L81 301L0 363Z" fill="#215479" stroke="#ad2b19" stroke-width="7"/>
<use xlink:href="#seal" x="44" y="356"/><use xlink:href="#seal" x="-44" y="356"/>
<path d="M-103 505H103V543H-103Z" fill="#583521"/><use xlink:href="#seal" y="524"/>
<path d="M-45 220H45V280L19 305H-23L-45 284Z" fill="#bc7c4a"/>
<path d="M-29 279Q0 264 29 279M-33 247L-9 251M9 251L33 247M-15 297L0 323L16 296" fill="#29202a" stroke-width="6"/>
<path d="M-49 227L-31 230L-37 297L-67 301ZM49 227L31 230L37 297L67 301Z" fill="url(#plates)"/>
<path d="M-67 245L-49 193L0 151L49 193L67 245L0 229Z" fill="url(#ink)" stroke="#ca9245" stroke-width="6"/>
<use xlink:href="#seal" transform="translate(0 207) scale(.65)"/>
<path d="M-10 171C-81 88 -13 25 120 83Q9 66 79 130Q20 102 12 174Z" fill="#aa281a" stroke="none"/>
<path d="M-177 443L-94 421L-76 472L-165 487ZM172 437L77 450L89 494L174 478Z" fill="url(#ink)" stroke="#d0994a"/>
<g transform="translate(169 439) rotate(82) scale(.69 .88)"><path d="M-23 13L-55 -47V-89H55V-47L23 13" fill="none" stroke-width="11"/><use xlink:href="#limb"/><use xlink:href="#limb" transform="scale(-1 1)"/><path d="M-15 -25H15V415H-15Z" fill="#8e381f"/></g>
<path d="M-100 434H-56V477H-100ZM53 452H93V493H53Z" fill="#49281d"/></g>
<g transform="translate(1150 331)"><use xlink:href="#limb"/><use xlink:href="#limb" transform="scale(-1 1)"/>
<path d="M-19 13L-57 -52L-58 -93H58L57 -52L19 13" fill="none" stroke-width="12"/>
<path d="M-18 -29H18V338L27 400H-27L-18 338Z" fill="#8a321d" stroke="#ae7c35"/>
<path d="M0 317V-33" stroke-width="7"/><path d="M-12 -32L0 -79L12 -32Z" fill="url(#ink)"/>
<path d="M-21 324V276M21 324V276" stroke="#d49842" stroke-width="13"/></g></g></svg>"""

if __name__ == "__main__":
    folder = Path(os.getenv("EMPIRE_ATELIER", "F:/Atelier")) / "Jade"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "NuDesign.svg").write_text(plate, encoding="utf8")
