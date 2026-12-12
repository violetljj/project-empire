"""Model the processes, not just a shed: sawpit, drying rack, mine gin and kibble."""
from math import cos, sin, pi, tau
import random

from building_fittings import team_cloth
from mesh import beam, box, material, mesh, plain, profile_z, tube


def block(name, p, size, mat, r=0):
    return box(name, p, size, mat, bevel=r)


def spar(a, b, mat, size=.045, depth=None):
    return beam("Pinned timber", a, b, size, depth or size, mat, bevel=0)


def drum_y(label, x, y, z, radius, length, mat, n=10):
    ring = [(x+radius*cos(tau*i/n), z+radius*sin(tau*i/n)) for i in range(n)]
    verts = [(xx, y+side*length*.5, zz) for side in (-1, 1) for xx, zz in ring]
    faces = [tuple(range(n)), tuple(reversed(range(n, n*2)))]
    faces += [(i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n)]
    return mesh(label, verts, faces, mat)


def ground(material_id):
    # The lip fades from a full tile footprint to a broken edge below the work.
    outline = [(-1,-.33),(-.93,-.79),(-.68,-.91),(-.28,-1),(.17,-.94),(.41,-.96),
               (.88,-.81),(1,-.56),(.94,-.17),(.98,.37),(.84,.86),(.33,.98),
               (-.08,.94),(-.66,1),(-.94,.76),(-.97,.35)]
    n = len(outline)
    verts = [(x*s,y*s,z) for s,z in ((1.,0),(.88,.048)) for x,y in outline]
    faces = [tuple(reversed(range(n))),tuple(range(n, n*2))]
    faces += [(i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n)]
    mesh("Tamped workyard feathered to the turf", verts, faces, material_id)


class Yard:
    def __init__(self, style, ore):
        self.style, self.ore = style, ore
        self.oak = material("wood_old_planks")
        self.plank = material("wood_planed")
        self.iron = material("metal_iron")
        self.dark = plain("Tarred heartwood", (.074, .037, .017), .88)
        self.foot = material("stone_rough" if ore else "stone_ashlar")
        self.team = team_cloth()
        self.flax = plain("Flax and sound sapwood", (.53, .335, .156), .87)
        self.brass = plain("Warm beaten fittings", (.47, .271, .094), .48, .52)
        self.chalk = plain("Chalk on the yard tally", (.80, .673, .417), .88)


def guild_cloth(a, x=-.695, y=-.195, top=.866):
    # The broad beam at the eave doubles as the rail of the yard sign. Sewn
    # points and appliqués are solids on the outside face, not coplanar quads.
    spar((x-.194,y,top+.025),(x+.194,y,top+.025),a.oak,.038)
    block("Suspended cloth", (x,y,top-.178),(.287,.026,.366),a.team)
    for s in (-1,1):
        block("Hem", (x+s*.136,y-.014,top-.178),(.011,.008,.35),a.brass)
        block("Buckle", (x+s*.099,y,top),(.032,.046,.067),a.team)
        spar((x+s*.134,y-.016,top-.348),(x,y-.016,top-.395),a.brass,.017)
    mesh("Point of pennant",[(x+u,y+v,top+w) for v in (-.011,.011) for u,w in
                            ((-.143,-.345),(.143,-.345),(0,-.401))],
         [(0,1,2),(3,5,4),(0,3,4,1),(1,4,5,2),(2,5,3,0)],a.team)
    def mark(u,v,r,s,t=.019):
        spar((x+u,y-.022,top-.177+v),(x+r,y-.022,top-.177+s),a.chalk,t,.010)
    if a.style == "west_europe":
        mark(0,-.124,0,.105,.039)
        mark(-.087,.022,.087,.022,.034)
    elif a.style == "desert_oasis":
        for i in range(8):
            lo = pi*.3+i*pi*1.4/8
            hi = lo + pi*1.4/8
            mark(.085*cos(lo),.09*sin(lo),.085*cos(hi),.09*sin(hi))
    elif a.style in ("steppe_nomad","nordic_viking"):
        for v in (-.083,.006):
            mark(-.09,v,0,v+.068)
            mark(.09,v,0,v+.068)
    elif a.style == "byzantine_med":
        for v in (-.088,-.045,0,.045,.088):
            mark(v*.18,-.082,v,.101-abs(v)*.4)
    elif a.style == "ironforge_guild":
        mark(-.083,.069,.083,.069,.041)
        mark(0,-.102,0,.066,.041)
        mark(-.048,-.102,.048,-.102,.022)
    else:
        for i in range(4):
            u,v=.099*cos(pi*i/4),.099*sin(pi*i/4)
            mark(-u,-v,u,v)


