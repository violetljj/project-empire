"""Herald Pike • preproduction colour and pattern sheet. Argument: output SVG."""

import sys
from pathlib import Path

sheet = """<svg xmlns="http://www.w3.org/2000/svg" width="1420" height="1040" viewBox="0 0 1420 1040">
<defs>
<linearGradient id="steel"><stop stop-color="#334158"/><stop offset=".33" stop-color="#94a5b5"/><stop offset=".54" stop-color="#faf9f1"/><stop offset=".74" stop-color="#74859a"/><stop offset="1" stop-color="#283853"/></linearGradient>
<linearGradient id="silk"><stop stop-color="#142744"/><stop offset=".24" stop-color="#245187"/><stop offset=".54" stop-color="#336daa"/><stop offset=".74" stop-color="#1e4376"/><stop offset="1" stop-color="#122842"/></linearGradient>
<path id="cross" d="M-40 -89Q0 -80 40 -89L15 -15L89 -40Q80 0 89 40L15 15L40 89Q0 80 -40 89L-15 15L-89 40Q-80 0 -89 -40L-15 -15Z" fill="#fff3d9"/>
<g id="flag">
<path d="M-13 -29L0 -56L13 -29L0 -7Z" fill="#f6ce76" stroke="#b78a49" stroke-width="4"/>
<path d="M0 -10V367 M-17 0H290" stroke="#975426" stroke-width="12"/>
<path d="M0 -10V367 M-17 0H290" stroke="#efbf65" stroke-width="4"/>
<path d="M11 3H269L282 336L141 254L11 336Z" fill="url(#silk)" stroke="#d7a34d" stroke-width="7"/>
<path d="M29 5V306L141 233L261 306L252 5Z" fill="none" stroke="#e7b165" stroke-width="3"/>
<path d="M35 128L140 26L244 128L140 230Z" stroke="#dca64d" stroke-width="7" fill="none"/>
<use href="#cross" transform="translate(140 128) scale(.89)"/>
<path d="M140 107L161 128L140 149L119 128Z" fill="#bd7829"/>
<path d="M11 328V376 M281 332L290 383 M289 0Q320 72 296 158" fill="none" stroke="#c78c36" stroke-width="8"/>
</g>
<g id="blade">
<path d="M0 0L-19 109L-11 145L-8 166V227H8V166L11 145L19 109Z" fill="url(#steel)"/>
<path d="M0 27V152L-8 109Z" fill="#4a586b"/>
<path d="M-8 188Q-45 189 -48 149L-21 168L0 171L21 168L48 149Q45 189 8 188Z" fill="#d6a457" stroke="#83572f" stroke-width="2"/>
<path d="M-10 198H10 M-10 223H10" stroke="#ac783a" stroke-width="8"/>
</g></defs>
<rect width="1420" height="1040" fill="#f1e9d7"/>
<path d="M42 48H1378V994H42Z M768 48V994" stroke="#baa476" fill="none"/>
<circle cx="390" cy="534" r="320" stroke="#daccae" stroke-width="28" fill="none"/>
<path d="M62 320H741 M62 594H741 M62 945H741" stroke="#baa476" stroke-dasharray="5 8"/>
<ellipse cx="365" cy="940" rx="231" ry="18" fill="#c5bba4"/>
<g transform="translate(457 150) rotate(8) scale(.89)"><use href="#flag"/><path d="M0 355V528" stroke="#71351d" stroke-width="13"/></g>
<path d="M165 214V946" stroke="#573423" stroke-width="14"/><path d="M165 214V946" stroke="#a26840" stroke-width="5"/>
<use href="#blade" transform="translate(165 72) scale(.77)"/>
<g transform="translate(384 0)" stroke-linejoin="round">
<path d="M-64 543L-79 753L-104 898L-134 935H-55L-18 766L2 673L32 781L49 939H130L96 891L91 754L76 552Z" fill="#412b22"/>
<g id="half">
<path d="M24 788L94 752L101 778L29 816Z M32 836L99 805L101 825L36 853Z" fill="#805536"/>
</g><g><path d="M68 444Q135 452 128 553L167 666L113 692L62 568Z" fill="url(#steel)"/>
<path d="M117 685L171 665L180 728L143 750Z" fill="#7b472a"/>
</g>
<use href="#half" transform="scale(-1 1)"/>
<path d="M-104 443L-2 396L104 443L65 590L107 736L19 758L0 661L-19 758L-107 736L-65 590Z" fill="url(#silk)" stroke="#c08639" stroke-width="6"/>
<path d="M-95 703L-25 724 M25 724L95 703 M-81 511L0 569L81 511" stroke="#faedcf" stroke-width="14" fill="none"/>
<path d="M-77 596H77 M-63 592L89 441" stroke="#52321f" stroke-width="20"/>
<path d="M-16 583H16V607H-16Z" fill="none" stroke="#dea756" stroke-width="4"/>
<path d="M-126 466L-99 414L-52 396H52L99 414L126 466L98 496L23 456L0 500L-23 456L-98 496Z" fill="url(#steel)" stroke="#bb8740" stroke-width="6"/>
<use href="#cross" transform="translate(0 517) scale(.32)"/>
<path d="M-45 344H45V414L0 454L-45 414Z" fill="#25364c"/>
<path d="M-32 353H32L26 400L0 422L-26 400Z" fill="#c37e54"/>
<path d="M-33 367L-7 373 M33 367L7 373" stroke="#35231e" stroke-width="6"/>
<path d="M-33 383L0 399L33 383L28 413L0 443L-28 413Z" fill="#a67c51"/>
<path d="M-42 394Q-17 376 0 386Q17 376 42 394L13 396L0 391L-13 396Z" fill="#ebcf9f"/>
<path d="M-49 357Q-54 306 0 275Q54 306 49 357L0 363Z" fill="url(#steel)" stroke="#926834" stroke-width="4"/>
<path d="M-47 352L0 357L47 352 M0 357V277" stroke="#d0a04b" stroke-width="9" fill="none"/>
<path d="M-98 439L-143 502L-159 544L-204 515L-223 550L-145 597L-99 571L-68 466Z" fill="url(#steel)" stroke="#b08040" stroke-width="4"/>
<rect x="-241" y="510" width="49" height="51" rx="14" fill="#82472b"/>
<path d="M-239 524H-208 M-239 535H-208 M-239 546H-208" stroke="#4a281c" stroke-width="4"/>
</g>
<g font-family="Georgia, Microsoft YaHei" fill="#203651">
<text x="814" y="113" font-size="22" letter-spacing="6">ROYAL STANDARD   /   III</text>
<text x="809" y="183" font-size="49">圣盾王国 · 长枪掌旗兵</text>
<text x="814" y="227" font-size="21" fill="#965f30">旌旗下的老兵    ·    燕尾军旗与双翼枪</text>
<path d="M816 260H1330" stroke="#c3a26f"/>
<use href="#blade" transform="translate(921 300) scale(1.5)"/>
<use href="#flag" transform="translate(1060 337) scale(.82)"/>
<text x="817" y="723" font-size="24">01　翼枪</text><text x="1058" y="723" font-size="24">02　背架军旗</text>
<text x="817" y="765" font-size="18">锻银脊，双翼作止挡。</text><text x="1058" y="765" font-size="18">金菱十字，双穗压尾。</text>
<text x="817" y="841" font-size="23">靛蓝罩袍 · 象牙折纹 · 锥顶开面盔</text>
<path d="M814 917H912" stroke="#1c3f6e" stroke-width="60"/>
<path d="M919 917H1017" stroke="#fff7df" stroke-width="60"/>
<path d="M1024 917H1122" stroke="#cf994a" stroke-width="60"/>
<path d="M1129 917H1227" stroke="#6f8699" stroke-width="60"/>
<path d="M1234 917H1332" stroke="#673d27" stroke-width="60"/>
</g></svg>"""

if __name__ == "__main__":
    Path(sys.argv[1]).write_text(sheet, encoding="utf8")
