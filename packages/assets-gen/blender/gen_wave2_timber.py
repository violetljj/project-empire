"""The stockade postern and the open beacon tower of the western march."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mathutils import Vector
from building_craft import Joinery, palette
from common_utils import add_socket, export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from pbr_craft import finish_pbr
from royal_masonry import clipped, place, spun


PAINT = {
    'bark': ('594235','bark'), 'adze': ('946242','wood'), 'split': ('b48651','wood'),
    'pale': ('bd9569','endgrain'), 'wood': ('785039','wood'), 'bast': ('c39969','rope'),
    'iron': ('515860','armour'), 'brass': ('bd9350','bronze'), 'bone': ('ddcba4','cloth'),
    'mortar': ('68675e','masonry'), 'granite': ('999589','granite'), 'stone': ('aca48d','stone'),
    'schist': ('797e77','stone'), 'moss': ('78815b','earth'), 'soil': ('8d7659','earth'),
    'path': ('ae9170','earth'), 'cinder': ('69372a','stone'), 'flame': ('eb7139','plaster'),
    'heart': ('ffca6b','amber'),
}


def hewn_log(g, start, end, diameter, tip=None, sides=9):
    """An adzed log with its own endgrain and tapering debarked streaks."""
    a,b = Vector(start),Vector(end)
    axis = (b-a).normalized()
    u = axis.cross(Vector((0,0,1)) if abs(axis.z)<.93 else Vector((0,1,0))).normalized()
    v = axis.cross(u)
    tip = diameter*.91 if tip is None else tip
    rings = []
    for t,w in ((0,diameter*.93),(.035,diameter),(.71,diameter*.34+tip*.66),(1,tip)):
        ring = []
        for i in range(sides):
            angle = tau*(i+.17)/sides
            r = w*.5*(1+.038*sin(13*i+.7*t))
            ring.append(a.lerp(b,t)+r*(u*cos(angle)+v*sin(angle)))
        rings.append(ring)
    bark = [('adze','wood','bark','wood','adze','wood','bark')[i%7] for i in range(sides)]
    g.rings(rings,['pale']+bark*3+['pale'])


def breeze(g,x,y,z,width,drop):
    """A short, two-tailed pennon with a visible fold and narrow woven heading."""
    g.stick((x,y,z-drop-.06),(x,y,z+.045),.022,'wood',n=6)
    spun(g,x,y,[(z+.042,.010),(z+.058,.020),(z+.075,.005)],7,['brass','brass'])
    def point(t,height):
        return (x+t*width,y+.058*sin(t*5.5),z-.026*t+height*drop)
    for a,b in ((0,.12),(.12,.53),(.53,.72)):
        strip = [point(a,0),point(b,0),point(b,-1),point(a,-1)]
        g.rings([strip,[(px,py+.007,pz) for px,py,pz in strip]],'bone' if a==0 else 'team')
    for top,mid,outer in ((0,-.5,1),(-1,-.5,.95)):
        tri = [point(.72,top),point(outer,top+.05),point(.72,mid)]
        g.rings([tri,[(px,py+.007,pz) for px,py,pz in tri]],'team')


def gate_leaf(g, s):
    # The opening follows the X axis of the existing stockade. Upper slats leave
    # a sightline under the walk; the lower doors are heavy, uninterrupted oak.
    colors = ('split','adze','wood','adze','split')
    for i in range(5):
        x = s*(.043+i*.064)
        top = .716+.042*cos(i*.65)
        w = .061
        g.front([(x-w/2,.056),(x+w/2,.056),(x+w/2,top-.016),
                 (x+w*.29,top),(x-w*.32,top+.003),(x-w/2,top-.009)],
                -.035,.079,colors[i])
    g.stick((s*.029,.065,.113),(s*.294,.065,.591),.046,'split')
    for level in (.159,.552):
        # Lenticular strap tips and selected nailheads stay visible in the HUD silhouette.
        xs = (.005,.074,.224,.277,.318,.325)
        half = (.003,.020,.018,.030,.026,.010)
        outer = [(s*x,level+h) for x,h in zip(xs,half)]
        outer += [(s*x,level-h) for x,h in reversed(list(zip(xs,half)))]
        g.front(outer,-.047,.017,'iron')
        for x in (.103,.225,.290):
            g.stick((s*x,-.057,level),(s*x,-.045,level),.019,'brass',n=6)
        g.pillar(s*.324,-.028,level-.039,.020,.020,.078,'iron',8)
        g.box(s*.17,.058,level-.019,.288,.032,.038,'wood')
    # A short forged handle: two standoffs lift the knuckle off its escutcheon.
    g.front([(s*.053,.32),(s*.080,.35),(s*.064,.409),(s*.039,.386)],-.048,.013,'iron')
    for z in (.344,.384):
        g.stick((s*.059,-.043,z),(s*.059,-.078,z),.016,'brass',n=6)
    g.stick((s*.059,-.077,.344),(s*.059,-.077,.384),.019,'iron',n=6)


def palisade_gate(g):
    # A worn crossing gives the entrance depth while leaving neighbouring wall sockets clear.
    clipped(g,0,0,0,.99,.64,.029,'soil',.064)
    g.horizontal([(-.307,-.32),(.34,-.32),(.30,-.08),(.318,.32),
                  (-.325,.32),(-.298,.12)],.028,.006,'path')
    for s in (-1,1):
        x=s*.388
        gate_leaf(g,s)
        hewn_log(g,(x,0,.026),(x+s*.008,0,1.012),.142,.122,10)
        spun(g,x+s*.008,0,[(1.008,.059),(1.047,.054),(1.111,.011)],10,['pale','pale'])
        for y in (-.215,.215):
            hewn_log(g,(x,y,.045),(x,y*.15,.525),.065,.053,7)
            clipped(g,x,y,.031,.105,.098,.071,'schist',.02)
        for z in (.126,.603,.815):
            g.pillar(x,0,z,.073,.072,.024,'iron' if z<.7 else 'bast',10)
        # Knee braces cradle the projecting wall-walk between the king posts.
        for y in (-.087,.087):
            hewn_log(g,(x,y,.655),(x-s*.157,y,.832),.055,.05,7)
    for y in (-.102,.102):
        hewn_log(g,(-.491,y,.852),(.491,y,.852),.079,.077)
    for i in range(11):
        clipped(g,(i-5)*.080,0,.883,.078,.295,.027,
                ('split','adze','split','wood')[i%4],.005)
    for y in (-.124,.124):
        for x in (-.352,0,.352):
            g.stick((x,y,.903),(x,y,1.042),.029,'wood',n=6)
        g.stick((-.398,y,1.032),(.398,y,1.032),.036,'adze',n=7)
    breeze(g,-.362,.105,1.192,.244,.101)


def flame(g,x,y,z,rise,rad,lean,color):
    rings=[]
    for t,w in ((0,.57),(.25,1),(.58,.61),(.80,.26),(1,.025)):
        cx=x+lean*(t*t-.26*sin(t*tau))
        cy=y+.024*sin(t*4)
        rings.append([(cx+rad*w*cos(a*tau/7+t*.67),cy+rad*w*.77*sin(a*tau/7+t*.67),z+t*rise)
                      for a in range(7)])
    g.rings(rings,color)


def beacon(g, level):
    """Open wrought basket with seven tapered ribs and a forked, windblown flame."""
    spun(g,0,0,[(level,.094),(level+.035,.073),(level+.081,.063),
                (level+.096,.116),(level+.134,.145)],12,['granite','iron','brass','iron'])
    for z,r in ((.197,.179),(.252,.194)):
        # Thin annular bands surround the fire without covering it with a lid.
        for i in range(14):
            a,b = tau*i/14,tau*(i+1)/14
            panel=[(q*cos(t),q*sin(t)) for t,q in ((a,r-.014),(a,r),(b,r),(b,r-.014))]
            g.horizontal(panel,level+z,.018,'iron')
    for i in range(7):
        a=tau*i/7
        bend=[(r*cos(a+d),r*sin(a+d),level+h) for h,r,d in
              ((.114,.117,-.14),(.182,.171,-.07),(.256,.188,0),(.292,.184,.03))]
        for p,q in zip(bend,bend[1:]):
            g.stick(p,q,.024,'iron',n=5)
    for i in range(5):
        a=tau*i/5
        g.stick((-.105*cos(a),-.105*sin(a),level+.136),
                (.14*cos(a),.14*sin(a),level+.165),.048,'cinder',n=7)
    for i,(x,y,rise,rad,lean) in enumerate(((-.061,.029,.248,.068,.035),
                                              (.087,.033,.161,.053,.026),
                                              (.028,.010,.335,.070,.050),
                                              (-.029,-.071,.204,.057,.006))):
        flame(g,x,y,level+.152,rise,rad,lean,'heart' if i in (1,2) else 'flame')


def outpost(g):
    clipped(g,0,0,0,.844,.862,.042,'soil',.102)
    clipped(g,0,.013,.031,.67,.64,.020,'moss',.093)
    # Broad, low bonded piers pin four splayed oak feet beneath an open trestle.
    for sx in (-1,1):
        for sy in (-1,1):
            x,y=sx*.232,sy*.218
            clipped(g,x,y,.042,.167,.176,.085,'schist',.027)
            clipped(g,x,y,.119,.154,.158,.090,'granite',.019)
            clipped(g,x,y,.202,.164,.172,.049,'stone',.022)
            hewn_log(g,(x,y,.243),(sx*.159,sy*.146,1.415),.099,.075,8)
            for z,step in ((.365,.10),(.775,.46),(1.265,.87)):
                g.pillar(x+step*(sx*.159-x),y+step*(sy*.146-y),z,.048,.048,.032,
                         'bast' if z<1 else 'iron',8)
    for i in range(4):
        # A consistent truss round all four faces keeps the lattice readable on rotation.
        face = Joinery()
        for z,w,y in ((.395,.46,-.210),(.804,.408,-.184),(1.243,.358,-.155)):
            face.stick((-w/2,y,z),(w/2,y,z),.051,'wood')
        for side in (-1,1):
            face.stick((side*.211,-.209,.425),(-side*.191,-.176,.777),.037,
                       'adze' if side>0 else 'wood')
            face.stick((side*.181,-.177,.831),(-side*.164,-.155,1.226),.038,
                       'split' if side>0 else 'adze')
            face.stick((side*.161,-.15,1.099),(side*.237,-.234,1.350),.051,'wood')
        # Fascias, square balusters and a two-rail gallery overlook the approach.
        face.box(0,-.248,1.330,.522,.042,.077,'wood')
        for x in (-.221,0,.221):
            face.box(x,-.239,1.396,.032,.037,.172,'adze')
        face.box(0,-.238,1.478,.493,.030,.029,'split')
        face.stick((-.267,-.239,1.567),(.267,-.239,1.567),.042,'adze',n=6)
        place(g,face,0,0,yaw=i*pi/2)
    for i in range(7):
        clipped(g,(i-3)*.077,0,1.383,.076,.545,.031,
                ('split','wood','adze')[i%3],.005)
    # The leaning ladder runs in front of the lattice, then bends over the landing.
    for x in (.061,.184):
        hewn_log(g,(x,-.397,.050),(x,-.256,1.56),.029,.028,6)
    for i in range(13):
        t=(i+.5)/13
        y=-.397+.141*t
        z=.060+1.353*t
        g.stick((.054,y-.007,z),(.191,y-.007,z),.025,'split',n=6)
    for i in range(4):
        z=.077+i*.038
        hewn_log(g,(-.345,.022+.013*i,z),(-.321,.216+.005*i,z+.013),.041,.032,6)
    beacon(g,1.418)
    hewn_log(g,(-.220,.218,1.391),(-.220,.218,1.995),.037,.024,7)
    breeze(g,-.220,.218,1.988,.347,.136)


RECIPES = [('palisade_gate',palisade_gate),('outpost',outpost)]


def build_one(name,recipe):
    reset_scene()
    g=Joinery()
    recipe(g)
    materials=palette({tag: fields[0] for tag,fields in PAINT.items()})
    profiles={tag: fields[1] for tag,fields in PAINT.items()}
    profiles['team']='team'
    obj=g.object(name,materials,ao=True)
    finish_pbr(obj,[profiles[tag] for tag in g.materials])
    if name=='outpost':
        add_socket('SOCKET_FIRE_01',(0,0,1.708))
    return obj


def build(outdir,only=None):
    for name,recipe in selected_assets(RECIPES,only):
        build_one(name,recipe)
        export_glb(str(outdir/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)


if __name__=='__main__':
    build(*generator_args())