def shed(a):
    # Load-bearing crucks: deep sockets on split stone plinths. The central bay
    # stays open on three sides. A vented saw loft shields the stacked lumber.
    for y in (-.118,.704):
        for x in (-.713,.346):
            sign = 1 if x < 0 else -1
            block("Sandstone socket", (x,y,.125), (.183,.177,.178),a.foot,.014)
            block("Jowled post", (x,y,.516), (.10,.109,.782),a.dark,.005)
            block("Joint cap", (x,y,.872), (.164,.163,.076),a.oak)
            block("Iron shoe", (x,y,.22), (.118,.124,.042),a.iron)
            spar((x,y,.595),(x+sign*.261,y,.913),a.oak,.075)
            spar((x,y,.656),(x,y+(.208 if y < 0 else -.208),.905),a.oak,.061)
        block("Eaves plate",(-.185,y,.921),(1.418,.146,.108),a.oak,.008)
    for x in (-.716, .348):
        block("Tie", (x,.29,.904),(.099,1.074,.092),a.dark)
        block("Floor sleeper", (x,.29,.097),(.097,.95,.098),a.oak)
    block("Windbreak sill",(-.184,.696,.142),(1.151,.117,.211),a.foot,.012)
    for i in range(8):
        block("Ship-lapped back wall",(-.607+.119*i,.703,.506),(.115,.059,.646),
              a.plank if i%3 == 1 else a.oak)
    spar((-.65,.656,.21),(.328,.656,.819),a.dark,.072)
    for i in range(7):
        block("Removable floor boards", (-.185,-.059+i*.117,.149),(1.08,.111,.034),a.plank)
    for x in (-.575,-.18,.216):
        block("Beam ends", (x,.293,.919),(.054,1.091,.069),a.dark)
    guild_cloth(a)


def sawyer(a):
    bark = material("wood_bark")
    # Sawn bundles still show a wavy ring of bark around the heartwood.
    for y in (-.432,.433):
        block("Stack sleeper", (.685,y,.108),(.528,.086,.108),a.oak)
        for x in (.454,.914):
            block("Stack stake", (x,y,.262),(.049,.077,.443),a.oak)
    for i,(x,z) in enumerate(((.583,.268),(.793,.268),(.686,.452))):
        length = [1.423,1.293,1.396][i]
        drum_y("Bark-on log",x,.016,z,.107,length,bark)
        for side in (-1,1):
            drum_y("End grain",x,.016+side*length*.5,z,.091,.009,a.flax)
            drum_y("Growth rings",x,.016+side*(length*.5+.006),z,.053,.006,a.plank)
    for y in (-.486,.406):
        tube("Willow lash",[(.468,y,.194),(.472,y,.304),(.615,y,.555),(.755,y,.554),
                            (.894,y,.323),(.901,y,.187)],.014,a.flax,sides=6)
    for x in (-.483,.09):
        for s in (-1,1):
            spar((x,-.546+s*.186,.046),(x,-.546-s*.092,.468),a.dark,.066)
    block("Trestle stay",(-.20,-.546,.288),(.746,.072,.066),a.plank)
    tube("Rough trunk in the cradle",[(-.787,-.546,.415),(.379,-.546,.415)],.096,bark,sides=12)
    for end in (-.79,.38):
        tube("Sawcut",[(end-.003,-.546,.415),(end+.003,-.546,.415)],.084,a.flax,sides=11)
    # A bow saw resting against the split trunk; tension cord runs across
    # both projecting cheeks, with a pale wooden stretcher between them.
    for x in (-.408,.034):
        spar((x,-.769,.067),(x,-.573,.594),a.oak,.03)
    spar((-.425,-.686,.304),(.053,-.686,.304),a.flax,.038)
    spar((-.40,-.593,.545),(.032,-.593,.545),a.dark,.014)
    block("Iron saw plate",(-.187,-.737,.154),(.454,.012,.074),a.iron)
    for row in range(4):
        for i in range(2):
            block("Slabs drying on edge",(-.18+.009*row,.306+i*.17,.197+.065*row),
                  (.904-.024*row,.152,.059),a.oak if (i+row)%3==1 else a.plank)


