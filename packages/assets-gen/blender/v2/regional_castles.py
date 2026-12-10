"""The two five-tile citadels: a tidal rock ring and a gate above a processional stair.

The north's roofed watch is deliberately off-axis, clearing the turf hall behind the
gate. Solaris has a broad inhabited crown, not the stage-count silhouette of its wonder.
"""
from math import cos, sin, tau
from mathutils import Vector

from building_fittings import banner, team_cloth
from mesh import beam, box, material, mesh, plain, tube
from task241.identity_centers_forms import Workshop
from task274_pilot_buildings import shield as roundel


def _shield(x, y, z, radius, angle, wood, iron):
    boss = roundel(x, y, z, radius, angle, wood, iron)
    # The central iron disk has only one face and, unlike the painted disk,
    # uses a culled material. Make it face out at every angle of the stockade.
    outward = Vector((sin(angle),-cos(angle),0))
    face = boss.data.polygons[0]
    if face.normal.dot(outward) < 0:
        face.flip()
        boss.data.update()


def _courses(name, rings, surface):
    """Closed loft. Each ring is an ordered masonry outline or timber section."""
    n = len(rings[0])
    last = n * (len(rings) - 1)
    quads = [(row + i, row + (i + 1) % n, row + (i + 1) % n + n, row + i + n)
             for row in range(0, last, n) for i in range(n)]
    return mesh(name, sum(rings, []), [tuple(reversed(range(n))), *quads, tuple(range(last, last+n))], surface)


def _stone(name, x, y, w, d, low, high, surface, taper=0, chip=.038):
    """Clipped corners and a separate worn top arris; no modifiers per small block."""
    def edge(inset, z):
        a, b = w/2-inset, d/2-inset
        c = min(chip, .42*a, .42*b)
        return [(x+u, y+v, z) for u, v in ((-a+c,-b), (a-c,-b), (a,-b+c), (a,b-c),
                                            (a-c,b), (-a+c,b), (-a,b-c), (-a,-b+c))]
    worn = min(.018, (high-low)*.19)
    _courses(name, [edge(0,low), edge(taper,high-worn), edge(taper+worn,high)], surface)


def _plank(label, pos, size, mat):
    box(label, pos, size, mat, bevel=0)


def _strut(name, p, q, width, mat):
    beam(name, p, q, width, width, mat, bevel=0)


def _rock_circle(rock, turf):
    # An irregular outer toe with a continuous reduced turf bench under the palisade.
    def coast(r, z, skew):
        lip = []
        for i in range(32):
            if i == 24:
                # A notch through the soil lets the shore stair reach the doors.
                lip.extend([(-.62,-1.80,z),(.62,-1.80,z)])
            elif i not in (23,25):
                lip.append(((r+skew*sin(i*5.1))*cos(i*tau/32), (r+skew*cos(i*6.9))*sin(i*tau/32),
                            z if not skew or not z else z+.046*sin(i*3.8)))
        return lip
    _courses("Salt-stained outcrop", [coast(2.44,0,.082), coast(2.34,.28,.086),
                                      coast(2.13,.54,.025)], rock)
    _courses("Sod and compacted soil", [coast(2.32,.29,.047), coast(2.13,.565,0)], turf)
    for i in range(19):
        t = (i+1)*tau/20
        r = 2.28+.053*cos(7*i)
        x, y = r*sin(t), -r*cos(t)
        h = .23+.15*(.5+.5*cos(5*i))
        # Faceted talus individual to this spur, not a ring of equal square boards.
        rings = [[(x+scale*(.21+.04*sin(k*3+i))*cos(k*tau/6+t),
                   y+scale*.23*sin(k*tau/6+t), z+(.027*sin(i+k) if z else 0))
                  for k in range(6)] for scale,z in ((1,0),(.89,h*.7),(.51,h))]
        _courses("Fractured granite at the toe", rings, rock)


def _stockade(wood, boards, iron):
    def along(t,r,z):
        return (r*sin(t), -r*cos(t), z)
    start = .337
    n = 55
    for i in range(n+1):
        t = start+(tau-2*start)*i/n
        x, y, _ = along(t,2.021+.016*cos(i*4),0)
        tip = 1.59+.064*sin(2.2*i)+.10*(i%7 == 0)
        rings = [[(x+r*cos(t+k*tau/6), y+r*sin(t+k*tau/6), z) for k in range(6)]
                 for z,r in ((.421,.126), (tip-.196,.112), (tip,.019))]
        _courses("Adzed crown of a split pine",rings,wood if i%4 else boards)
    for lvl,r in ((.757,2.13), (1.312,2.116), (1.074,1.75)):
        for j in range(18):
            t0 = start+(tau-2*start)*j/18
            t1 = start+(tau-2*start)*(j+1)/18
            beam("Continuous scarfed wall walk" if r<2 else "Palisade collar",
                 along(t0-.006,r,lvl), along(t1+.006,r,lvl),
                 .40 if r<2 else .061, .076, boards, bevel=0)
    for t in (-1.48, -.87, -.61, .61, .87, 1.13, 1.39):
        _shield(*along(t,2.146,1.025), .197, t, wood, iron)


