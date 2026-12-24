"""Nocturne / Court • silhouette, rider and field hardware study."""

import os
from pathlib import Path

art = '<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="960" viewBox="0 0 1440 960">'
art += """<rect width="1440" height="960" fill="#ede7d8"/>
<path stroke="#b69757" d="M50 119H1390M894 147V900M50 895H1390"/>
<g fill="#192e50" font-family="Georgia,serif"><text x="49" y="80" font-size="41" letter-spacing="5">AEGIS  /  NOCTURNE</text>
<text x="1319" y="75" text-anchor="end" font-size="24" letter-spacing="5">LIGHT HUSSAR   •   03</text></g>
<defs>
<linearGradient id="tin"><stop stop-color="#455061"/><stop offset=".39" stop-color="#fff8e7"/><stop offset=".61" stop-color="#a9b2bd"/><stop offset="1" stop-color="#465367"/></linearGradient>
<path id="pilum" d="M0 0Q72 -11 166 -78Q124 -3 0 0" fill="#fff9e3" stroke="#74604c"/>
<g id="cross" fill="#fff8df"><path d="M-12 -32H12Q3 -9 12 32H-12Q-1 -7 -12 -32"/><path d="M-32 -12V12Q-9 3 32 12V-12Q-7 -1 -32 -12"/></g>
<g id="coat"><path fill="#183665" stroke="#cca357" stroke-width="5" d="M-110 -88L-41 -126L42 -126L108 -93L72 105H-71Z"/>
<path fill="url(#tin)" stroke="#986a39" stroke-width="4" d="M-98 -82L-44 -112Q0 -72 44 -112L98 -82L71 27L0 51L-71 27Z"/>
<path stroke="#dcaf5e" stroke-width="6" d="M0 -97V114"/>"""
for j in range(6):
    y = -62 + 27 * j
    a = 77 - j * 5
    art += f'<path d="M{-a} {y} Q0 {y + 30} {a} {y}" fill="none" stroke="#d99d3f" stroke-width="7"/>'
    for x in (-a, a):
        art += f'<circle fill="#7d4d28" cx="{x}" cy="{y}" r="7"/><circle fill="#ffda76" cx="{x}" cy="{y}" r="4"/>'
art += """</g><g id="cap"><path fill="#262329" stroke="#be8b43" stroke-width="4" d="M-46 0L-57 -78Q0 -102 53 -80L44 3Z"/>
<path fill="#203765" d="M-40 -78L54 -80L66 22L40 18L27 -54Z"/>
<path d="M-44 -7L32 -55M-46 -18L28 -65" stroke="#d9b763" stroke-width="4"/>
<use href="#pilum" transform="translate(19 -52) rotate(-27) scale(.89)"/>
<use href="#pilum" transform="translate(19 -52) rotate(-14) scale(.78)"/>
<circle cx="19" cy="-52" r="14" fill="#d8a844"/><use href="#cross" transform="translate(19 -52) scale(.32)"/></g>
<g id="saber"><path d="M-7 0Q-18 -296 49 -439Q9 -303 13 0Z" fill="url(#tin)" stroke="#61503e" stroke-width="2"/>
<path d="M5 0V58" stroke="#431f18" stroke-width="12"/><path d="M29 5Q-63 -33 -23 38L4 61" stroke="#b5813a" fill="none" stroke-width="8"/></g></defs>
<g transform="translate(66 61)"><ellipse cx="421" cy="784" rx="327" ry="15" fill="#b4a588" opacity=".42"/>"""
for j in range(13):
    art += f'<use href="#pilum" transform="translate({435 + j * 10 - j * j * 0.26} {428 - j * 28}) rotate({28 - j * 3.02}) scale({0.68 + j * 0.035})"/>'
art += """<path d="M427 459Q506 287 520 82" stroke="#aa773c" stroke-width="16" fill="none"/>
<path fill="#453330" d="M151 323Q207 288 291 404L530 397Q723 380 675 554L639 626L676 754L643 781H593L624 747L593 620L589 550L324 568L277 608L261 763L193 781L229 752L231 623L203 509L181 378L108 464L75 447Z"/>
<path d="M646 415Q735 403 738 721L704 664Z" fill="#29232b"/>
<path fill="#25212b" d="M128 319L123 280L156 315Q235 272 316 419L264 430Z"/>
<path fill="#24212c" d="M210 514L160 634L158 754L110 781H181L199 635L261 524M593 573L515 647L557 751L504 781H575L555 639L638 567Z"/>
<path d="M93 417L125 436L194 380L163 328L132 336M202 463Q261 495 323 439" stroke="#d0a45e" stroke-width="7" fill="none"/>
<path d="M101 442Q204 463 298 361" stroke="#935225" stroke-width="5" fill="none"/>
<circle cx="139" cy="356" r="6" fill="#16141a"/>
<path d="M292 431L518 381L595 461L549 533L412 498L328 534Z" fill="#253e6c" stroke="#e9b95f" stroke-width="5"/><use href="#cross" transform="translate(517 469)"/>
<path d="M408 207Q590 311 725 296L650 326L744 344Q685 390 458 362Z" fill="#9b3c32" stroke="#c48e46" stroke-width="6"/>
<use href="#coat" transform="translate(375 302) scale(.63)"/><path d="M325 342L303 459L464 425L418 346Z" fill="#1f3350"/>
<path fill="#563829" d="M337 223L369 235L385 202L396 164L327 164L314 209L327 209Z"/>
<use href="#cap" transform="translate(359 172) scale(.61)"/>
<path d="M413 276L428 361L303 361" stroke="#29374c" stroke-width="46" fill="none"/>
<path d="M421 360L363 360" stroke="#6d4326" stroke-width="52"/>
<path d="M357 391L285 441L361 565" stroke="#332a34" stroke-width="63" fill="none"/>
<path d="M310 461L370 569L304 571" stroke="#633e2e" stroke-width="50" fill="none"/>
<path d="M335 419L381 586L309 586L286 433" stroke="#c8984a" stroke-width="7" fill="none"/>
<path d="M290 464L338 444M331 537L374 517" stroke="#cd9c4b" stroke-width="9"/>
<use href="#saber" transform="translate(261 320) rotate(-36) scale(.64)"/>
</g><use href="#coat" transform="translate(1087 598) scale(1.15)"/>
<use href="#cap" transform="translate(1047 357) scale(.98)"/>
<use href="#saber" transform="translate(1258 701) rotate(6) scale(1.06)"/>
<g fill="#203659" font-family="Georgia" font-size="18" letter-spacing="3"><text x="960" y="421">01   SABLE  /  PINIONS</text><text x="958" y="786">02   DOLMAN</text><text x="1205" y="822">03   SZABLA</text></g></svg>"""
folder = Path(os.environ.get("EMPIRE_ATELIER", "F:/Atelier")) / "Court"
folder.mkdir(parents=True, exist_ok=True)
(folder / "HussarDesign.svg").write_text(art, encoding="utf-8")
