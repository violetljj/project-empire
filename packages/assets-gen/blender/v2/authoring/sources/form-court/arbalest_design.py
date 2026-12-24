"""Arbalest, hand-drawn costume sheet and top view of the loaded stock."""

import os
from pathlib import Path

SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="1500" height="1040">
<defs>
<linearGradient id="leather"><stop stop-color="#51311f"/><stop offset=".5" stop-color="#9b5532"/><stop offset="1" stop-color="#533123"/></linearGradient>
<linearGradient id="steel"><stop stop-color="#435061"/><stop offset=".47" stop-color="#e8ded1"/><stop offset="1" stop-color="#545761"/></linearGradient>
<linearGradient id="blue" x2=".9" y2=".8"><stop stop-color="#405990"/><stop offset="1" stop-color="#14264c"/></linearGradient>
<path id="cross" d="M-33 -13L-5 -5 -13 -33H13L5 -5 33 -13V13L5 5 13 33H-13L-5 5 -33 13Z" fill="#f9edcf" stroke="#d7a45b"/>
<path id="boot" d="M0 0L84 0L72 136L87 169H-17V153L11 136Z" fill="url(#leather)"/>
<g id="bow"><path d="M-68 -19L361 -27L389 15L-71 22Z" fill="url(#leather)"/><path d="M369 -20Q490 -7 374 17" fill="none" stroke="#535059" stroke-width="10"/>
<path d="M307 -254Q350 -237 377 -35L379 40Q353 222 307 254Q344 194 343 31V-31Q341 -187 307 -254Z" fill="url(#steel)"/>
<path d="M308 -253L76 0L308 252" stroke="#523f31" fill="none" stroke-width="5"/><path d="M81 0H404" stroke="#d6ad64" stroke-width="10"/>
<path d="M414 0L383 -13V13Z" fill="url(#steel)"/><path d="M95 -3L71 -13L104 -14L126 -3M95 3L71 13L104 14L126 3" fill="#26416e"/>
<path d="M121 -26V26M131 -26V26M299 -30V30M309 -30V30" stroke="#d4a057" stroke-width="6"/>
<circle cx="29" r="26" fill="#b78440"/><path d="M30 -4L-18 -64H-57" fill="none" stroke="#653c24" stroke-width="10"/></g></defs>
<rect width="100%" height="100%" fill="#f5eedf"/>
<path d="M48 107H1452M48 976H1452M747 130V951" stroke="#b3936a" fill="none"/>
<g fill="#162e52" font-family="SimSun,serif"><text x="54" y="77" font-size="42">圣盾王国　·　重甲劲弩手</text><text x="1027" y="75" font-size="25" letter-spacing="5">AEGIS　/　ARBALEST</text>
<text x="795" y="176" font-size="30">01　短矢与复合重弩</text><text x="795" y="220" font-size="22">阔钢弓臂　·　角木弩床　·　前挂环　·　侧绞盘</text>
<text x="795" y="783" font-size="28">02　披肩与胸甲</text><text x="795" y="829" font-size="21">靛蓝护颈嵌白十字，铆钉分片厚革，铁护肩向外翻。</text>
<text x="795" y="894" font-size="28">03　射姿</text><text x="795" y="935" font-size="21">肩窝抵托，前手托床；放弦后压弩，机械回张。</text>
<text x="51" y="1016" font-size="19" letter-spacing="4">FORM II　 /　 COURT　　　06　·　FIELD KIT</text></g>
<g stroke="#362a27" stroke-width="2.5" stroke-linejoin="round">
<ellipse cx="379" cy="941" rx="206" ry="16" stroke="none" fill="#cfc3ac"/>
<use href="#bow" transform="translate(955 503) scale(.92)"/>
<g transform="translate(386 378) rotate(-19)"><path d="M0 0V-180M21 0V-191M45 0V-184M66 0V-175" stroke="#815434" stroke-width="6"/><path d="M-12 -120H80V109H-12Z" fill="url(#leather)" stroke="#c29754" stroke-width="7"/></g>
<path d="M299 212L392 203L383 263L363 294L313 284L295 253Z" fill="#b37c5b"/>
<path fill="#281d19" d="M308 235L331 232L314 239ZM352 233H372L361 238ZM321 261L344 258L366 264L354 282L317 280Z"/>
<path d="M272 219Q281 140 342 141Q396 148 402 210L432 235L247 230Z" fill="url(#steel)" stroke="#b88949" stroke-width="5"/>
<path d="M295 263Q234 255 211 344L237 482L423 492L465 333L386 265Z" fill="url(#leather)"/>
<path d="M275 259Q346 305 401 262L425 323L343 405L255 328Z" fill="url(#blue)" stroke="#c69746" stroke-width="6"/><use href="#cross" x="339" y="334"/>
<path d="M225 291L270 280L253 374L178 382L192 319ZM405 280L462 297L507 364L429 383Z" fill="url(#steel)" stroke="#bc8b44" stroke-width="6"/>
<path d="M181 381L250 374L275 429L485 411L488 360L542 388L517 503L424 512L351 476L203 492Z" fill="url(#leather)"/>
<path d="M261 550L417 544L483 783L390 783L351 616L319 788L237 779Z" fill="#4a3832"/>
<use href="#boot" x="231" y="770"/><use href="#boot" x="389" y="770"/>
<path d="M222 772H325M382 772H484M227 808H318M385 808H480" stroke="#352721" stroke-width="17"/>
<path d="M254 459L436 459L479 619L367 616L351 573L336 618L217 620Z" fill="url(#blue)" stroke="#c4965a" stroke-width="8"/>
<path d="M242 479H448L452 515L239 507Z" fill="#47261d"/><rect x="320" y="478" width="50" height="36" fill="none" stroke="#d7a651" stroke-width="6"/>
<use href="#bow" transform="translate(244 447) rotate(11) scale(.98 .33)"/>
<path d="M247 475L247 431L273 429L287 479L273 496ZM455 484L459 467L503 466L503 506L468 522Z" fill="#593323"/>
</g></svg>"""

if __name__ == "__main__":
    folder = Path(os.environ.get("EMPIRE_ATELIER", "F:/Atelier")) / "Court"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "ArbalestDesign.svg").write_text(SVG, encoding="utf8")
