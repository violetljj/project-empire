"""Design sheet for the human castle-age field engineer. Run with destination folder."""

import sys
from pathlib import Path

SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="1010" viewBox="0 0 1440 1010">
<defs>
<linearGradient id="iron" x2="0.8" y2="1"><stop stop-color="#29323c"/>
<stop offset=".54" stop-color="#adb2af"/><stop offset=".58" stop-color="#727a7f"/>
<stop offset="1" stop-color="#323942"/></linearGradient>
<linearGradient id="tan"><stop stop-color="#512f22"/><stop offset=".43" stop-color="#aa6232"/>
<stop offset="1" stop-color="#502a1a"/></linearGradient>
<g id="stake"><path d="M-15 255V0L-6-33L0-72L16-9V255Z" fill="#7e4928"/>
<path d="M-15 0L0-72L4-8L16-9L0-72L-6-33Z" fill="#d8af78"/>
<path d="M-7 201L-10 30L-7 10M4 160Q-5 103 6 82" fill="none" stroke="#bb885b"/></g>
<g id="load"><use href="#stake" transform="translate(-52 16) rotate(-10)"/>
<use href="#stake" transform="translate(-22 -8) rotate(-4)"/>
<use href="#stake" transform="translate(17 -33) rotate(4)"/>
<use href="#stake" transform="translate(52 2) rotate(9)"/>
<path d="M-80 79H80L67 267H-69Z" fill="url(#tan)"/>
<path d="M-83 82H82V102H-83Z M-73 216H74V233H-73Z" fill="#392520"/>
<path d="M-67 43L68 51M-67 55L68 44M-67 61L68 57" stroke="#c4a06d" stroke-width="7"/>
<path d="M-69 119Q-44 111 71 121L62 197L-60 195Z" fill="#173766"/>
<path d="M-11 123L12 123L7 147L34 141L34 167L7 161L12 185H-11L-6 161L-32 167V141L-6 147Z" fill="#efdbad"/>
</g>
<g id="pick"><path d="M-9 326V-18H9V326L12 333H-12Z" fill="url(#tan)"/>
<path d="M-9 155V319H9V155Z" fill="#43302b"/>
<path d="M-108 22Q-87-20-5-15L41-11L92-32L99-8L62 12L12 12L-20 11Q-78 5-108 22Z" fill="url(#iron)"/>
<path d="M-108 22Q-64-13-12-4M14-4L86-15" fill="none" stroke="#c2c8cb" stroke-width="3"/>
<path d="M-16-18H16V26H-16ZM-11 58H11V69H-11ZM-10 146H10V157H-10ZM-11 319H11V330H-11Z" fill="#b08747"/>
<path d="M-10 28L10 33L-10 38L10 43L-10 48L10 53" fill="none" stroke="#38231c" stroke-width="4"/></g>
</defs>
<rect width="1440" height="1010" fill="#efe6d4"/>
<path d="M50 145H1390M50 927H1390M660 166V900M940 166V900" stroke="#a38b6b" fill="none"/>
<g font-family="Georgia,serif" fill="#282b31">
<text x="55" y="95" font-size="72">The Ditchwright</text>
<text x="58" y="126" font-size="17" letter-spacing="5">AEGIS   /   CASTLE    +    FIELD PIONEER</text>
<text x="1380" y="82" text-anchor="end" font-size="25">III    •    WORKING DRESS</text>
<text x="1380" y="116" text-anchor="end" font-size="19">MATTOCK   /   FOUR PILES   /   SINGLE YOKE</text>
<g stroke="#30261f" stroke-width="2.5" stroke-linejoin="round">
<ellipse cx="320" cy="852" rx="190" ry="20" fill="#d3c4a9" stroke="none"/>
<use href="#load" transform="translate(234 270) rotate(-12) scale(1.12)"/>
<path d="M213 529H401L407 719L349 747L305 592L276 721L200 718Z" fill="#45403e"/>
<path d="M187 668L276 678L251 810L248 849H112Q112 825 182 799ZM352 682L435 669L444 804Q500 820 495 854H372L369 808Z" fill="url(#tan)"/>
<path d="M183 710L266 719M364 730L439 721M183 784L250 794M380 790L440 782" stroke="#312622" stroke-width="12"/>
<path d="M154 370L216 336H396L452 379L421 512L453 622L326 634L303 564L281 629L156 613L190 501Z" fill="#19396a"/>
<path d="M193 361L266 342L343 349L412 372L390 500L395 556L365 578H220L203 499Z" fill="url(#tan)"/>
<path d="M211 353L219 515M393 356L378 515M196 519L415 520" stroke="#392723" stroke-width="21"/>
<path d="M243 330L298 302L369 329L387 366L305 410L219 372Z" fill="#183462"/>
<path d="M301 414H325L319 439L347 432V457L319 452L325 479H301L306 452L280 457V432L306 439Z" fill="#f2d8a4"/>
<path d="M264 240L363 249L367 297L329 347L270 320L258 274Z" fill="#b67853"/>
<path d="M262 275L274 258L285 297L311 294L332 302L347 292L355 277L366 293L346 337L309 352L272 325Z" fill="#513125"/>
<path d="M292 269L313 273M340 272L362 270M333 272L339 289L321 290" stroke-width="5" fill="none"/>
<path d="M244 246Q251 187 310 185Q369 182 376 244L404 258Q318 242 218 259Z" fill="url(#iron)"/>
<path d="M248 231L374 231L377 245H244Z" fill="#835329"/>
<path d="M154 369Q93 397 114 516L177 586L211 550L183 495L202 395ZM439 377Q487 395 481 484L416 509L399 455L396 401Z" fill="#233c63"/>
<path d="M118 517L172 490L210 547L169 579ZM475 481L431 506L397 455L436 430Z" fill="url(#tan)"/>
<use href="#pick" transform="translate(533 337) rotate(55) scale(-1.39 1.39)"/>
<path d="M183 569L189 535L216 527L239 557L230 588L213 598ZM360 459L364 417L391 409L418 442L412 468L384 477Z" fill="#4b3328"/>
<use href="#load" transform="translate(799 381) scale(1.35)"/>
<use href="#pick" transform="translate(1178 308) rotate(20) scale(1.45)"/>
</g>
<g font-size="18" letter-spacing="2"><text x="65" y="906">01   /   TWO-HAND CARRY</text>
<text x="682" y="906">02   /   PILE FRAME</text><text x="964" y="906">03   /   PICK + ADZE</text></g>
<text x="54" y="967" font-size="23">Open face • linen collar • cross on hardened leather • turned cuffs • tall boots</text>
<text x="1388" y="967" font-size="20" text-anchor="end">WEST    /    V2</text>
</g></svg>"""

if __name__ == "__main__":
    (Path(sys.argv[1]) / "PioneerDesign.svg").write_text(SVG, encoding="utf8")
