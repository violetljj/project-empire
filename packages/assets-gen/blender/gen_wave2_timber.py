"""The stockade postern and the open beacon tower of the western march."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import bmesh
from mathutils import Vector
from building_craft import Joinery, palette
from common_utils import add_socket, export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from pbr_craft import finish_pbr
from royal_masonry import clipped, place, spun
from m18_w2_frontier_wildlife_timber import center_mesh, lookout as outpost, postern as palisade_gate
from m18_w2_frontier_wildlife_timber_craft import FINISHES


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


RECIPES = [('palisade_gate',palisade_gate),('outpost',outpost)]


def build_one(name,recipe):
    reset_scene()
    g=Joinery()
    parts = recipe(g)
    offset = None if parts else center_mesh(g)
    paints = PAINT | FINISHES
    materials=palette({tag: fields[0] for tag,fields in paints.items()})
    profiles={tag: fields[1] for tag,fields in paints.items()}
    profiles['team']='team'
    obj=g.object(name,materials,ao=True)
    finish_pbr(obj,[profiles[tag] for tag in g.materials])
    if parts:
        # Split the finished atlas in bind space, keeping the shared material,
        # vertex pigments and UVs at both sides of the closed doors.
        assert len(obj.data.vertices) == len(g.verts)
        root=bpy.data.objects.new(name+'_assembly',None)
        bpy.context.collection.objects.link(root)
        for part_name,first,end,pivot in parts:
            data=obj.data.copy()
            bm=bmesh.new()
            bm.from_mesh(data)
            bmesh.ops.delete(bm,geom=[v for v in bm.verts if not first <= v.index < end],context='VERTS')
            for v in bm.verts:
                v.co -= Vector(pivot)
            bm.to_mesh(data)
            bm.free()
            data.name = part_name+'_surface'
            module=bpy.data.objects.new(part_name,data)
            bpy.context.collection.objects.link(module)
            module.parent=root
            module.location=pivot
        bpy.data.objects.remove(obj,do_unlink=True)
        return root
    if name=='outpost':
        add_socket('SOCKET_FIRE_01',Vector((.405,-.240,1.222))+offset)
    return obj


def build(outdir,only=None):
    for name,recipe in selected_assets(RECIPES,only):
        build_one(name,recipe)
        export_glb(str(outdir/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)


if __name__=='__main__':
    build(*generator_args())
