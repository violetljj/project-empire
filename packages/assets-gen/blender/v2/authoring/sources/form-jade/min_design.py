"""Min — field study. python min_design.py [atelier_root]"""

import sys
from pathlib import Path

sheet = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1500 1060" width="1500" height="1060">
<rect width="1500" height="1060" fill="#efe6d3"/>
<path d="M70 70H1430M667 95V970M70 995H1430" stroke="#a89475"/>
<circle cx="334" cy="320" r="220" fill="#e8dbc1"/>
<g transform="translate(350,97)" stroke="#282627" stroke-width="3" stroke-linejoin="round">
<ellipse cx="0" cy="850" rx="203" ry="22" stroke="none" fill="#ccbfa7"/>
<g id="leg">
<path fill="#282627" d="M-98 747L-130 810Q-163 820-162 847Q-113 861-58 841L-57 768Z"/>
<path fill="none" stroke="#c59953" stroke-width="8" d="M-159 844Q-112 854-60 839"/>
<path fill="#bbb096" d="M-34 611L-111 588L-121 724L-108 781L-63 789L-52 734Z"/>
<path fill="none" stroke="#654438" stroke-width="8" d="M-110 627L-55 703L-112 762M-47 632L-115 699L-65 763"/>
<path fill="#404e59" d="M-2 355L-104 386L-122 586L-104 601L-116 620L-33 636L-27 590L-10 505L11 477Z"/>
</g>
<use href="#leg" transform="scale(-1,1) translate(-9,0)"/>
<g id="arm">
<path fill="#a0674a" d="M-152 263L-110 281L-108 420L-102 457L-127 485L-157 477L-167 429Z"/>
<path fill="#bea884" d="M-67 141Q-136 134-153 212L-147 251L-171 281L-159 324L-93 326L-81 232Z"/>
<path fill="#f1dcb5" d="M-170 282L-95 301L-93 331L-163 319Z"/>
<path fill="#275978" d="M-156 206L-94 218L-105 252L-162 239Z"/>
</g>
<use href="#arm" transform="scale(-1,1)"/>
<path fill="#285773" d="M-68 300L-124 460L-18 482L95 458L89 315Z"/>
<path fill="#dfc69e" d="M-103 142L-42 126L48 127L106 158L87 238L94 319L121 451L-41 468L-90 305Z"/>
<path fill="#b23423" d="M-95 161L-48 123L87 303L62 319L-57 181Z"/>
<path fill="#285773" d="M-87 147L-50 126L78 300L65 302Z"/>
<path fill="#275978" d="M94 156L42 118L-97 293L-74 324Z"/>
<path stroke="#af3525" stroke-width="9" fill="none" d="M55 125L-88 307L-40 467L122 451"/>
<path fill="#285773" d="M-93 293L-98 337Q0 366 92 342L94 294Q4 323-93 293Z"/>
<path fill="#ac3423" d="M-99 313L94 322L92 333L-100 325Z"/>
<path fill="#275978" d="M-85 317L-140 417L-98 395L-112 486L-76 469L-62 323Z"/>
<circle cx="-72" cy="324" r="15" fill="#ac3423"/>
<path fill="#a96d4e" d="M-40 55L41 49L30 113L6 134L-13 130L-39 102Z"/>
<path fill="#282627" d="M-45 91L-47 37L-13 13L-25-8Q1-34 20-7L16 12L47 37L39 100L28 53L-30 54Z"/>
<path fill="#285773" d="M-51 36Q-13 12 50 30L46 59Q-17 52-51 69Z"/>
<path fill="#b8321d" d="M-51 60L49 51L47 58L-51 69Z"/>
<path fill="#285773" d="M47 38Q120 66 114 143L70 93L89 140L45 107Z"/>
<path d="M-30 81L-6 87L-23 87ZM8 85L30 78L19 86ZM-8 110L13 109" fill="#332522"/>
<g transform="translate(-141,443) rotate(-49)">
<path d="M-8 48V-88H8V48Z" fill="#64381e"/>
<path fill="#a23722" d="M-12-44H12V-60H-12Z"/>
<path fill="#5c707b" d="M-7-80L-17-209Q-2-218 55-184L32-182Q17-113 25-93L8-77Z"/>
<path d="M51-186L30-180Q17-114 25-93L12-88Q7-136 20-191Z" fill="#dfdfd7" stroke="none"/>
</g></g>
<g font-family="Microsoft YaHei" fill="#22272a">
<text x="724" y="148" letter-spacing="6" font-size="24" fill="#a52d1d">玄曜皇朝   /   乡 勇</text>
<text x="716" y="270" font-size="94" font-family="SimSun" font-weight="bold">割禾人</text>
<text x="729" y="333" font-size="25">布带还系着田里的泥，刀却已开了刃。</text>
<g transform="translate(771,543) rotate(-9)">
<path d="M12-14Q32 0 269-13L271 16Q121 11 12 25Q-7 4 12-14Z" fill="#75452a"/>
<path d="M189-17H232V22H189Z" fill="#b23824"/>
<path d="M256-16L490-47Q525-41 588 96L540 65Q384 50 289 74L255 17Z" fill="#344854" stroke="#282627" stroke-width="3"/>
<path d="M570 78L546 52Q405 26 281 63L289 74Q384 50 540 65Z" fill="#b6c5c8"/>
<path d="M301-2L485-25" stroke="#899da7" stroke-width="6"/>
<circle cx="174" cy="3" r="5" fill="#c49159"/>
</g>
<g font-size="24">
<text x="732" y="675">柴刀   /   弧口钩尖，短柄缠朱绳</text>
<text x="732" y="743">短褐   /   交领右衽，卷袖露臂，绑腿麻履</text>
<text x="732" y="811">队色   /   裹巾、襟带、袖绊与腰封</text></g>
<path d="M730 901H890" stroke="#dbc199" stroke-width="55"/>
<path d="M890 901H1050" stroke="#b23824" stroke-width="55"/>
<path d="M1050 901H1210" stroke="#285773" stroke-width="55"/>
<path d="M1210 901H1370" stroke="#35434d" stroke-width="55"/>
<text x="70" y="1032" font-size="17" letter-spacing="4">JADE  /  FIELD STUDIES      •      MIN</text></g></svg>"""
if __name__ == "__main__":
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "F:/Atelier") / "Jade"
    root.mkdir(parents=True, exist_ok=True)
    (root / "MinDesign.svg").write_text(sheet, encoding="utf8")
