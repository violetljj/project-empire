"""Ink elevations and warm-cold colour script for the Bell of the Breach."""

from pathlib import Path
from sys import argv

ART = """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 1300 900" width="1300" height="900">
<defs>
<linearGradient id="wax"><stop stop-color="#3c2420"/><stop offset=".26" stop-color="#b05935"/><stop offset=".6" stop-color="#81351e"/><stop offset="1" stop-color="#251818"/></linearGradient>
<linearGradient id="tin"><stop stop-color="#3f4043"/><stop offset=".36" stop-color="#bbc2bf"/><stop offset="1" stop-color="#42434b"/></linearGradient>
<linearGradient id="gold"><stop stop-color="#c57837"/><stop offset=".3" stop-color="#ffe19b"/><stop offset=".9" stop-color="#976235"/></linearGradient>
<path id="cross" fill="#fff0ce" d="M-16 -36Q0 -30 16 -36L7 -7L36 -16Q30 0 36 16L7 7L16 36Q0 30 -16 36L-7 7L-36 16Q-30 0 -36 -16L-7 -7Z"/>
<g id="relic">
<path fill="url(#wax)" d="M-78 -99Q-104 2 -78 99Q0 112 78 99Q104 0 78 -99Z"/>
<path d="M-60 -93Q-78 10 -60 99 M-34 -99Q-46 2 -34 99 M0 -95V99 M34 -99Q46 0 34 99 M60 -93Q78 0 60 99" fill="none" stroke-width="2"/>
<path fill="url(#gold)" d="M-86 -104Q0 -115 86 -104V-86Q0 -76 -86 -86ZM-86 104Q0 115 86 104V86Q0 96 -86 86Z"/>
<path fill="url(#tin)" d="M-94 -71H94V-57H-94Z M-94 71H94V57H-94Z"/>
<circle r="56" fill="url(#gold)"/><circle r="46" fill="#223659"/><use xlink:href="#cross"/>
<path stroke="#c97e36" stroke-width="10" fill="none" d="M48 -100L56 -121H81"/>
<path fill="#ff7f22" d="M72 -120Q43 -148 82 -164L72 -182Q112 -166 91 -150L107 -158Q102 -119 72 -120Z"/>
<path fill="#ffed94" stroke="none" d="M77 -123Q57 -146 85 -156L83 -137L96 -143Q90 -123 77 -123Z"/>
</g>
<g id="side">
<path fill="url(#wax)" d="M-86 -41H-28L-37 108L-32 184L-36 247L-115 251L-116 230L-91 190L-101 100Z"/>
<path fill="#2c2120" d="M-103 95L-31 105L-28 123L-99 114Z M-96 175L-27 187V196L-96 184Z"/>
<path fill="#242936" d="M-112 -102L-130 33L-55 60L-3 -68Z"/>
<path fill="url(#tin)" d="M-69 -277Q-131 -293 -148 -237L-147 -173L-92 -156Z"/>
<path fill="#382419" d="M-146 -182L-137 -97L-107 -44L-80 -89L-93 -194Z"/>
<path fill="url(#tin)" d="M-143 -234L-64 -259L-56 -206L-146 -192Z"/>
<path fill="#6d3721" d="M-138 -144L-100 -153L-76 -117L-92 -76Q-137 -70 -138 -144Z"/>
<path fill="none" d="M-127 -123L-96 -112M-122 -111L-96 -102M-117 -98L-97 -92"/>
</g>
</defs>
<rect width="1300" height="900" fill="#ede1c9"/>
<path d="M52 112H1248M52 805H1248" stroke="#8b7655"/>
<g font-family="Georgia, serif" fill="#41291c"><text x="58" y="76" font-size="42">Bell of the Breach</text><text x="820" y="72" font-size="19" letter-spacing="4">WEST  /  PETARD      •      V2</text>
<text x="56" y="851" font-size="21">01   The bell bearer</text><text x="590" y="851" font-size="21">02   Ember reliquary</text><text x="984" y="851" font-size="21">03   Brace and drive</text></g>
<g stroke="#2d1f1c" stroke-width="3.2" stroke-linejoin="round">
<g transform="translate(293 528)">
<ellipse cy="250" rx="167" ry="15" fill="#463d3b" opacity=".16" stroke="none"/>
<use xlink:href="#side"/><use xlink:href="#side" transform="scale(-1 1)"/>
<path fill="#203656" d="M-107 -269L-26 -304L89 -277L57 -54L103 32L19 54L0 1L-20 54L-99 32L-71 -88Z"/>
<path fill="url(#wax)" d="M-49 -302Q-76 -379 -10 -390Q58 -385 50 -301L38 -263H-36Z"/>
<path fill="#c78257" d="M-33 -337H34L26 -291L0 -271L-28 -297Z"/>
<path fill="#3c241b" d="M-34 -321Q-8 -283 0 -309Q19 -284 33 -321L26 -276L1 -255L-28 -278Z"/>
<path fill="none" d="M-27 -327L-7 -322M26 -327L7 -322M1 -323L-4 -310L6 -310"/>
<path fill="url(#gold)" d="M-51 -349Q0 -357 50 -349L52 -339Q-4 -345 -51 -339Z M-5 -390H6V-348H-6Z"/>
<path fill="none" stroke="#deb779" d="M-97 -266L0 -214L91 -266"/>
<use xlink:href="#relic" transform="translate(0 -134)"/>
</g>
<use xlink:href="#relic" transform="translate(735 499) scale(1.81)"/>
<g transform="translate(1067 475) scale(.64)">
<path d="M-160 178L-44 -19L-91 -223L-48 -305L16 -339L35 -292L4 -254L78 -190L73 -31L168 60L106 189H174L189 216H55L83 89L-7 43L-110 208L-58 222H-182Z" fill="#252836"/>
<use xlink:href="#relic" transform="translate(178 -150) rotate(8)"/>
<path fill="url(#tin)" d="M-76 -219L-31 -88L116 -133L110 -169L-5 -145L-21 -225Z"/>
<path stroke="#a36c32" stroke-width="6" fill="none" d="M-112 -390H225L196 -414M225 -390L196 -363"/>
</g></g></svg>"""

if __name__ == "__main__":
    (Path(argv[1]) / "PetardDesign.svg").write_text(ART, encoding="utf8")
