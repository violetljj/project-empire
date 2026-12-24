"""Sun-cross. Side elevation at 225 px/metre and the cutting pattern."""

import os
from pathlib import Path

DESIGN = """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1600" height="1100" viewBox="0 0 1600 1100">
<defs>
<linearGradient id="iron" x2=".85" y2=".32"><stop stop-color="#f6edd7"/><stop offset=".33" stop-color="#91a5b9"/><stop offset=".47" stop-color="#43546b"/><stop offset="1" stop-color="#172334"/></linearGradient>
<linearGradient id="twill"><stop stop-color="#11355b"/><stop offset=".35" stop-color="#2a5796"/><stop offset=".62" stop-color="#122a4d"/><stop offset=".87" stop-color="#2c5690"/><stop offset="1" stop-color="#142c53"/></linearGradient>
<linearGradient id="ash" x2=".9" y2=".27"><stop stop-color="#ebe7df"/><stop offset=".54" stop-color="#b6b3aa"/><stop offset="1" stop-color="#62616b"/></linearGradient>
<path id="ray" d="M-10 2Q-11-47-30-67Q0-59 30-67Q12-43 10 2Z"/>
<g id="seal" fill="#fff4d6" stroke="none"><circle r="48" stroke="#d8a557" fill="none" stroke-width="7"/><use xlink:href="#ray"/><use xlink:href="#ray" transform="rotate(90)"/><use xlink:href="#ray" transform="rotate(180)"/><use xlink:href="#ray" transform="rotate(-90)"/><path d="M0 -14L14 0L0 14L-14 0Z" fill="#ce8738"/></g>
<g id="silk"><path d="M0 0Q110 -12 200 5T409 7L320 67L385 104L320 144L409 218Q268 232 176 208T0 206Z" fill="url(#twill)" stroke="#b78036" stroke-width="7"/>
<path d="M7 11Q110 -2 200 15T373 21M6 194Q76 178 172 196T373 210" fill="none" stroke="#fce4a6" stroke-width="3"/>
<use xlink:href="#seal" transform="translate(121 103) scale(1.26)"/>
<path d="M210 34L291 107L210 174L252 107Z M255 46L327 107L255 161L302 107Z" fill="#d2a051"/></g>
</defs>
<path fill="#f5efdd" d="M0 0H1600V1100H0Z"/>
<path fill="none" stroke="#cabb9b" d="M70 1012H1534M1001 73V974M1067 574H1522M1067 762H1522"/>
<g fill="#1c314d" font-family="Georgia, SimSun, serif">
<text x="75" y="103" font-size="19" letter-spacing="4">A E G I S    /    VII</text>
<text x="73" y="163" font-size="49">The Sun Cross</text>
<text x="77" y="211" font-size="29">日轮十字　·　重骑掌旗兵</text>
<text x="1070" y="111" font-size="23" letter-spacing="4">I　 /　 FIELD SIGN</text>
<text x="1070" y="443" font-size="25">三叉军旗　　1.68 × 0.88 m</text>
<text x="1070" y="488" font-size="20">金圈托白十字，尾端绣双金矢。</text><text x="1070" y="521" font-size="20">短套束旗，枪头外露；逆风甩向右后。</text>
<text x="1070" y="636" font-size="23" letter-spacing="4">II　 /　 VISOR</text>
<text x="1070" y="681" font-size="20">喙形面甲，金眉骨压住眼缝。</text><text x="1070" y="714" font-size="20">白色盔羽顺风后掠。</text>
<text x="1070" y="824" font-size="23" letter-spacing="4">III　 /　 GREY CHARGER</text>
<text x="1070" y="869" font-size="20">深色护面，叠甲护颈，灰马露肩。</text>
<text x="1070" y="902" font-size="20">双缰越过鬃根，进左拳；马靴落实镫弓。</text>
<text x="1070" y="935" font-size="20">披挂顺胯垂下，尖摆悬金穗。</text>
<text x="76" y="1053" font-size="17" letter-spacing="3">ROYAL HOUSEHOLD   /   CAVALIER　　　　GILT BRASS  +  BLUED PLATE  +  IVORY TWILL</text></g>
<use xlink:href="#silk" transform="translate(1078 161)"/>
<ellipse cx="532" cy="967" rx="400" ry="21" fill="#dcd0b6"/>
<g stroke="#1d2533" stroke-linejoin="round" stroke-width="3">
<path fill="#6b6660" d="M327 692L318 808L354 933L336 959L385 955L379 926L362 908L364 809L405 692M677 683L651 776L720 846L713 927L692 950L747 948L747 839L710 754L771 696"/>
<path fill="#332b2a" d="M760 635Q888 601 875 776Q874 864 933 883Q849 892 838 778L844 844Q820 788 800 709Z"/>
<path fill="url(#ash)" d="M158 522L190 473L192 437L221 466Q300 441 388 579Q457 627 645 595Q823 556 814 695L796 766L836 842L816 940L795 960H844L846 932L875 825L844 745Q848 642 789 614L729 670L667 753Q501 822 391 761L344 837L232 925L210 964L148 966L163 945L197 933L300 815L309 724L267 628L247 554L149 630L106 599Z"/>
<path d="M204 462Q296 407 393 562L345 562Z" fill="#352b29"/>
<path fill="url(#iron)" stroke="#bd8c45" stroke-width="5" d="M114 567L190 464L213 506L190 508L168 550L150 591Z M232 477L261 484L340 652L312 667Z M266 488L297 501L366 638L341 655Z M299 505L329 518L405 625L369 645Z"/>
<path fill="#312927" d="M123 567L170 594L160 607L114 582Z M211 494L219 514L150 606L148 593Z"/>
<circle cx="191" cy="520" r="6"/><circle cx="149" cy="604" r="10" stroke="#d0a258" fill="none" stroke-width="5"/>
<path fill="#2e2b2a" d="M149 604Q242 642 456 516Q249 652 149 604Z"/>
<path fill="url(#twill)" stroke="#c59946" stroke-width="7" d="M542 599Q746 539 805 623L823 729L781 773L747 757L694 820L631 782L608 796L549 738Z"/>
<use xlink:href="#seal" transform="translate(695 687) scale(.94)"/>
<path fill="#b78036" d="M695 815L683 848L706 849Z M783 772L772 808L794 808Z"/>
<path fill="url(#iron)" d="M307 588L443 620L393 709L301 748L261 685ZM580 615L669 579Q791 542 817 670L664 615L566 654Z"/>
<path fill="#78452d" stroke="#bc934e" stroke-width="5" d="M404 589L590 565L649 609L609 706L480 697Z"/>
<path fill="url(#iron)" d="M485 458L550 455L574 531L564 582L481 579L462 504Z M487 445L475 403L489 383Q548 352 556 410L579 431L538 430L532 456Z"/>
<path fill="#171c22" d="M472 411L547 400L523 416L468 421Z"/>
<path d="M469 409L538 399M490 450L528 452M485 482L550 471M479 557L569 546" stroke="#d5a354" stroke-width="7"/>
<path d="M506 383Q521 300 682 397Q579 366 561 398Q545 385 530 393Z" fill="#fff5db"/>
<path d="M527 385Q568 319 707 408Q579 363 556 405Z" fill="#eee3c7"/>
<path fill="url(#iron)" stroke="#ca9944" stroke-width="4" d="M551 565L583 603L475 666L521 759L511 788L433 790L432 774L476 759L410 655L453 601Z"/>
<path d="M499 600L422 656L483 754M441 638L480 791L513 790" fill="none" stroke="#d6a65e" stroke-width="5"/>
<path fill="url(#iron)" d="M534 458L563 493L536 546L438 522L447 494L498 509L499 466Z"/>
<path d="M492 477L551 484M492 491L549 502M479 503L469 524" stroke="#d5a250" stroke-width="4"/>
<path d="M406 714L465 122" stroke="#342221" stroke-width="14"/>
<path d="M404 714L463 122" stroke="#d49646" stroke-width="4"/>
<path fill="url(#iron)" stroke="#b4782e" d="M462 55L445 112L457 137L476 137L483 117Z" transform="rotate(6 462 128)"/>
<path fill="url(#iron)" d="M414 483L442 484L463 498L458 523L414 518Z"/>
<path d="M410 469L455 474M404 701L416 703M413 540L445 543" stroke="#ce943a" stroke-width="11"/>
</g>
<use xlink:href="#silk" transform="translate(462 151) rotate(5.7) scale(.93)"/>
<g fill="#d19437"><circle cx="517" cy="481" r="10"/><circle cx="452" cy="654" r="10"/><circle cx="534" cy="415" r="8"/></g>
</svg>"""

if __name__ == "__main__":
    folder = Path(os.environ.get("EMPIRE_ATELIER", "F:/Atelier")) / "Banner"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "CavalierDesign.svg").write_text(DESIGN, encoding="utf8")
