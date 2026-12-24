"""Field concept: The Swift, elevations and release sequence."""

import sys
from pathlib import Path


def design():
    svg = [
        """<svg width="1160" height="960" viewBox="0 0 1160 960" xmlns="http://www.w3.org/2000/svg">
    <defs>
    <linearGradient id="steel"><stop stop-color="#33364b"/><stop offset=".25" stop-color="#f7f0e2"/><stop offset=".62" stop-color="#8b93a3"/><stop offset="1" stop-color="#464256"/></linearGradient>
    <linearGradient id="blue"><stop stop-color="#172750"/><stop offset=".25" stop-color="#33578c"/><stop offset=".78" stop-color="#1e3767"/><stop offset="1" stop-color="#152445"/></linearGradient>
    <linearGradient id="hide"><stop stop-color="#422920"/><stop offset=".39" stop-color="#a76335"/><stop offset="1" stop-color="#42271c"/></linearGradient>
    <g id="shaft"><path d="M0 -258V244" stroke="#764228" stroke-width="8"/><path d="M0 -258V-205M0 -34V38M0 215V246" stroke="#302633" stroke-width="10"/>
    <path d="M0 -320L-11 -263L0 -242L11 -263Z" fill="url(#steel)"/>
    <path d="M-6 -248H6M-6 -208H6M-6 -35H6M-6 35H6" stroke="#d2ab64" stroke-width="5"/></g>
    <g id="shield"><circle r="95" fill="url(#blue)" stroke="#d8a954" stroke-width="10"/><circle r="83" fill="none" stroke="#e8c081" stroke-width="3"/>
    <path d="M-29 -72Q0 -63 29 -72Q14 -52 12 -12Q45 -10 72 -29Q65 0 72 29Q49 12 12 12Q12 49 29 72Q0 62 -29 72Q-12 46 -12 12Q-45 10 -72 29Q-65 0 -72 -29Q-42 -10 -12 -12Q-10 -48 -29 -72Z" fill="#fff5d9"/>
    <circle r="23" stroke="#d8a954" stroke-width="6" fill="url(#steel)"/></g></defs>
    <rect width="1160" height="960" fill="#f5f1e8"/>
    <path d="M48 100H1110M48 888H1110M603 130V854" stroke="#b8a276"/>
    <g font-family="SimSun,serif" fill="#192c49">
    <text x="50" y="69" font-size="36" letter-spacing="5">圣盾王国　·　投矛手</text>
    <text x="875" y="66" font-size="20" letter-spacing="3" fill="#a56a35">COURT　 /　 01</text>
    <text x="50" y="927" font-size="19">造型设计　/　短披肩与轻圆盾</text>
    <text x="939" y="927" font-size="18" letter-spacing="2">SKIRMISHER</text>
    <ellipse cx="300" cy="834" rx="210" ry="9" fill="#e5dbc4"/>
    <g stroke="#272331" stroke-width="2" stroke-linejoin="round" transform="translate(268,836)">
    <use href="#shaft" transform="translate(35,-389) rotate(14)"/>
    <use href="#shaft" transform="translate(57,-393) rotate(17)"/>
    <path d="M-52 -583L-31 -557L-27 -541H29L32 -577Z" fill="#b77854"/>
    <path d="M-32 -644H32V-600L19 -574H-22L-36 -602Z" fill="#c98f69"/>
    <path d="M-42 -625Q-42 -680 0 -682Q45 -679 42 -625L59 -618H-59Z" fill="url(#steel)" stroke="#b38948" stroke-width="4"/>
    <path d="M-35 -610L-6 -611M7 -611L31 -609M-9 -588H10" stroke="#462718" stroke-width="4"/>
    <path d="M-83 -544L-59 -396H61L91 -549Z" fill="url(#hide)"/>
    <path d="M-77 -500L56 -381M-44 -518L63 -422M-61 -430L22 -525M-32 -400L68 -501" fill="none" stroke="#522d24" stroke-width="3"/>
    <path d="M-70 -411L64 -524" stroke="#b57842" stroke-width="23"/>
    <path d="M-76 -403H78L86 -308L12 -300L0 -343L-15 -300L-86 -310Z" fill="url(#blue)" stroke="#c9a364" stroke-width="5"/>
    <path d="M-78 -397H77" stroke="#482c23" stroke-width="22"/><rect x="-12" y="-410" width="28" height="23" fill="none" stroke="#dfb064" stroke-width="5"/>
    <path d="M-107 -515L-125 -393L-154 -342L-112 -328L-83 -406L-65 -513Z M72 -513L115 -375L154 -395L122 -508Z" fill="url(#hide)"/>
    <path d="M-128 -398L-84 -377M-151 -354L-108 -338" stroke="#cf9457" stroke-width="8"/>
    <path d="M-32 -569Q-102 -558 -132 -494L-85 -481L-16 -503L29 -528L76 -504L135 -489Q108 -555 36 -573Q0 -545 -32 -569Z" fill="url(#blue)" stroke="#c4964b" stroke-width="4"/>
    <circle cx="25" cy="-535" r="12" fill="#d59f49"/>
    <use href="#shaft" transform="translate(-143 -350) rotate(-20)"/>
    <path d="M-158 -367L-127 -371L-124 -342L-157 -330L-166 -349Z" fill="#683a2a"/>
    <use href="#shield" transform="translate(150,-419)"/>"""
    ]
    for s in [-1, 1]:
        svg.append(f"""<g transform="scale({s},1)"><path d="M18 -299L36 -132L87 -139L72 -311Z" fill="#403536"/>
        <path d="M20 -216H87L81 -50Q132 -39 108 -6H42V-46Z" fill="url(#hide)"/>
        <path d="M27 -192H85M35 -98L80 -114" fill="none" stroke="#35232a" stroke-width="14"/>
        <path d="M38 -205H65V-180H38Z" fill="none" stroke="#d3a65f" stroke-width="4"/></g>""")
    svg.append("""</g><use href="#shield" transform="translate(767 272) scale(1.12)"/>
    <text x="915" y="232" font-size="24">日轮小盾</text><text x="915" y="273" font-size="19">径 490 mm</text>
    <text x="915" y="307" font-size="19">银脐、铜箍</text><text x="915" y="341" font-size="19">白十字蓝漆</text>
    <use href="#shaft" transform="translate(902 452) rotate(-90) scale(.76)"/>
    <text x="662" y="514" font-size="21">双备矛　/　短叶刃　/　缠革握区</text>
    <path d="M661 555H1081" stroke="#b8a276"/>
    <text x="661" y="614" font-size="26">引臂　　转髋　　脱手</text>
    <text x="661" y="661" font-size="19">持矛肩后撤，左盾外打开让出投掷线。</text>
    <text x="661" y="700" font-size="19">以左足为支点，右肩越髋，随挥回收。</text>""")
    for i, c in enumerate(
        ("#192a51", "#39619a", "#9a5a34", "#543420", "#e3b365", "#fff8dc")
    ):
        svg.append(
            f'<rect x="{663 + 70 * i}" y="768" width="62" height="52" fill="{c}" />'
        )
    return "".join(svg) + "</g></svg>"


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(design(), encoding="utf8")
