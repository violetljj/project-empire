"""Draw the company pattern sheet without a renderer."""

import os
from pathlib import Path

plate = """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 1400 960" width="1400" height="960">
<defs>
<linearGradient id="brass" x2=".15" y2="1"><stop stop-color="#ffa45a"/><stop offset=".39" stop-color="#ffe4a4"/><stop offset="1" stop-color="#aa5a24"/></linearGradient>
<linearGradient id="silk"><stop stop-color="#203658"/><stop offset=".5" stop-color="#3266aa"/><stop offset=".64" stop-color="#194889"/><stop offset="1" stop-color="#448ec5"/></linearGradient>
<g id="flask"><rect x="-9" y="0" width="18" height="48" rx="6" fill="#bc6b35"/><path fill="url(#brass)" d="M-10 6h20v8h-20zM-10 38h20v7h-20z"/><path d="M-6 6V0q6-18 12 0v6" fill="none"/></g>
<path id="star" fill="#fff3d4" d="M-20-30Q0-26 20-30L10-10L30-20Q26 0 30 20L10 10L20 30Q0 26-20 30L-10 10L-30 20Q-26 0-30-20L-10-10Z"/>
<g id="gun">
<path fill="#854229" d="M-132-24C-56-7-43-39 16-36H288L260-18L45-11L7 19Q-14 19-15-9L-118 24Z"/>
<path d="M-130-22C-78-11-56-37 16-34H293M-122 13L-22-16" stroke="#e0a35a" fill="none"/>
<path d="M-136-28L-123-24L-112 22L-122 29ZM-55-25L-49-26L-43-1L-49 0Z" fill="url(#brass)"/>
<path d="M-11-34V-53L346-48L387-54V-33Z" fill="#3e464e"/>
<path d="M-6-49L384-47" stroke="#bdd2d6"/>
<path d="M-10-54H9V-27H-10ZM91-54H102V-14H91ZM222-53H232V-16H222ZM318-52H329V-28H318ZM372-56H385V-29H372Z" fill="url(#brass)"/>
<ellipse cx="387" cy="-43" rx="5" ry="12"/>
<path d="M59-14Q74 13 27 12L-9 1M21-14Q17 1 30 2" fill="none" stroke-width="5"/>
<path d="M22-17C63-26 5-69 53-78L70-65M-8-24H68" stroke="#d9a450" fill="none" stroke-width="8"/>
<circle cx="70" cy="-65" r="6" fill="#f65"/>
<path d="M94-8H337" stroke="#a76439" stroke-width="6"/>
</g>
<g id="hat">
<path fill="#ebe4ca" d="M47-22C74-115 161-99 165-35Q120-76 103-48L97-58L95-41L52-15Z"/>
<path fill="#c5b999" d="M44-18Q156-85 183-13L138-33L148-19L115-31L95-18L78-24Z"/>
<path d="M52-22Q99-74 152-43" fill="none"/>
<path fill="#303946" d="M-59-5L-40-61Q16-82 46-54L63 17Z"/>
<path fill="url(#silk)" d="M-54-31Q-11-23 54-36L60-11L-60-8Z"/>
<path d="M-94-24Q-37 8 82-44Q126-8 52 2Q-79 21-94-24" fill="#222e40" stroke="#dba155" stroke-width="5"/>
<circle cx="53" cy="-24" r="15" fill="url(#brass)"/><use xlink:href="#star" transform="translate(53 -24) scale(.31)"/>
</g>
</defs>
<rect width="1400" height="960" fill="#f2e7d2"/>
<path d="M32 106H1368M32 887H1368M707 144V850M740 591H1360" stroke="#b09b78"/>
<g font-family="Georgia,serif" fill="#202e41">
<text x="49" y="73" font-size="45" letter-spacing="5">THE EMBER SWALLOW</text>
<text x="1340" y="70" font-size="18" text-anchor="end" letter-spacing="3">AEGIS   /   IMPERIAL FOOT   •   VI</text>
<text x="50" y="927" font-size="19">01   /   Quarter carry     —     Steel on the right. Half cape on the left.</text>
<text x="752" y="151" font-size="20">02   /   Powder sling  •  back</text>
<text x="752" y="635" font-size="20">03   /   Fishtail &amp; ember  •  profile</text>
<text x="1340" y="927" text-anchor="end" font-size="18" letter-spacing="2">HAND CANNONEER   /   WEST</text>
</g>
<g fill="#232b34" stroke="#20212a" stroke-width="3" stroke-linejoin="round" stroke-linecap="round">
<g transform="translate(292 230)">
<ellipse cx="19" cy="602" rx="190" ry="18" fill="#d3bea1" stroke="none"/>
<path d="M-65 318L-111 450L-124 549L-72 566L-5 377L49 462L101 574L155 556L118 439L87 308Z" fill="#584039"/>
<path d="M-129 437L-62 452L-79 485L-91 556L-62 585L-62 601L-145 597L-132 555L-119 482ZM37 458L118 422L121 464L153 548Q210 565 198 590L101 592L89 547L56 482Z"/>
<path d="M-129 458L-68 472M-136 552L-88 558M52 475L123 446M100 556L149 537" stroke="#cf9252" stroke-width="9"/>
<path d="M-65 75L73 72Q111 127 57 245L103 339L17 371L3 313L-16 370L-113 341L-70 246Z" fill="url(#silk)"/>
<path d="M-109 332L-21 359L3 301L23 360L97 330" stroke="#faca7b" fill="none" stroke-width="6"/>
<path d="M-64 70L67 73L77 128L58 255L-72 248L-84 118Z" fill="#904b2a"/>
<path d="M-71 235L69 242L68 269L-74 263Z"/><rect x="-32" y="236" width="38" height="29" fill="url(#brass)"/>
<path d="M-77 78Q-149 83-145 173L-110 220L-81 201L-61 140M98 97Q147 114 148 181L135 201L99 186L82 141" fill="url(#silk)"/>
<path d="M-99 92Q-30 49 68 67Q117 68 130 119L89 144L35 153L-19 126Z" fill="url(#silk)" stroke="#eca751" stroke-width="5"/>
<use xlink:href="#star" transform="translate(48 109) scale(.74)"/>
<path d="M-50-6Q-39 83-5 86Q36 80 43 0Z" fill="#cd8e63"/>
<path d="M-40 13L-17 19M-3 16L19 11M-15 21L-25 34L-10 35" fill="none" stroke-width="5"/>
<path d="M-48 35Q-36 51-14 37Q20 51 39 27Q41 53 5 51L18 64L-6 81L-33 65L-30 52Q-48 58-48 35Z" fill="#8a3924"/>
<use xlink:href="#hat"/>
<use xlink:href="#gun" transform="translate(-55 196) rotate(11) scale(1.15)"/>
<path d="M-142 169Q-150 233-122 241L-42 212L-54 181L-106 191Z M105 181L95 228L55 217L43 254Q161 284 154 200Z" fill="#586a79"/>
<path d="M-77 219Q-84 166-47 171L-24 187L-38 213ZM33 245L23 213L43 193L66 196L80 246Z" fill="#483126"/>
</g>
<g transform="translate(1030 292) scale(1.28)">
<path d="M-111 36Q-91 3-57 8L62 6Q103 4 123 61L151 183L93 174L63 129L72 188L-65 192L-60 110L-112 174L-149 157Z" fill="#79422c"/>
<path fill="url(#silk)" d="M-59 5Q-116 4-135 70L-105 89L-64 85Q-43 103-1 116L99 41L54 3Z" stroke="#deb173" stroke-width="5"/>
<path fill="none" d="M-99 17Q-87 59-59 72M-63 9Q-44 57 5 99M-49 7Q-18 39 25 49" stroke="#162e57" stroke-width="7"/>
<use xlink:href="#star" transform="translate(-34 47) scale(.88)"/>
<path d="M-74 182L63 13L81 34L-53 197Z" fill="#543427"/>
<g transform="translate(-59 167) rotate(-50)">
<use xlink:href="#flask"/><use xlink:href="#flask" x="28"/><use xlink:href="#flask" x="56"/><use xlink:href="#flask" x="84"/><use xlink:href="#flask" x="112"/><use xlink:href="#flask" x="140"/><use xlink:href="#flask" x="168"/>
</g><use xlink:href="#hat" transform="translate(8 2) scale(-1 1)"/>
</g>
<use xlink:href="#gun" transform="translate(910 776) scale(1.1)"/>
<path d="M768 854h561" stroke="#b09b78" stroke-width="2"/>
</g></svg>"""

if __name__ == "__main__":
    dest = Path(os.environ.get("EMPIRE_ATELIER", "F:/Atelier")) / "Banner"
    dest.mkdir(exist_ok=True, parents=True)
    (dest / "GunnerDesign.svg").write_text(plate, encoding="utf8")
