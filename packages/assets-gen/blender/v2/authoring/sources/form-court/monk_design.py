"""Ash & gold. Front silhouette, reliquary and gesture plan before fitting."""

import sys
from pathlib import Path


def concept():
    body = """<svg xmlns="http://www.w3.org/2000/svg" width="1380" height="1080" viewBox="0 0 1380 1080">
    <rect width="1380" height="1080" fill="#f2ede1"/>
    <defs>
    <linearGradient id="w"><stop stop-color="#877761"/><stop offset=".24" stop-color="#eee1c0"/><stop offset=".7" stop-color="#fff5de"/><stop offset="1" stop-color="#8b7963"/></linearGradient>
    <linearGradient id="b"><stop stop-color="#142441"/><stop offset=".48" stop-color="#375482"/><stop offset="1" stop-color="#192946"/></linearGradient>
    <g id="relic" stroke-linejoin="round" stroke="#946324" fill="#efc673"><path d="M-12 68L-7 36L0 29L7 36L12 68Z"/>
    <circle r="43" fill="none" stroke="#9d6936" stroke-width="9"/><circle r="43" fill="none" stroke="#efc673" stroke-width="6"/>
    <path d="M-14 -59Q0 -53 14 -59L6 -7L34 -13L34 13L6 7L13 30H-13L-6 7L-34 13L-34 -13L-6 -7Z"/><circle r="9" fill="#243857"/></g></defs>
    <g fill="#132746" font-family="SimSun"><text x="54" y="69" font-size="40" letter-spacing="6">圣盾王国 · 修院司铎</text><text x="1000" y="64" font-size="22" letter-spacing="4">AEGIS / FRIAR</text></g>
    <path d="M50 99H1330M50 1015H1330M650 127V990" stroke="#ab9570"/>
    <g stroke="#503f35" stroke-width="2.5" stroke-linejoin="round">
    <path d="M285 836L275 931L244 961Q238 979 317 970L336 836M382 828L394 970L475 965Q465 939 448 933L431 818" fill="#523627"/>
    <path d="M267 328Q217 343 213 449L143 440L136 526Q185 566 242 538L236 653L209 875Q338 922 506 866L470 575L534 667L580 605L534 417Q513 331 444 327Z" fill="url(#w)"/>
    <path d="M237 865L286 608L259 877M320 880L337 598L344 890M430 879L408 606L462 874" fill="#9b8768" opacity=".58" stroke="none"/>
    <path d="M268 421L290 558L270 815L317 829L329 561L317 439M391 443L389 563L397 829L446 813L432 560L444 414" fill="url(#b)" stroke="#bb8c4b" stroke-width="5"/>
    <path d="M268 538Q358 552 444 539L445 567L268 566Z" fill="#633721"/>
    <rect x="334" y="539" width="37" height="29" fill="none" stroke="#d3a34c" stroke-width="6"/>
    <path d="M265 316Q351 293 460 322Q533 330 552 457Q469 436 358 403Q228 441 177 454Q199 342 265 316" fill="url(#b)" stroke="#bf8a37" stroke-width="6"/>
    <path d="M274 311Q270 191 353 179Q432 196 434 312L493 337Q429 399 357 393Q286 393 225 345Z" fill="url(#w)"/>
    <path d="M292 314Q290 237 356 209Q418 230 421 314L354 366Z" fill="#352b2c"/>
    <path d="M317 241Q352 215 392 244L388 305Q354 353 319 307Z" fill="#be8460"/>
    <path d="M320 263L340 265M366 265L387 262M352 263L346 283L358 283M339 299L367 299" fill="none"/>
    <circle cx="357" cy="400" r="16" fill="#dba648"/>
    <path d="M134 477L135 972" stroke="#52321b" stroke-width="12"/><path d="M135 176V482" stroke="#6f482a" stroke-width="12"/>
    <use href="#relic" transform="translate(135 176) scale(.83)"/>
    <path d="M156 466Q113 456 121 475L122 500L155 500ZM545 645L547 695L519 707L518 658Z" fill="#bd845c"/>
    <ellipse cx="545" cy="675" rx="27" ry="51" fill="none" stroke="#5b351e" stroke-width="11" stroke-dasharray="4 8" stroke-linecap="round"/>
    </g>
    <use href="#relic" transform="translate(862 301) scale(2.2)"/>
    <g fill="#153050" font-family="SimSun" font-size="30"><text x="1025" y="250">01　圣日金轮</text><text x="1025" y="297" font-size="21">镂空圆环与青金石</text><text x="1025" y="333" font-size="21">细杖替代兵刃轮廓</text>
    <text x="737" y="572">02　象牙色兜帽 · 双绶带</text><text x="737" y="619" font-size="22">披肩截断长线条，露出下颌与腰带。袍片随膝分开。</text>
    <text x="737" y="737">03　右手驻杖 · 左手祝祷</text><text x="737" y="784" font-size="22">珠链随腕垂落。掌心向前，杖顶抬升，向外避开脸。</text>
    <text x="55" y="1054" font-size="22">人体母模 V2　　 / 　　造型设计稿</text></g>"""
    for i, hexcode in enumerate(["ede0c0", "283e68", "bc9149", "69452d", "1e1d29"]):
        body += f'<rect x="{740 + i * 106}" y="865" width="100" height="56" fill="#{hexcode}"/>'
    return body + "</svg>"


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(concept(), encoding="utf8")