def _gate(wood, boards, iron, rock, shingle):
    # Paired planked leaves sit behind the wind braces and heavy header.
    for i in range(5):
        _plank("Broad shore stair", (0,-2.414+i*.113,.057*(i+1)), (1.18,.168,.114*(i+1)), rock)
    for s in (-1,1):
        x = s*.654
        _stone("Portal foot", x,-1.944,.31,.50,.087,.70,rock,.026)
        _plank("Deep gate post",(x,-1.91,1.14),(.20,.25,1.24),wood)
        _strut("Knee brace at gate",(x,-2.033,1.184),(s*.286,-2.033,1.565),.092,boards)
        _plank("Recessed gate leaf", (s*.274,-1.837,1.032),(.54,.098,.982),boards)
        _strut("Diagonal leaf brace",(s*.48,-1.916,.756),(s*.07,-1.916,1.282),.054,wood)
        _plank("Door ring plate",(s*.082,-1.917,1.007),(.058,.045,.116), iron)
        for z in (.724,1.276):
            _plank("Black iron strap",(s*.325,-1.90,z),(.453,.038,.055),iron)
        _shield(x,-2.048,1.121,.189,0,wood,iron)
    _plank("Gate lintel", (0,-1.919,1.568), (1.61,.33,.191),wood)
    Workshop("nordic_viking",0,False,True).strip(
        "Wolf-jaw relief", "carving_wolf_jaw", -.75,.75,-2.092,-2.092,1.502,.14)
    _ridge_roof(0,-1.87,1.73,.795,1.685,.382,shingle,boards,axis_x=True)


def _ridge_roof(x, y, length, width, base, rise, top, boards, *, axis_x=False):
    def point(u,v,h):
        return (x+u,y+v,h) if axis_x else (x+v,y+u,h)
    rings = []
    for t in (-.5,-.29,0,.29,.5):
        lift = .154*rise*(2*t)**4
        z = base+rise+lift
        rings.append([point(length*t,v*width,h) for v,h in (
            (-.50,base-.08), (-.50,base+.025), (-.28,base+.42*rise), (0,z),
            (.28,base+.42*rise), (.50,base+.025), (.50,base-.08))])
    _courses("Swept keeled roof",rings,top)
    tube("Keel ridge cap", [row[3] for row in rings],.047,boards,sides=6)
    for ends in (-.499,.499):
        for s in (-1,1):
            _strut("Crossed bargeboards",point(length*ends,s*width*.5,base-.02),
                   point(length*ends,-s*width*.087,base+rise*1.36),.086,boards)
    for s in (-1,1):
        _strut("Cut turf held behind timber",point(-.5*length,s*.50*width,base),
               point(.5*length,s*.50*width,base),.088,boards)