def headframe(a):
    # Four splayed legs and a projecting crown sheave directly above the kibble.
    for y, head_y, centre, spread, top in ((-.67,-.491,.555,.294,.555),(.186,-.352,.778,.113,.704)):
        for s in (-1,1):
            x=centre+s*spread
            block("Foot of pit frame",(x,y,.116),(.154,.165,.136),a.foot,.011)
            spar((x,y,.135),(top+s*min(spread,.197),head_y,1.586),a.dark,.088,.096)
        for z in (.652,1.298):
            t=(z-.135)/1.451
            mid=centre+(top-centre)*t
            span=spread+(min(spread,.197)-spread)*t
            block("Lateral brace",(mid,y+(head_y-y)*t,z),(span*2+.076,.098,.061),a.oak)
    for s in (-1,1):
        x=.555+s*.197
        block("Double cantilever",(x,-.562,1.572),(.087,.575,.095),a.oak,.008)
        spar((x,-.516,1.318),(x,-.731,1.583),a.plank,.055)
    block("Front crosshead",(.555,-.632,1.598),(.524,.097,.102),a.dark)
    block("Rear crosshead",(.594,-.352,1.598),(.578,.097,.102),a.dark)
    # Rope passes over a grooved sheave, its load hangs clear of the front legs.
    for side in (-1,1):
        y=-.788+side*.052
        for i in range(12):
            t=i*tau/12
            u=t+tau/12
            spar((.555+.108*cos(t),y,1.710+.108*sin(t)),
                 (.555+.108*cos(u),y,1.710+.108*sin(u)),a.iron,.023,.021)
        for t in (0,pi/3,2*pi/3):
            dx,dz=.108*cos(t),.108*sin(t)
            spar((.555-dx,y,1.710-dz),(.555+dx,y,1.710+dz),a.plank,.024)
    spar((.555,-.631,1.606),(.555,-.676,1.710),a.iron,.06)
    drum_y("Sheave pin",.555,-.777,1.710,.036,.225,a.brass)
    tube("Haul line",[(.143,-.788,.411),(.459,-.788,1.757),(.499,-.788,1.812),
                      (.556,-.788,1.826),(.633,-.788,1.79),(.671,-.788,1.712),
                      (.671,-.788,.814)],.014,a.flax,sides=6)
    for s in (-1,1):
        spar((.671,-.788,.833),(.671+s*.133,-.788,.649),a.iron,.015)
    profile_z("Oak kibble",[(.103,.43),(.148,.665),(.126,.669),(.119,.612)],
              a.oak,center=(.671,-.788),sides=12,cap=True)
    for z,r in ((.461,.115),(.621,.147)):
        profile_z("Forged hoop",[(r,z),(r+.005,z+.026)],a.iron,center=(.671,-.788),sides=12)
    # The winding axle is cradled between the two cheek boards.
    for y in (-.894,-.56):
        block("Winch bearing",(.14,y,.234),(.133,.076,.376),a.oak,.008)
    drum_y("Winch",.14,-.725,.394,.086,.432,a.dark)
    drum_y("Wound fibre",.14,-.728,.394,.096,.191,a.flax)
    drum_y("Crank spindle",.14,-.924,.394,.045,.116,a.brass)
    spar((.14,-.955,.394),(.019,-.955,.285),a.iron,.037)


def ore_bay(a):
    rng = random.Random(17)
    headframe(a)
    # Ore within a low lapped hopper. The broken faces vary with the mineral.
    for z in (.12,.249):
        for y in (-.763,-.238):
            block("Sorting bin",(-.449,y,z),(.752,.061,.12),a.oak)
        for x in (-.799,-.099):
            block("Closed ends",(x,-.50,z),(.053,.49,.123),a.plank)
    block("Bed of tailings",(-.45,-.50,.197),(.662,.452,.218),a.foot)
    for x in (-.788,-.111):
        for y in (-.804,-.191):
            block("Stapled bin",(x,y,.221),(.056,.054,.357),a.dark)
    for i in range(3):
        for j in range(3):
            x,y=-.648+i*.197,-.65+j*.146
            z=.308+.037*(1-(i-1)**2)+rng.uniform(-.025,.025)
            verts=[(x+u*rng.uniform(.048,.116),y+v*rng.uniform(.052,.091),z+s*rng.uniform(.05,.123))
                   for s in (-1,1) for u,v in ((0,-1),(1,0),(0,1),(-1,0))]
            faces=[(0,3,2,1),(4,5,6,7)]+[(k,(k+1)%4,4+(k+1)%4,4+k) for k in range(4)]
            mesh("Freshly split ore",verts,faces,[a.foot,a.brass,a.iron][rng.choice((0,0,0,1,2))])
    for x in (-.432,-.089):
        profile_z("Casks of concentrate",[(.132,.165),(.16,.367),(.139,.594)],a.plank,
                  center=(x,.279),sides=12,cap=True)
        for z in (.204,.512):
            profile_z("Cask collar",[(.153,z),(.153,z+.029)],a.iron,center=(x,.279),sides=12)


def build(role, style, footprint, work):
    from artisan_production_roofs import canopy
    if tuple(footprint) != (2,2):
        raise ValueError(f"Expected 2x2 workplace: {footprint}")
    ground("terrain_dry_track" if style in ("desert_oasis","steppe_nomad") else "terrain_dirt_road")
    a = Yard(style, role == "mining_camp")
    a.work = work
    shed(a)
    canopy(a)
    if a.ore:
        ore_bay(a)
    else:
        sawyer(a)
