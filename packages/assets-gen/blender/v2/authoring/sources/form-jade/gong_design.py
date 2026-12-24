"""燕回 — draw study, uniform, and tucked siyahs."""

import os
from pathlib import Path

svg = """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1560" height="1040" viewBox="0 0 1560 1040">
<defs>
 <linearGradient id="indigo"><stop stop-color="#162838"/><stop offset=".45" stop-color="#216182"/><stop offset="1" stop-color="#163249"/></linearGradient>
 <pattern id="rows" width="18" height="26" patternUnits="userSpaceOnUse">
 <path fill="#202934" stroke="#101b23" d="M0 0H18V20L9 26L0 20Z"/><path d="M0 20L9 26L18 20" stroke="#ae4330" stroke-width="3" fill="none"/><circle r="1.9" fill="#deb064" cx="9" cy="17"/></pattern>
 <path id="star" d="M0 -28L5 -12L15 -15L12 -5L28 0L12 5L15 15L5 12L0 28L-5 12L-15 15L-12 5L-28 0L-12 -5L-15 -15L-5 -12Z" fill="#dfb468"/>
 <g id="leg" stroke="#1f2125" stroke-width="4"><path fill="#3b3b44" d="M0 580H100L129 721L119 897L61 904L40 735L0 674Z"/><path fill="#342523" d="M57 901L41 745L128 740L119 901Q180 912 166 938H56Z"/><path stroke="#b83b23" stroke-width="10" d="M48 774L123 768M55 861L120 856"/><path d="M47 765L124 758M59 909L134 905" stroke="#b99155" stroke-width="5"/></g>
 <g id="upper" stroke-linejoin="round"><path d="M0 0C26 -117 -143 -203 -75 -315L-35 -356L-45 -391" stroke="#1c2129" stroke-width="18"/><path d="M0 0C26 -117 -143 -203 -75 -315L-35 -356L-45 -391" stroke="#ad3924" stroke-width="12"/><path d="M-76 -313L-35 -356L-45 -391" stroke="#d6a25c" stroke-width="10"/><path stroke="#dfb468" stroke-width="6" d="M-88 -310L-69 -300M-94 -297L-74 -288M-27 -91L-8 -99"/></g>
</defs>
<rect width="1560" height="1040" fill="#eae2cf"/>
<circle cx="356" cy="383" r="301" fill="#d9cfbb"/>
<path d="M48 958H1512M693 47V931" fill="none" stroke="#978770"/>
<g transform="translate(337 0)">
<use xlink:href="#leg"/><use xlink:href="#leg" transform="scale(-1 1)"/>
<g stroke="#1d2126" stroke-width="4" stroke-linejoin="round">
<path d="M-67 581L-175 225L-99 197L22 545Z" fill="#692e1a"/>
<path d="M-163 224L-206 123M-143 210L-178 108M-120 210L-153 116" stroke="#6b412a" stroke-width="7"/>
<path d="M-188 169L-206 123M-158 161L-178 108M-135 172L-153 116" stroke="#eee3c8" stroke-width="14"/>
<path fill="#121921" d="M-42 213Q-78 116 -30 109Q-56 60 -8 49Q38 39 30 100Q75 124 41 211Z"/>
<path d="M-27 103L17 95L-59 222L-123 263L-97 204Z" fill="#9e2819" stroke="none"/>
<path d="M-75 107L72 81" stroke="#c49a55" stroke-width="9"/>
<use xlink:href="#star" transform="translate(59 84) scale(.69)"/>
<path fill="#d39f80" d="M-48 164Q-40 155 -23 128Q-9 148 42 159L35 200L8 229H-7L-39 203Z"/>
<path d="M-33 178L-11 180M10 180L31 177M-33 169L-14 170M14 170L33 168" fill="none"/>
<path d="M-10 207L9 207" stroke="#993423"/>
<path d="M-57 215L-122 272L-163 470L-178 573L-141 597L-87 419L93 416L143 486L228 484L223 430L173 412L131 276L55 215Z" fill="url(#indigo)"/>
<path d="M-106 414L-152 436L-178 552L-137 565ZM149 423L216 425L214 482L147 480Z" fill="url(#rows)"/>
<path fill="#422e25" d="M-173 544L-137 556L-133 585L-158 615L-183 596ZM212 427L254 431L248 479L211 483Z"/>
<path fill="url(#indigo)" stroke="#a53a29" stroke-width="8" d="M-76 471L-137 689L-23 718L0 646L23 718L138 689L79 472Z"/>
<path fill="url(#rows)" d="M-78 503L-129 659L-61 674L-25 508ZM75 506L128 659L62 674L28 507Z"/>
<path fill="url(#rows)" d="M-105 309L-72 484H78L106 309L0 348Z"/>
<path stroke="#9f3423" stroke-width="20" d="M-58 229L39 326M52 233L-47 333"/>
<path stroke="#d0a55c" stroke-width="5" d="M-54 240L36 330M55 232L-46 334"/>
<path d="M-147 344Q-159 260 -72 252L-82 361Z" fill="url(#rows)"/>
<path d="M-82 467H81V506H-82Z" fill="#392623" stroke="#97402b"/>
<use xlink:href="#star" transform="translate(0 485)"/>
</g>
<g transform="translate(247 450)" fill="none">
<use xlink:href="#upper"/><use xlink:href="#upper" transform="scale(1 -1)"/>
<path d="M-45 -389V389" stroke="#866435" stroke-width="2"/><path d="M0 -36V34" stroke="#503629" stroke-width="22"/></g></g>
<g font-family="Microsoft YaHei, sans-serif" fill="#222b32">
<text x="756" y="126" font-size="68" font-weight="700">燕 回</text><text x="1000" y="122" font-size="31">玄曜皇朝   ·   弓箭手</text>
<text x="756" y="180" font-size="21" letter-spacing="5">SWALLOW   /   HORN BOW     +     SILK</text>
<g transform="translate(1371 525) scale(.74)" fill="none">
<use xlink:href="#upper"/><use xlink:href="#upper" transform="scale(1 -1)"/>
<path d="M-45 -389L-393 -17L-45 389" stroke="#806538" stroke-width="4"/>
<path d="M-393 -17H149" stroke="#572b1f" stroke-width="8"/>
<path d="M-370 -17H-308" stroke="#a84123" stroke-width="14"/>
<path d="M150 -17L111 -29V-5Z" fill="#172432"/>
<path d="M-410 -58L-473 -97L-510 -28L-482 68L-417 60L-407 -8L-385 -17Z" fill="#d19c74"/>
<path d="M-403 11L-518 97L-712 1L-414 -11M-517 97L-209 6L-15 17" stroke="#1a4965" stroke-width="42" stroke-linejoin="round"/>
<path d="M-428 -10L-396 -17L-438 -40M-15 19L7 18" stroke="#572b1f" stroke-width="29"/>
</g>
<g font-size="24"><text x="760" y="282">横簪高髻   /   燕尾朱绦</text>
<text x="760" y="339">右衽窄袖   /   半肩轻札</text>
<text x="760" y="741">角弓   /   弓梢反曲，牛筋缠把</text>
<text x="760" y="792">贴腮引满   →   过肩撒放</text></g>
<path d="M760 846H1482" stroke="#b0a082"/>
<path d="M760 897H925" stroke="#202934" stroke-width="39"/>
<path d="M944 897H1109" stroke="#a43b2a" stroke-width="39"/>
<path d="M1128 897H1293" stroke="#c49a55" stroke-width="39"/>
<path d="M1312 897H1477" stroke="#225d80" stroke-width="39"/>
<text x="50" y="1004" font-size="20" letter-spacing="4">JADE  /  FIELD STUDIES      •      GONG</text>
</g></svg>"""
path = Path(os.environ.get("EMPIRE_ATELIER", "F:/Atelier")) / "Jade"
path.mkdir(exist_ok=True)
(path / "GongDesign.svg").write_text(svg, encoding="utf8")
