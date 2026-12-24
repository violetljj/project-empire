"""Pattern plate: courier's slashed cap, white chevrons, double-pointed vane."""

import os
from pathlib import Path

sheet = """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1440" height="990" viewBox="0 0 1440 990">
<defs>
<linearGradient id="a"><stop stop-color="#132c49"/><stop offset=".39" stop-color="#246299"/><stop offset=".67" stop-color="#133d6d"/><stop offset="1" stop-color="#327ea2"/></linearGradient>
<linearGradient id="b"><stop stop-color="#91421e"/><stop offset=".32" stop-color="#f7cf79"/><stop offset=".77" stop-color="#ae6830"/><stop offset="1" stop-color="#da9b4c"/></linearGradient>
<g id="x" fill="#fff3d5"><path d="M-17-50H17L9-9L50-17V17L9 9L17 50H-17L-9 9L-50 17V-17L-9-9Z"/></g>
<g id="flag">
<path d="M-5 3H6V486H-5Z" fill="#523229"/>
<path fill="url(#b)" d="M0-52L17-19L7-6V15H-7V-6L-17-19Z"/>
<path d="M6 11C120-31 150 76 351 3L239 114L342 195C227 238 105 127 6 177Z" fill="url(#a)" stroke="#c88b3d" stroke-width="7"/>
<path d="M160 42L211 110L160 177L188 110Z" fill="#fae6bd"/>
<path d="M23 17V164M187 44L234 111L192 175" stroke="#eab459" fill="none" stroke-width="4"/>
<use xlink:href="#x" transform="translate(94 93) rotate(11) scale(1.15)"/>
</g>
<g id="cap">
<path fill="#442623" d="M-49-12Q-55 32-39 50L-28 68L-29 -8L37 -25L47 48Q74 5 45-37Z"/>
<path d="M-46-11C-128-59-28-95 31-69Q60-58 58-32L27-9L-32 0Z" fill="url(#a)"/>
<path d="M-58 1L-64-35Q-8-8 58-55L55-22Q-9 3-58 1Z" fill="#1f2330" stroke="url(#b)" stroke-width="5"/>
<path fill="#fff6df" d="M47-35Q82-134 167-145L126-98L113-98L119-93L92-71L86-74L86-66Z"/>
<path fill="#d6c198" d="M45-36Q136-100 182-68L130-47L116-52L123-43L91-40L79-47L81-39Z"/>
<circle cx="49" cy="-35" r="17" fill="url(#b)"/><circle cx="49" cy="-35" r="8" fill="#822816"/>
</g>
<g id="head"><path d="M-19 0V83H22V0" fill="#c57345"/><path d="M-42-38Q-50 36 0 52Q52 37 41-36Z" fill="#edaa77"/>
<path d="M-32 7Q-23 3-10 8M9 8Q27 1 32 5M-30 13L-17 14M13 14L26 12M-3 15L-6 27L0 28" fill="none" stroke-width="3"/><path d="M-11 35L12 34Q-2 44-11 35" fill="#ae5945"/><use xlink:href="#cap" transform="translate(0 -6)"/></g>
<g id="chest"><path d="M-43 7L-92 55L-76 166L-107 247L109 240L74 157L96 52L32 9Z" fill="#eee3c9"/>
<path fill="url(#a)" d="M-68 47L-27 241L29 242L72 42Z"/>
<path d="M-54 83L0 124L56 83L46 106L0 148L-47 106Z" fill="#fff7db"/>
<path fill="url(#a)" d="M-41-4Q1 11 41-4L111 21L134 73L79 57L0 97L-77 57L-130 74L-111 23Z" stroke="#b57832" stroke-width="5"/>
<path d="M-123 57L-76 41L0 79L79 40L124 55" stroke="#f5e6cb" stroke-width="7" fill="none"/>
<circle r="19" cy="33" fill="url(#b)"/><use xlink:href="#x" transform="translate(0 33) scale(.26)"/>
<path d="M-82 162L74 181L82 202L-92 184Z" fill="#49261d"/><path d="M-14 171L16 174L11 197L-18 194Z" stroke="#d9a44c" stroke-width="5" fill="none"/>
</g>
<g id="leg"><path fill="#453331" d="M-46 2L36 8L26 146H-28Z"/><path d="M-37 94L34 100L21 208L42 248L-26 247Z" fill="#663725"/><path d="M-40 91L36 100L34 125L-39 110Z" fill="url(#b)"/></g>
<g id="limb"><path fill="url(#b)" d="M0 0Q-8-88-49-164Q-90-241-54-317L-51-274Q-61-224-30-167Q9-85 10 0Z"/><path d="M3-7Q0-79-49-179Q-76-236-58-291" fill="none" stroke="#321e1c" stroke-width="6"/></g>
</defs>
<rect width="1440" height="990" fill="#e7d9bb"/>
<path d="M60 58H1380M60 923H1380M727 85V898" stroke="#9e875e"/>
<g stroke-linejoin="round" stroke-linecap="round" stroke="#362728" stroke-width="2">
<circle cx="357" cy="459" r="321" fill="#dac8a6" stroke="#cfb790"/>
<use xlink:href="#flag" transform="translate(295 139) scale(-.67 .72)"/>
<use xlink:href="#leg" transform="translate(272 577) rotate(6) scale(-1 1.3)"/><use xlink:href="#leg" transform="translate(370 576) rotate(-8) scale(1 1.3)"/>
<path fill="#23313d" d="M234 431L133 583L255 643L315 611L374 656L471 602L400 437Z"/>
<path d="M244 486L202 605L255 629L316 592L379 640L435 601L397 509Z" fill="url(#a)" stroke="#b56a35" stroke-width="5"/>
<path fill="#fdf0cc" d="M218 321Q154 348 156 450L199 465L275 369M397 325L419 447L517 475L532 439L453 319Z"/>
<path fill="#764330" d="M155 436L200 448L176 551L137 549ZM446 408L543 428L541 480L431 466Z"/>
<path fill="url(#b)" d="M158 448L198 456L193 473L156 464ZM497 418L507 420L505 473L491 472Z"/>
<path fill="#bb7852" d="M145 549L172 550L167 600L136 582ZM520 431L565 426L565 468L516 470Z"/>
<use xlink:href="#head" transform="translate(324 261) scale(.85)"/>
<use xlink:href="#chest" transform="translate(319 313)"/>
<g transform="translate(541 450) rotate(8)"><path d="M-54-312V312" stroke="#774327"/><use xlink:href="#limb"/><use xlink:href="#limb" transform="scale(1 -1)"/><path d="M4-38V38" stroke-width="14"/></g>
<use xlink:href="#head" transform="translate(969 311) scale(1.66)"/>
<use xlink:href="#chest" transform="translate(969 413) scale(1.66)"/>
<use xlink:href="#flag" transform="translate(1203 428) scale(.49 .57)"/>
<path d="M1287 136V398M1269 147L1287 217L1304 147M1269 381L1287 414L1304 381Z" fill="#fcf2dd" stroke-width="5"/>
</g>
<g font-family="Georgia,serif" font-size="18" letter-spacing="4" fill="#493328"><text x="60" y="44">THE MARTIN  /  ARCHER STANDARD</text><text x="760" y="44">II   ·   GILDED BAND   /   FOLDED SILK</text>
<text x="60" y="957">01   /   FIELD CUT</text><text x="760" y="957">02   /   COLLAR AND PENNON</text></g>
</svg>"""

if __name__ == "__main__":
    dest = Path(os.environ.get("EMPIRE_ATELIER", "F:/Atelier")) / "Banner"
    dest.mkdir(exist_ok=True, parents=True)
    (dest / "HeraldBowDesign.svg").write_text(sheet, encoding="utf8")