def _watch(wood, boards, iron, shingles):
    x,y = .46,.23
    # The upper gallery is open all the way through; the braces transfer its load
    # into the narrower enclosed stair tower, rather than hovering over a solid cube.
    _plank("Enclosed stair core", (x,y,1.30), (1.13,1.10,1.55),boards)
    for s in (-1,1):
        for sy in (-1,1):
            u,v = x+s*.56,y+sy*.54
            _strut("Splayed tower stave",(u+s*.14,v+sy*.13,.557),(u,v,2.06),.127,wood)
            _strut("Overhanging deck corbel",(u,v,1.56),(u+s*.225,v+sy*.217,2.05),.098,wood)
            _plank("Watch gallery upright",(x+s*.69,y+sy*.657,2.46),(.104,.107,.873),wood)
        _strut("Standing X",(x+s*.62,y-.648,.81),(x-s*.52,y-.568,1.929),.084,wood)
        _strut("Return X",(x+.659,y+s*.595,.81),(x+.59,y-s*.56,1.929),.084,wood)
        _plank("Gallery breastwork",(x,y+s*.69,2.236),(1.482,.077,.252),boards)
        _plank("Gallery return",(x+s*.71,y,2.236),(.072,1.39,.252),boards)
        _plank("Capping rail",(x,y+s*.69,2.383),(1.547,.115,.066),wood)
        _plank("Return cap",(x+s*.71,y,2.383),(.114,1.439,.066),wood)
        _plank("Open lookout mullion", (x+s*.693,y,2.61), (.073,.068,.459), wood)
        _strut("Forked lintel", (x+s*.684,y-.647,2.42), (x+s*.375,y-.647,2.82),.062,boards)
        _strut("Crossed lintel return", (x+.688,y+s*.64,2.42), (x+.688,y+s*.26,2.82),.062,boards)
    _plank("Watch gallery sill", (x,y,2.063), (1.648,1.559,.133),wood)
    _plank("Purlins", (x,y,2.84), (1.548,1.475,.136),wood)
    for i in (-1,0,1):
        _shield(x+.457*i,y-.742,2.244,.16,0,wood,iron)
    # Bell-cast hips meet a short, high ridge.
    rings = [[(x+sx*w,y+sy*d,z) for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
             for w,d,z in ((.897,.868,2.84),(.981,.945,2.928),(.605,.554,3.145),(.244,.044,3.527))]
    _courses("Shingled lookout hip",rings,shingles)
    for sx in (-1,1):
        for sy in (-1,1):
            tube("Outer hip seam",[(x+sx*w,y+sy*d,z) for w,d,z in
                                   ((.988,.95,2.914),(.602,.554,3.154),(.243,.036,3.559))],
                 .037,boards,sides=5)
    _strut("Short roof tree",(x-.37,y,3.551),(x+.37,y,3.551),.088,wood)
    _strut("Pennon staff",(x,y,3.49),(x,y,4.207),.054,wood)
    pts = [(x+dx,y+dy,4.143-z) for dx,dy,z in
           ((0,0,0),(.32,-.08,.032),(.62,.08,-.049),(.956,.025,-.022),(.692,.06,.147),
            (.93,.021,.288),(.61,.08,.258),(.317,-.08,.33),(0,0,.284))]
    mesh("Forked wind pennon",pts,[(0,1,7,8),(1,2,6,7),(2,3,4,6),(4,5,6)],team_cloth())


def _north():
    wood, boards = material("wood_bark"), material("wood_old_planks")
    rock, turf = material("stone_rough"), material("terrain_grass")
    iron, shingle = material("metal_iron"), material("wood_shingles")
    _rock_circle(rock, turf)
    _stockade(wood, boards, iron)
    _gate(wood, boards, iron, rock, shingle)
    _plank("Inner longhouse",(-.939,.134,1.021),(.996,2.114,1.025),boards)
    _ridge_roof(-.939,.13,2.409,1.308,1.558,.655,turf,wood)
    for i in range(3):
        _plank("Longhouse end stave",(-1.32+i*.381,-.929,1.111),(.073,.104,.943),wood)
    for i in range(4):
        _plank("Trestle walk across the yard",(.49,-1.512+i*.185,.591),(.816,.174,.062),boards)
    _watch(wood, boards, iron, shingle)


def _sun_disc(x, y, z, r, gilt, dark):
    def ring(radius, v):
        return [(x+radius*cos(i*tau/16),v,z+radius*sin(i*tau/16)) for i in range(16)]
    _courses("Hammered sun ring", [ring(r,y),ring(r*.93,y-.036)], gilt)
    _courses("Obsidian eye", [ring(r*.52,y-.038),ring(r*.44,y-.06)], dark)
    for s in (-1,1):
        _plank("Calendar north and south",(x,y-.01,z+s*1.05*r),(.75*r,.052,.62*r),gilt)
        _plank("Calendar east and west",(x+s*1.05*r,y-.01,z),(.62*r,.052,.75*r),gilt)


def _solar_stair(cut, rock, ochre, painted):
    # The earthwork leaves a gap down to ground level. The stair can therefore
    # meet each landing without its toes disappearing into the stepped terraces.
    y0,y1 = -2.50,-.52
    top = 1.464
    for i in range(14):
        z = top*(i+1)/14
        y = y0+(i+.5)*(y1-y0)/14
        _plank("Broad limestone stair", (0,y,z*.5),(1.16,(y1-y0)/14,z),rock if i%4 == 0 else cut)
        _plank("Worn stair lip", (0,y-.062,z-.018),(1.166,.041,.040),cut)
    for s in (-1,1):
        x = s*.686
        cheek = [[(x+u,y0,0),(x+u,y1,0),(x+u,y1,top+.12),(x+u,y0,.228)] for u in (-.12,.12)]
        _courses("Monolithic processional cheek",cheek,rock)
        beam("Limestone stair coping",(x,y0+.035,.247),(x,y1,top+.151),.269,.105,cut,bevel=0)
        beam("Inset along the sloped cheek",(x,y0+.037,.309),(x,y1,top+.211),.096,.025,ochre,bevel=0)
        _stone("Painted stair foot",x,-2.336,.308,.302,.004,.281,painted,.012)
        _stone("Foot cap",x,-2.336,.349,.308,.274,.38,rock)


def _terraces(rock, cut, ashlar, lime, red, teal):
    # Wrap the two side wings onto a broad, inhabited terrace, not the narrow
    # central pyramid of the upgradeable temple. Returns remain visible at 37°.
    _stone("Coursed central abutment",0,.931,4.45,2.922,0,.54,ashlar,.073,.22)
    _stone("Raised platform behind stair",0,.826,3.94,2.774,.49,1.065,cut,.079,.14)
    _stone("Paved citadel court",0,.676,3.41,2.419,1.049,1.454,ashlar,.065)
    _stone("Gallery landing",0,.674,3.35,2.398,1.421,1.464,lime)
    for s in (-1,1):
        for i,(w,front,back,low,high) in enumerate((
                (1.796,-1.906,2.49,0,.531), (1.527,-1.37,2.174,.514,1.056),
                (1.149,-.801,1.846,1.043,1.458))):
            x,y,d = s*(.70+w/2),(front+back)/2,back-front
            _stone("Battered outwork",x,y,w,d,low,high-.098,ashlar if i == 0 else cut,.112,.089)
            _plank("Pale rim over mineral band",(x,y,high-.046),(w-.090,d-.085,.113),lime)
            _plank("Narrow painted shadow reveal",(x,y,high-.132),(w-.097,d-.092,.069),teal if i == 1 else red)
            for sign in (-1,1):
                _plank("Inset termination",(x+sign*(w/2-.204), front+.061,high-.19),
                       (.096,.083,.216),rock)
        # Narrow doglegs on each wing flank the main processional ascent.
        for i in range(6):
            height=.522+(i+1)*.09
            _plank("Side terrace return stair",(s*1.548,-1.825+i*.103,(height+.45)/2),
                   (.471,.104,height-.45),cut if i%2 else ashlar)
        for dx in (-.289,.289):
            beam("Rampart stair cheek",(s*1.548+dx,-1.857,.608),(s*1.548+dx,-1.26,1.141),
                 .111,.119,rock,bevel=0)


def _gatehouse(rock, cut, lime, red, teal, ochre, dark):
    trim = Workshop("meso_sun",0,False,True)
    _stone("Closed rear wall",0,1.083,2.348,1.301,1.441,2.401,cut,.04)
    for s in (-1,1):
        x = .802*s
        _stone("Tapered jamb mass",x,.143,.862,1.060,1.449,2.445,lime,.064)
        _stone("Basalt door surround",.429*s,-.375,.143,.194,1.45,2.19,rock)
        _plank("Mineral reveal",(.547*s,-.407,1.924),(.072,.104,.799),red)
        _plank("Recessed wooden leaf",(.176*s,.047,1.808),(.34,.08,.732),material("wood_old_planks"))
        for z in (1.55,1.95):
            _plank("Cedar binding",(.177*s,-.010,z),(.333,.041,.053),dark)
        for i in range(2):
            _plank("Narrow ventilation slot",(s*1.176,.796+i*.43,1.994),(.049,.146,.409),dark)
        _stone("Lower side watch",1.466*s,.152,.682,1.17,1.421,2.102,cut,.061)
        _stone("Watch cornice",1.466*s,.152,.78,1.264,2.061,2.215,rock)
        _plank("Amber ribbon on watch",(1.466*s,.152,2.041),(.673,1.145,.063),ochre)
        for j in (-1,1):
            _plank("Slotted return",(1.799*s,.146+j*.26,1.806),(.062,.12,.274),dark)
            for k in (-1,1):
                _stone("Watch corner stone",s*1.466+j*.253,.15+k*.496,.241,.242,2.211,2.386,rock)
    _plank("Unlit passage", (0,.215,1.922),(.909,.14,.957),dark)
    _stone("Inset door lintel",0,-.276,1.061,.45,2.117,2.265,rock)
    _stone("Upper chamber shoulder",0,.569,2.521,2.124,2.263,2.523,lime)
    _plank("Painted frieze footing",(0,.569,2.431),(2.593,2.17,.088),red)
    _plank("Turquoise cornice",(0,.569,2.567),(2.632,2.217,.094),teal)
    _stone("Roof lip",0,.569,2.741,2.303,2.607,2.758,rock,.018)
    trim.strip("Four-ray altar frieze","carving_four_ray_sun",-1.28,1.28,-.548,-.548,2.41,.193)
    for s in (-1,1):
        trim.strip("Turned fretwork","carving_terrace_fret",s*1.326,s*1.326,
                   .567-s*1.081,.567+s*1.081,2.418,.18)
    _stone("Projecting sun lintel",0,-.57,.64,.186,2.244,2.797,rock)
    _sun_disc(0,-.661,2.514,.188,ochre,dark)
    # An open stepped comb with a high negative space, not a solid fourth terrace.
    for s in (-1,1):
        _stone("Split screen upright",s*.409,.47,.382,.493,2.73,3.373,cut,.021)
        _plank("Dressed screen edge",(s*.422,.215,3.066),(.282,.055,.53),red)
        _stone("Flanking comb",s*.769,.50,.319,.42,2.733,3.053,rock)
        for i in range(2):
            _plank("Parapet end",(s*1.182,.538+.913*i,2.872),(.239,.452,.24),cut)
    _stone("Broken skyline crown",0,.47,1.414,.578,3.337,3.486,rock)
    _plank("Tucked crown ribbon",(0,.47,3.478),(1.391,.564,.068),ochre)
    for j in (-1,0,1):
        _stone("Individual crown voussoir",j*.467,.47,.451,.614,3.501,3.623 if j == 0 else 3.591,cut)


def _stonework(rock,cut,red,teal,ochre,dark):
    # Stepped mineral meander. Larger reliefs live at the corners, giving
    # the outer profiles a sawtooth rhythm without painting the whole terrace.
    for s in (-1,1):
        for i in range(8):
            y = -1.527 + i*.46
            x = s*2.139
            _plank("Turquoise stepped return",(x,y+.033,.915),(.055,.147,.146),teal)
            _plank("Turn in the frieze",(x,y+.124,.865),(.058,.128,.046),teal)
        for x in (1.019,2.078):
            _stone("Stone bastion on the first landing",s*x,-1.561,.358,.434,.514,.913,rock,.044)
            _stone("Worn corner stone",s*x,-1.561,.386,.45,.893,1.024,cut)
            _plank("Paint on the landing", (s*x,-1.776,.844),(.218,.041,.052),red)
        for k in range(3):
            _stone("Terrace corner coping",s*2.336,1.711+k*.217,.239,.204,
                   .503,.72+.025*(k%2),rock)
        for k in (-1,0,1):
            _stone("Crown crenel",s*.918,1.339+.23*k,.253,.208,2.742,2.957,rock)
        _stone("Splayed base of the carved stela",s*.741,-2.22,.312,.439,.198,.454,rock,.031)
        _stone("Carved stela terminating the stair",s*.74,-2.249,.283,.351,.437,.731,cut)
        _plank("Banded stela cap",(s*.74,-2.255,.723),(.301,.374,.069),red)
        _sun_disc(.74*s,-2.421,.574,.084,ochre,dark)
        for offset in (.718,1.046):
            _plank("Front chevron return", (s*offset,-.550,2.472),(.115,.03,.134),ochre)
            _plank("Front chevron foot", (s*(offset+.061),-.550,2.449),(.132,.035,.052),ochre)


def _solaris(work):
    rock,cut = material("stone_rough"),material("stone_limestone")
    lime,ashlar = material("plaster_lime"),material("stone_ashlar")
    red = plain("Weathered iron oxide",(.423,.079,.032),.87)
    teal = plain("Copper carbonate",(.042,.278,.203),.88)
    ochre = plain("Sun-warmed yellow ochre",(.764,.423,.103),.73)
    dark = plain("Obsidian recesses",(.028,.021,.016),.91)
    _terraces(rock,cut,ashlar,lime,red,teal)
    _solar_stair(cut,rock,ochre,red)
    _gatehouse(rock,cut,lime,red,teal,ochre,dark)
    _stonework(rock,cut,red,teal,ochre,dark)
    for s in (-1,1):
        banner("meso_sun",work,(s*1.495,-.631,2.864),.404,.596,support="wood_old_planks",floor=1.45)


def build_castle(style, footprint, work):
    if tuple(footprint) != (5,5):
        raise ValueError(f"Citadel requires its registered five-tile site, got {footprint}")
    if style == "nordic_viking":
        _north()
    elif style == "meso_sun":
        _solaris(work)
    else:
        raise ValueError(f"No citadel workshop for {style}")
