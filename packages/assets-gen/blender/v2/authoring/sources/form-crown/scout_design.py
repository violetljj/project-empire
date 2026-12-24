"""Patrol / scout. Drawn side elevation, not a rendered model."""

import os
from pathlib import Path

DESIGN = """<svg xmlns="http://www.w3.org/2000/svg" width="1480" height="960" viewBox="0 0 1480 960">
<defs><linearGradient id="bay" x2=".25" y2="1"><stop stop-color="#c38b56"/><stop offset="1" stop-color="#713b27"/></linearGradient>
<linearGradient id="mail"><stop stop-color="#475567"/><stop offset=".35" stop-color="#e8dfcf"/><stop offset="1" stop-color="#637583"/></linearGradient>
<linearGradient id="blue" x2=".5" y2="1"><stop stop-color="#436298"/><stop offset="1" stop-color="#192d53"/></linearGradient>
<path id="cross" d="M-15 -36Q0 -32 15 -36L6 -6 36 -15Q32 0 36 15L6 6 15 36Q0 32 -15 36L-6 6 -36 15Q-32 0 -36 -15L-6 -6Z" fill="#ffefd0" stroke="#d19b45"/>
<g id="saber"><path d="M0 0Q-13 -95 32 -224Q47 -252 64 -260Q6 -111 21 0Z" fill="url(#mail)"/><path d="M5 -2Q-7 -92 46 -235" fill="none"/>
<path d="M2 0V66H17V0" fill="#693828"/><path d="M-24 7Q-30 -4 -18 -6L48 -2Q56 37 20 62L13 71H0L-4 62Q47 42 40 6Z" fill="#d5a050"/></g></defs>
<rect width="1480" height="960" fill="#f5eddf"/><path d="M44 110H1436 M44 903H1436 M993 128V882" stroke="#c6a775" fill="none"/>
<g font-family="SimSun,serif" fill="#1e375d"><text x="50" y="78" font-size="43">圣盾王国　·　斥候骑兵</text><text x="1000" y="74" font-size="22" letter-spacing="4">AEGIS　 /　 OUTRIDERS　　05</text>
<text x="55" y="938" font-size="19" letter-spacing="4">CROWN　 /　 LIGHT HORSE　　　侧影与装具设定</text><text x="1217" y="938" font-size="19">FORM II　 ·　 SCOUT</text></g>
<ellipse cx="506" cy="852" rx="397" ry="18" fill="#d6c6b1"/>
<g stroke="#392522" stroke-width="2.4" stroke-linejoin="round">
<path fill="#2e2121" d="M756 456Q872 373 894 541Q918 693 949 681Q927 710 909 690L930 709Q866 685 859 568L852 613Q833 479 786 500"/>
<path fill="#492b22" d="M614 558L688 676 615 814 586 850H644L708 735 750 695 721 565M277 551L352 674 416 810 406 851H458L440 797 400 674 361 528"/>
<path fill="url(#bay)" d="M112 326L94 271L138 299L146 254L168 301Q264 242 356 378L456 423L597 436Q769 337 831 486Q835 552 796 604L837 705L816 817L821 846H753L790 807L787 724Q725 669 666 571Q500 680 365 604L299 703L254 819L246 851H187L222 805L247 683L257 552Q203 512 202 422L177 387Q130 432 110 483L67 476L59 449Z"/>
<path d="M192 378Q276 426 250 529M352 448Q279 469 340 572M675 568Q632 492 759 444M743 467Q797 490 767 586" fill="none" stroke="#693222"/>
<path fill="#292028" d="M96 311Q252 221 356 343L417 382L371 379L410 410Q302 385 252 333Q180 278 103 364L128 319Z M215 813H253L247 851H181ZM789 814H817L822 851H752Z"/>
<path d="M68 425L117 453M115 449L153 305M136 341L185 326L201 400L105 451M106 455Q242 551 390 343" fill="none" stroke-width="9" stroke="#432923"/>
<path d="M187 340L163 322L136 341L154 327Z"/><circle cx="108" cy="452" r="10" fill="#d39c48"/>
<path d="M313 402L249 537L282 555L337 428Z" fill="#593626"/><circle cx="272" cy="519" r="16" fill="#d5a050"/>
<path d="M335 407L624 413L734 513L638 611L449 583L356 543Z" stroke="#ce9952" stroke-width="8" fill="url(#blue)"/><use href="#cross" transform="translate(647 524) scale(1.18)"/>
<path d="M344 411Q536 458 592 383L606 477L492 514L375 478Z" fill="#60371f"/>
<circle cx="622" cy="397" r="39" fill="#cc9558"/><circle cx="622" cy="397" r="31" fill="#ad7547"/><path d="M621 394q5 11 12 4q10 -23 -14 -21q-22 4 -18 29q5 19 31 15" fill="none"/>
<path d="M483 184L452 235L462 257L448 268L461 272L461 292L482 295L493 317L536 279L542 229Z" fill="#cc9063"/>
<path d="M462 241L478 245L464 247M494 223L508 268L496 282L461 279L469 298L511 290L552 265L542 222Z" fill="#432921"/>
<path d="M440 232Q459 174 512 162Q552 174 561 223Z" fill="url(#mail)"/><path d="M440 232L561 223L558 238L442 244Z" fill="#cd9444"/>
<path d="M482 287Q621 234 682 280L844 217L815 251L850 249Q758 302 650 301L538 319L497 307Z" fill="url(#blue)" stroke="#d4a150"/>
<path fill="url(#blue)" d="M456 300L507 282L539 304L555 391L471 408L435 354Z"/>
<path fill="#b7773f" d="M519 302Q493 282 477 320L462 373L408 321L385 350L466 409Q486 421 501 396L533 324Z"/>
<path fill="#533120" d="M439 346L414 383L368 346L341 330L354 299L385 309Z"/><use href="#saber" transform="translate(354 296) rotate(-27) scale(.82)"/>
<path fill="#503021" d="M394 333L374 349L338 333L344 308L369 309Z"/>
<path fill="#553320" d="M462 385L546 382L559 420L421 477L477 587L411 586L357 458Z"/>
<path fill="#332326" d="M383 510L455 476L493 594L480 628H383Q373 600 433 585Z"/><path d="M389 519L461 489M422 563L484 544M481 396L556 392" stroke="#d5a050" stroke-width="8"/>
<path d="M390 451L438 626L492 624L442 446Z" fill="none" stroke="#c8944f" stroke-width="6"/>
<use href="#saber" transform="translate(1082 411) scale(.96)"/><use href="#cross" transform="translate(1284 552) scale(1.29)"/>
</g><g font-family="SimSun,serif" fill="#203a61" font-size="25"><text x="1196" y="221">01　弧背马刀</text><text x="1196" y="275" font-size="19">后掠刃尖，黄铜护弓。</text><text x="1196" y="310" font-size="19">单手斜劈，另一手控缰。</text>
<text x="1043" y="666">02　短鞍毯与野宿卷</text><text x="1043" y="706" font-size="19">留出马肩与后腿，白十字落在毯角。</text>
<text x="1043" y="790">03　锥盔与飞巾</text><text x="1043" y="830" font-size="19">亮钢敞面，靛蓝领巾沿肩向后抽长。</text></g></svg>"""

if __name__ == "__main__":
    folder = Path(os.environ.get("EMPIRE_ATELIER", "F:/Atelier")) / "Crown"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "ScoutDesign.svg").write_text(DESIGN, encoding="utf-8")
