"""Costume plate for the Order of the Winged Spring; run with a destination directory."""

import sys
from pathlib import Path


def plate():
    return """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 1120 880" width="1120" height="880">
<defs>
 <g id="spring" fill="#fff1c7" stroke="none">
  <path d="M0,-69 C-5,-46 -32,-20 -32,0 A32,32 0 0 0 32,0 C32,-20 5,-46 0,-69"/>
  <path id="wing" d="M-3,57Q-94,43 -103,-48Q-85,-31 -52,-23Q-56,26 -3,41M-67,45L-113,-7L-97,38Z"/>
  <use xlink:href="#wing" transform="scale(-1,1)"/>
 </g>
 <linearGradient id="linen" x2="1" y2="0.2"><stop stop-color="#a93f20"/><stop offset=".58" stop-color="#e89435"/><stop offset="1" stop-color="#803422"/></linearGradient>
 <linearGradient id="flag"><stop stop-color="#244768"/><stop offset=".6" stop-color="#467eaa"/><stop offset="1" stop-color="#223b55"/></linearGradient>
</defs>
<rect width="1120" height="880" fill="#ece4d2"/>
<path d="M45 47H1070M45 823H1070M694 68V800" stroke="#ae946c" fill="none"/>
<text x="54" y="92" font-family="Georgia" font-size="28" fill="#553c30">I  /  THE WINGED SPRING</text>
<text x="729" y="115" font-family="Georgia" font-size="34" fill="#553c30">Hospitaller</text>
<g font-family="Segoe UI" fill="#8b6241" font-size="16" letter-spacing="3">
 <text x="729" y="151">FIELD MEDIC   /   CASTLE</text>
 <text x="729" y="425">01   VOTIVE WATER</text>
 <text x="729" y="507">02   DISPENSARY</text>
 <text x="729" y="763">03   DYE TEST</text>
</g>
<ellipse cx="414" cy="783" rx="189" ry="12" fill="#cbbca1"/>
<g stroke="#42281e" stroke-width="3" stroke-linejoin="round">
 <path d="M381 541L398 743L349 767Q346 789 406 777L441 763L452 568L481 761L554 787Q594 786 548 757L540 728L531 542" fill="#45352f"/>
 <path d="M377 661L430 660L422 736L392 751Z M475 650L540 645L535 735L488 728Z" fill="#72442f"/>
 <path d="M375 672L431 670M477 662L540 656M391 724L424 719M491 704L533 707" stroke="#ba844f" stroke-width="8"/>
 <path d="M401 334L356 360Q328 410 330 444L285 453L294 488L357 477L387 413L371 489L334 617L410 635L462 599L489 624L561 610L532 463L531 408L554 470L560 538L593 541Q612 380 532 353L493 331Z" fill="url(#linen)"/>
 <path d="M377 495Q441 528 523 486L547 591L479 610L452 565L433 618L360 608Z" fill="#f8e3b9"/>
 <path d="M363 596L424 603L450 547L489 597L545 575" fill="none" stroke="#a74624" stroke-width="5"/>
 <path d="M364 381L392 341L482 329L542 351L562 398L524 405L438 435Z" fill="#294964"/>
 <path d="M364 379L438 430L550 394" stroke="#e3aa57" stroke-width="6" fill="none"/>
 <path d="M388 369L366 385L382 414L410 424M528 353L556 372L570 399L543 405" fill="#765544"/>
 <path d="M394 341L408 319L487 320L511 352L431 384L389 358Z" fill="#f6e9c8"/>
 <path d="M403 287L404 310Q425 371 470 329L486 281" fill="#c68257"/>
 <path d="M412 308L429 312L437 328L426 329M449 310L464 306M430 337L448 334" fill="none"/>
 <path d="M397 301Q360 261 404 251Q499 229 505 275L480 311L468 287Z" fill="#f9ebc8"/>
 <path d="M396 286L471 272L494 292L490 306L471 289L399 301Z" fill="#b54c22"/>
 <circle cx="477" cy="288" r="10" fill="#e9b05a"/>
 <path d="M377 472Q441 489 525 458L530 485L375 501Z" fill="#5b3024"/>
 <path d="M397 357L381 370L500 516L518 494Z" fill="#82472b"/>
 <path d="M301 449L273 442Q255 452 265 478L293 483L306 470M565 534Q558 587 585 574L596 541" fill="#c08050"/>
 <path d="M281 776V167" stroke="#673826" stroke-width="14"/>
 <path d="M283 775V166" stroke="#d49141" stroke-width="3"/>
 <path d="M279 177L93 167L64 371L156 330L263 379Z" fill="url(#flag)" stroke="#d3a04a" stroke-width="7"/>
 <path d="M281 177L71 167" stroke="#b17d36" stroke-width="10"/>
 <path d="M281 172Q238 165 281 113Q322 165 281 172" fill="#e3aa54"/>
 <g id="bag">
  <path d="M455 492L520 475Q543 474 547 495L557 544L471 566Z" fill="#683221"/>
  <path d="M454 494L540 474L548 500L509 530L463 525Z" fill="#9b5934"/>
  <path d="M492 489L507 544" stroke="#40281e" stroke-width="10"/>
  <rect x="494" y="513" width="18" height="14" fill="#ebbd5d" transform="rotate(-15 503 520)"/>
  <path d="M457 514L447 511L438 478L423 483L430 513L425 520L434 550L464 543Z" fill="#59958d"/>
  <path d="M424 486L438 482M428 527L459 519" stroke="#e5b467" stroke-width="7"/>
 </g>
</g>
<use xlink:href="#spring" transform="translate(171 252) scale(.76)"/>
<rect x="735" y="192" width="290" height="193" fill="#294964"/>
<use xlink:href="#spring" transform="translate(880 289) scale(1.13)"/>
<g transform="translate(103 -218) scale(1.57)"><use xlink:href="#bag"/></g>
<path d="M734 705h62" stroke="#be5826" stroke-width="39"/>
<path d="M806 705h62" stroke="#fdf0cb" stroke-width="39"/>
<path d="M878 705h62" stroke="#24456b" stroke-width="39"/>
<path d="M950 705h62" stroke="#673723" stroke-width="39"/>
</svg>"""


if __name__ == "__main__":
    (Path(sys.argv[1]) / "OrderDesign.svg").write_text(plate(), encoding="utf-8")
