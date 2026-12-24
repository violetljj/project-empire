"""Lian / Red swell — flat pattern and mechanical stations before cutting."""

import os
from pathlib import Path

plate = """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1540" height="1050" viewBox="0 0 1540 1050">
<defs>
 <linearGradient id="iron"><stop stop-color="#101926"/><stop offset=".41" stop-color="#475669"/><stop offset=".67" stop-color="#223140"/><stop offset="1" stop-color="#101a25"/></linearGradient>
 <linearGradient id="sleeve"><stop stop-color="#0f2b46"/><stop offset=".66" stop-color="#236e91"/><stop offset="1" stop-color="#132839"/></linearGradient>
 <pattern width="24" height="28" id="scale" patternUnits="userSpaceOnUse"><path fill="url(#iron)" d="M0 0H24V22L12 28L0 22Z" stroke="#14151e"/><path d="M0 22L12 27L24 22" stroke="#af4635" fill="none" stroke-width="2"/><circle fill="#eab362" cx="12" cy="17" r="2"/></pattern>
 <g id="sun" stroke="#cd9d58" stroke-width="4"><path fill="#181e29" d="M0 -33L32 0L0 33L-32 0Z"/><circle r="18" fill="#ab3327"/><circle r="9" fill="#eab362"/></g>
 <g id="half" stroke="#151d24" stroke-width="3" stroke-linejoin="round">
 <path fill="#323943" d="M0 585L124 581L168 785L139 916L63 916L49 766L0 673Z"/>
 <path fill="#211b1b" d="M54 766L166 768L156 897Q224 911 208 939H65Z"/>
 <path d="M59 790L162 791M63 861L155 864" fill="none" stroke="#b54a31" stroke-width="10"/>
 <path fill="url(#iron)" d="M84 759L137 772L123 876L91 870Z" stroke="#cd9d58"/>
 <path fill="url(#sleeve)" d="M0 476L110 475L176 683L28 702L0 659Z" stroke="#a73124" stroke-width="7"/>
 <path fill="url(#scale)" d="M32 507L121 510L158 637L63 649Z" stroke="#c99e55"/>
 <path fill="url(#sleeve)" d="M92 280L154 276L194 433L150 496L102 423Z"/>
 <path fill="url(#scale)" d="M76 263Q135 240 158 290L189 353L96 366Z" stroke="#a23929" stroke-width="6"/>
 <path fill="url(#iron)" d="M57 255L101 245L169 283L190 305L84 305Z" stroke="#c79d58"/>
 </g>
 <g id="stock" stroke="#201b1a" stroke-linejoin="round" stroke-width="3">
 <path fill="#6b3722" d="M-108 -24L-52 -56H424V-18H49L-32 -9L-91 14Z"/>
 <path fill="#392423" d="M162 -16L159 58H185L187 -16Z"/>
 <path fill="#933423" stroke="#d79d50" stroke-width="6" d="M69 -74V-146L351 -144L365 -75Z"/>
 <path d="M92 -137V-78M326 -139V-77M71 -99H357" fill="none" stroke="#2b2021" stroke-width="9"/>
 <path d="M5 -63H394L455 -63" stroke="#e0b678" stroke-width="6"/><path fill="#1e2b34" d="M398 -74L465 -63L398 -54Z"/>
 <path d="M0 56V-71L98 -172L196 -170" stroke="#bd8c4d" fill="none" stroke-width="13"/>
 <path d="M0 52V-17" stroke="#251d19" stroke-width="21"/>
 <circle r="17" cy="-39" fill="#e8aa58"/><circle cy="-39" r="7" fill="#24282e"/>
 <use xlink:href="#sun" transform="translate(210 -108) scale(.74)"/>
 </g>
</defs>
<rect width="1540" height="1050" fill="#e8dfcb"/>
<circle cx="362" cy="416" r="268" fill="#c5bca5" opacity=".42"/>
<path d="M50 98H1490M740 126V936M50 967H1490" stroke="#ab8954"/>
<g fill="#202938" font-family="Microsoft YaHei,serif"><text x="46" y="75" font-size="43" letter-spacing="5">玄曜皇朝　玄甲连弩兵</text>
<text x="1218" y="72" font-size="25" letter-spacing="6">LIAN　 /　 03</text>
<text x="796" y="166" font-size="30">三槽、单弦、同步发机</text>
<text x="798" y="218" font-size="21">榆木弩床 · 上置朱匣 · 铜枢联杆 · 角木复弓</text>
<text x="798" y="753" font-size="31">赤潮纹　/　校场玄甲</text>
<text x="798" y="813" font-size="22">盔缨逆卷，宽檐压眉。双叠披膊，金钉朱绦收札。</text>
<text x="798" y="861" font-size="22">团日纹贯穿眉心、掩膊、匣与束带。</text>
<text x="798" y="907" font-size="22">左手托弩，右手压杆，再提臂贴腮。</text>
<text x="52" y="1017" font-size="20" letter-spacing="6">FORM II　　 /　　 JADE　　 /　　 CLOUD &amp; THUNDER</text></g>
<use xlink:href="#stock" transform="translate(980 465) scale(1.04)"/>
<path d="M980 523A99 99 0 0 0 1054 489" fill="none" stroke="#9f331b" stroke-dasharray="6 4" stroke-width="3"/>
<g stroke="#17232b" fill="url(#iron)" stroke-linejoin="round" stroke-width="3">
<path d="M903 602L998 625L1070 604L1120 593L1170 604L1242 625L1337 602L1234 643L1120 619L1006 643Z"/><path d="M903 602L1120 683L1337 602" fill="none"/>
<path d="M1109 573H1131V697H1109Z" fill="#aa4330"/>
<ellipse cx="359" cy="936" rx="227" ry="14" fill="#b8a889" stroke="none"/>
<use xlink:href="#half" transform="translate(356 0)"/><use xlink:href="#half" transform="translate(356 0) scale(-1 1)"/>
<path d="M250 276L350 245L461 276L460 510H254Z" fill="url(#scale)"/>
<path d="M241 270L324 333L467 265L418 251L358 266L299 249Z" fill="url(#sleeve)" stroke="#b9452a" stroke-width="8"/>
<path d="M251 493H462V525H251Z" fill="#502620"/><use xlink:href="#sun" x="356" y="510"/>
<path d="M308 179H395V230L365 264L328 244Z" fill="#b0744a"/>
<path d="M311 210L335 214M352 214L379 206M337 238L357 236" fill="none" stroke="#251d1a" stroke-width="6"/>
<path d="M295 193Q301 136 350 131Q414 131 420 186L469 208L355 194L245 203Z" stroke="#bd894a" stroke-width="6"/>
<path d="M291 203L315 198L322 246L296 253ZM385 199L418 201L408 255L379 243Z" fill="url(#scale)"/>
<path d="M348 141Q390 78 511 138Q437 116 383 148L466 136Q395 147 363 169Z" fill="#b3241a" stroke="none"/>
<use xlink:href="#sun" transform="translate(345 176) scale(.58)"/>
<g transform="translate(245 426) rotate(8) scale(.83 .74)">
<path d="M361 -234L406 -153L437 -63L426 52L367 156L396 38L399 -65L388 -147Z"/><path d="M362 -233L9 -62L367 156" fill="none"/>
<use xlink:href="#stock"/></g>
<path d="M165 404L233 421L241 479L161 466ZM395 428L528 389L533 462L389 485Z" stroke="#c58c40"/>
<path d="M228 413L260 410L272 454L240 468L225 458ZM367 437L401 434L402 480L370 485Z" fill="#573022"/>
</g></svg>"""

if __name__ == "__main__":
    path = Path(os.getenv("EMPIRE_ATELIER", "F:/Atelier")) / "Jade"
    path.mkdir(parents=True, exist_ok=True)
    (path / "LianDesign.svg").write_text(plate, encoding="utf8")
