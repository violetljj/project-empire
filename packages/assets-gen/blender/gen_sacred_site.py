"""Ruined solar sanctuary with a processional stair, a broken colonnade and a votive flame."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, palette
from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from pbr_craft import finish_pbr
from royal_masonry import remove_buried_faces, spun


SWATCHES = {
    'basalt': ('535e64','granite'), 'grey': ('89918d','granite'),
    'chalk': ('b7b8a6','stone'), 'sunward': ('c5c3ad','stone'),
    'lichen': ('82936b','granite'), 'earth': ('746c55','earth'),
    'moss': ('74854f','leaf'), 'fern': ('99a55e','leaf'),
    'verdigris': ('587b70','bronze'), 'bronze': ('a7814d','bronze'),
    'gilt': ('d1a660','gold'), 'incised': ('555e59','stone'),
    'honey': ('f6a936','honey'), 'heart': ('ffe7a4','heart'),
}


def course(g, inner, outer, z, height, count, twist, cap):
    """Stepped voussoirs with an open joint and a chipped, sloping outer edge."""
    for i in range(count):
        a = twist+i*tau/count+.009
        b = twist+(i+1)*tau/count-.009
        mid=(a+b)/2
        nick=.013+.009*(1+sin(19.3*i+twist))
        top=z+height
        outer_r=outer+.006*sin(i*2.1)
        angles=(a,mid,b)
        rings=[]
        for level,ro,ri in ((z,outer_r-.008,inner+.004),(top-.014,outer_r,inner),
                            (top,outer_r-nick,inner+.008)):
            rings.append([(r*cos(t),r*sin(t),level) for r,t in
                          [(ro,t) for t in angles]+[(ri,t) for t in reversed(angles)]])
        shade=('grey','chalk','grey','lichen','chalk')[i%5]
        g.rings(rings,['basalt']+[shade]*6+['sunward' if i%4 else 'lichen']*6+[cap[i%len(cap)]])


def paving(g):
    # The approach is open to the south. The three columns sit behind and beside the flame.
    outline=[(.754*(1+.024*sin(3*t))*cos(t),.728*(1+.025*cos(5*t))*sin(t))
             for t in (i*tau/18 for i in range(18))]
    g.horizontal(outline,0,.048,'earth')
    course(g,.31,.710,.040,.071,12,pi/12,('grey','lichen','chalk'))
    course(g,.28,.591,.102,.076,10,pi/10,('chalk','grey','sunward'))
    g.pillar(0,0,.047,.335,.332,.141,'basalt',20)
    for i in range(10):
        a=pi/10+(i+.5)*tau/10
        radial=Vector((cos(a),sin(a),0))
        side=Vector((-sin(a),cos(a),0))
        center=radial*.452+Vector((0,0,.179))
        # A family of split lozenges forms an inlaid solar calendar on the top course.
        for sign in (-1,1):
            pts=[center+radial*.071,center+side*.028*sign,center-radial*.062,
                 center+side*.011*sign]
            g.solid(pts,[(0,1,3),(1,2,3)],'verdigris' if i%3 else 'bronze')
    for i in range(8):
        a=i*tau/8
        pts=[(r*cos(t),r*sin(t),.189) for r,t in
             ((.32,a),(.18,a+.14),(.135,a),(.18,a-.14))]
        g.solid(pts,[(0,1,2),(0,2,3)],'gilt' if i%2==0 else 'verdigris')


def column(g,x,y,h,width,turn):
    """Sun-bleached, lobed limestone shaft. Each lip fractures on a different plane."""
    base=.168
    spun(g,x,y,[(base,.141),(base+.034,.152),(base+.060,.145),
                (base+.078,.115),(base+.101,.110)],8,
         ['basalt','chalk','grey','lichen'],turn)
    bottom=base+.099
    n=16
    rings=[]
    for rise,scale in ((0,.96),(.13,1.04),(.70,.91),(1,.86)):
        ring=[]
        for j in range(n):
            a=turn+j*tau/n
            r=width*scale*(1 if j%2 else .84)
            chip=(.057*sin(a+turn)+.021*cos(3*a)-.040*(j in (3,4))) if rise==1 else 0
            ring.append((x+r*cos(a)+.018*rise,y+r*sin(a)-.008*rise,bottom+h*rise+chip))
        rings.append(ring)
    colors=['grey']+['chalk' if j%4 else 'lichen' for j in range(n)]
    colors+=['sunward' if j%2 else 'grey' for j in range(n)]*2+['chalk']
    g.rings(rings,colors)
    # Replace the flat end cap with the fractured crown below.
    g.faces.pop()
    g.materials.pop()
    # Fresh break: slivered facets rise from the surviving lip to an uneven fracture ridge.
    crest=(x+.017,y-.005,bottom+h+.024)
    for j in range(n):
        g.solid([rings[-1][j],rings[-1][(j+1)%n],crest],[(0,1,2)],
                ('grey','chalk','sunward')[j%3])
    for j in (1,3,5):
        a=turn+j*pi/4
        center=Vector((x+width*cos(a),y+width*sin(a),bottom+.10+h*.23))
        tangent=Vector((-sin(a),cos(a),0))
        up=Vector((0,0,1))
        g.solid([center-up*.044,center+tangent*.016,center+up*.055,center-tangent*.016],
                [(0,1,2,3)],'verdigris')


def brazier(g):
    # Open dish: the profile returns inwards to the coal bed under its folded rim.
    spun(g,0,0,[(.186,.112),(.205,.144),(.227,.138),(.241,.100),
                (.283,.077),(.347,.076),(.370,.105),(.390,.128)],12,
         ['bronze','gilt','bronze','verdigris','verdigris','gilt','bronze'],pi/12)
    profile=[(.383,.096),(.414,.135),(.467,.200),(.482,.214),
             (.501,.209),(.505,.189),(.473,.153),(.452,.075)]
    spun(g,0,0,profile,14,['verdigris','bronze','gilt','bronze','gilt','bronze','basalt'])
    for j in range(7):
        a=j*tau/7
        def pt(r,offset,z):
            return (r*cos(a)-offset*sin(a),r*sin(a)+offset*cos(a),z)
        g.solid([pt(.129,0,.409),pt(.177,.018,.456),pt(.204,0,.483),
                 pt(.177,-.018,.456),pt(.186,0,.454)],
                [(0,1,4),(1,2,4),(2,3,4),(3,0,4)],'gilt')
    # Twisted, flattened tongues let the amber edge remain visible around a brighter core.
    for j,(x,y,h,r,yaw,tag) in enumerate(((0,0,.343,.085,.6,'honey'),(.035,-.041,.244,.051,2.8,'heart'),
                                          (-.077,.007,.194,.044,4.,'honey'),(.063,.022,.176,.046,.2,'honey'))):
        rings=[]
        sides=7 if j==0 else 6
        for t,s in ((0,.61),(.21,1),(.48,.72),(.70,.49),(.88,.25),(1,.025)):
            cx=x+.065*sin(t*pi*1.43+j*.63)*t
            cy=y+.037*(1-cos(t*pi))*t
            ring=[]
            for k in range(sides):
                a=yaw+k*tau/sides+t*.84
                ring.append((cx+r*s*cos(a),cy+.75*r*s*sin(a),.46+t*h))
            rings.append(ring)
        g.rings(rings,tag)


def undergrowth(g):
    for j,(x,y,z,s) in enumerate(((-.49,-.34,.10,.9),(-.39,.39,.17,1.),
                                 (.48,.14,.18,.75),(.55,-.28,.105,1.),
                                 (-.27,-.52,.11,.78),(.22,.53,.12,.95))):
        for k in range(5):
            a=k*2.40+j
            root=Vector((x+.020*cos(a),y+.020*sin(a),z))
            axis=Vector((cos(a),sin(a),0))
            side=Vector((-sin(a),cos(a),0))
            mid=root+axis*.035*s+Vector((0,0,.044*s))
            tip=root+axis*(.075+.008*(k%3))*s+Vector((0,0,.059*s))
            g.solid([root,mid+side*.013*s,mid+Vector((0,0,.007)),mid-side*.013*s,tip],
                    [(0,1,2),(0,2,3),(1,4,2),(2,4,3)],'fern' if k%3 else 'moss')


def sanctuary():
    g=Joinery()
    paving(g)
    column(g,-.398,.279,.608,.104,.29)
    column(g,.126,.468,.401,.094,-.39)
    column(g,.457,-.018,.237,.109,1.24)
    brazier(g)
    undergrowth(g)
    remove_buried_faces(g)
    lo,hi=[Vector([fn(v[i] for v in g.verts) for i in range(3)]) for fn in (min,max)]
    center=Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))
    g.verts=[v-center for v in g.verts]
    mat=palette({k:v[0] for k,v in SWATCHES.items()})
    obj=g.object('Sanctuary of the returning sun',mat,ao=True)
    flames={'honey':make_pbr_material('MAT_VOTIVE_AMBER',(.93,.29,.027,1),roughness=.41,
                                       emission_color=(1,.321,.038,1),emission_strength=2.1),
            'heart':make_pbr_material('MAT_VOTIVE_GOLD',(1,.70,.23,1),roughness=.40,
                                       emission_color=(1,.73,.26,1),emission_strength=3.0)}
    finish_pbr(obj,[SWATCHES[k][1] for k in g.materials],emissive_materials=flames)
    return obj


if __name__=='__main__':
    directory,only=generator_args()
    for name in selected_assets(('sacred_site',),only,key=str):
        reset_scene()
        sanctuary()
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)
