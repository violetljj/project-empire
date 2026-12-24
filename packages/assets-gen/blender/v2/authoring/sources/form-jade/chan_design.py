"""Field study • python chan_design.py F:/Atelier/Jade"""

from math import sin, cos, pi
from pathlib import Path
from sys import argv

mala = "".join(
    f'<circle cx="{115 * cos(a):.1f}" cy="{260 + 139 * sin(a):.1f}" r="{10 if i % 6 else 13}" fill="{("#462220" if i % 6 else "#c88c36")}"/>'
    for i in range(19)
    for a in [i * pi / 18]
)
design = (
    """<svg xmlns="http://www.w3.org/2000/svg" width="1460" height="1050" viewBox="0 0 1460 1050">
<rect width="1460" height="1050" fill="#f4edd9"/>
<path d="M60 65H1400M60 990H1400M707 83V966" stroke="#af966b"/>
<g transform="translate(418 20)" stroke-linejoin="round" stroke-linecap="round" stroke="#35262a" stroke-width="3">
<circle cx="-28" cy="355" r="244" fill="#ecdfbc" stroke="none"/>
<ellipse cx="-40" cy="919" rx="262" ry="19" fill="#d5c9b3" stroke="none"/>
<path fill="#342c2b" d="M-78 811L-80 873Q-140 902-124 920H-39L-31 807M60 800L52 915H134Q144 894 101 879L97 815"/>
<path fill="#d08b42" d="M-106 246L-147 292L-87 442L-138 862Q-56 839 27 872L118 848L83 415L115 250L49 190L-54 194Z"/>
<path fill="#efe0b8" d="M-54 194L68 355L95 339L-23 180ZM62 194L-86 386L-107 362L35 175Z"/>
<path fill="#af5b30" d="M-72 432L-92 779L-41 574L-27 839L-3 463L12 770L75 832L54 526Z" stroke="none"/>
<path fill="#e2a04c" d="M-88 217Q-140 215-160 324L-203 308L-230 425L-130 504L-83 453L-76 358M80 217Q126 206 146 278L199 434L177 541L103 508L105 362"/>
<path fill="#285464" d="M-219 316L-183 301L-145 418L-163 448L-234 403ZM113 442L204 421L210 473L117 522Z"/>
<path fill="#bf865e" d="M130 519L144 570L169 577L181 563L183 493Z"/>
<path fill="#265565" d="M-122 712L-93 395Q47 311 45 197Q123 190 139 287L99 348L126 759Q-6 830-122 712Z"/>
<path fill="#213d48" stroke="none" d="M-32 464L103 341L84 512L-40 538ZM-83 595L-46 552L-57 727L-100 697ZM24 657L112 616L116 743L40 775Z"/>
<path stroke="#c69544" stroke-width="5" fill="none" d="M-90 495Q13 460 110 338M-46 545L98 492M-91 587L-41 579M-54 719L38 715M25 633L111 610M-26 344L-59 743M43 274L39 787"/>
<path stroke="#b83c24" stroke-width="21" fill="none" d="M47 204Q49 310-91 393L-119 713Q-9 824 125 758"/>
<path stroke="#dfb456" stroke-width="4" fill="none" d="M58 201Q60 319-83 402L-110 710Q-9 810 121 750"/>
<circle cx="78" cy="252" r="23" fill="#d7a343"/><circle cx="78" cy="252" r="10" fill="#1a635c"/>
<path fill="#c79066" d="M-46 160Q-60 79-2 76Q50 74 43 152L33 183L13 209H-10L-38 182Z"/>
<path fill="#a47953" d="M-43 124Q-37 76 2 77Q36 78 42 117Q6 88-43 124Z" stroke="none"/>
<path fill="#d2c5ad" d="M-39 138Q-21 129-8 146Q-25 140-39 138ZM8 146Q19 131 38 136Q21 144 8 146Z"/>
<path fill="none" d="M-30 150L-14 152M10 152L24 150M-11 184Q-4 180 11 183M-3 150L-7 170L2 170"/>
"""
    + mala
    + """
<path fill="#15756d" d="M-12 415L0 397L12 415L0 440Z"/>
<g transform="translate(-222 102)">
<rect x="-7" y="41" width="14" height="774" fill="#743924"/>
<g id="staff">
<g stroke="#bc8231" fill="none" stroke-width="11">
<path d="M0 43Q-89 27-44-19L0-60L44-19Q89 27 0 43Z"/>
<path d="M0 43V-62"/>
<g stroke-width="6"><ellipse cx="-59" cy="24" rx="17" ry="28"/><ellipse cx="-46" cy="42" rx="15" ry="24"/><ellipse cx="-28" cy="53" rx="12" ry="21"/>
<ellipse cx="59" cy="24" rx="17" ry="28"/><ellipse cx="46" cy="42" rx="15" ry="24"/><ellipse cx="28" cy="53" rx="12" ry="21"/></g>
</g>
<path fill="#26756e" d="M0-89L12-66L0-45L-12-66ZM0-27L16-3L0 23L-16-3Z"/>
<path fill="#c99440" d="M-20 39L0 50L20 39L12 79L-12 79Z"/>
<path fill="#b23524" d="M-10 80H10V115H-10Z"/>
</g></g>
<path fill="#ca8f6a" d="M-194 318L-225 293L-246 299L-244 343L-217 353L-190 342Z"/>
<path d="M-245 309L-224 314M-245 323L-222 326M-245 337L-226 339"/>
</g>
<g fill="#302c28" font-family="Microsoft YaHei">
<text x="780" y="142" fill="#a93520" font-size="22" letter-spacing="5">玄曜皇朝    /    僧侣</text>
<text x="775" y="261" font-size="103" font-family="SimSun" font-weight="bold">六环行者</text>
<text x="784" y="323" font-size="25">行过一程风雪，杖头仍有余音。</text>
<use href="#staff" transform="translate(933 571) scale(2.05)" stroke="#35262a" stroke-width="2"/>
<g font-size="22">
<text x="1138" y="480">锡杖 / 六环</text>
<text x="1138" y="533">莲座藏玉，朱绳束口</text>
<text x="1138" y="636">福田 / 间色</text>
<text x="1138" y="689">偏袒右肩，串珠垂胸</text>
</g>
<path stroke-width="50" stroke="#d28e43" d="M790 893H930"/><path stroke-width="50" stroke="#265565" d="M930 893H1070"/>
<path stroke-width="50" stroke="#ad3826" d="M1070 893H1210"/><path stroke-width="50" stroke="#46302a" d="M1210 893H1350"/>
<text x="65" y="1027" font-size="16" letter-spacing="5">JADE    /    FIELD STUDIES       •       CHAN</text>
</g></svg>"""
)

if __name__ == "__main__":
    (Path(argv[1]) / "ChanDesign.svg").write_text(design, encoding="utf8")
