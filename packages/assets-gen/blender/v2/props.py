"""Grounded medieval props for the Blackwood village and road edges."""

from math import cos, sin, tau
from random import Random

import numpy as np

from building_fittings import banner
from foliage import image_texture
from mesh import UV_SURFACE, beam, box, mesh, plain, profile_z, tube

PROP_KEYS=("fence","haystack","barrel","cart","flagpole","campfire")


def fence():
    for x in (-.78,0,.77):
        profile_z("Weathered oak fence post",[(.080,0),(.077,.77),(.064,.85)],
                  "wood_bark",center=(x,0),sides=8,cap=True)
    for z in (.29,.62):
        beam("Split oak fence rail",(-.85,-.026,z),(.86,-.048,z+.046),.112,.070,"wood_old_planks")
    for x in (-.39,.37):
        beam("Lapped fence tie",(x-.15,-.035,.24),(x+.12,-.046,.66),.062,.042,"wood_old_planks")
    for x in (-.78,0,.77):
        for z in (.335,.663):
            beam("Peg driven through the rail",(x,-.079,z),(x,.052,z),.029,.030,
                 "wood_planed",bevel=.004)


def haystack():
    rng=Random(541)
    rings=[(.52,0),(.56,.095),(.55,.31),(.46,.57),(.28,.77),(.12,.82)]
    sides=22
    points=[]
    for level,(radius,z) in enumerate(rings):
        for i in range(sides):
            a=tau*i/sides
            r=radius*rng.uniform(.86,1.13)
            points.append((r*cos(a),r*sin(a)*.86,z+(0 if level==0 else rng.uniform(-.036,.036))))
    faces=[tuple(range(sides))[::-1],tuple(range(len(points)-sides,len(points)))]
    for level in range(len(rings)-1):
        start=sides*level
        for j in range(sides):
            k=(j+1)%sides
            faces.append((start+j,start+k,start+k+sides,start+j+sides))
    mesh("Handswept mound of cut straw",points,faces,"thatch_straw",smooth=True)
    for i in range(16):
        a=i*tau/16
        x,y=cos(a),sin(a)*.86
        lift=rng.uniform(-.11,.09)
        tube("Loose overhanging straw bundle",[(.55*x,.55*y,.25+lift),(.53*x,.53*y,.42+lift),
             (.43*x,.43*y,.57+lift)],.014,"thatch_straw",sides=5)
        for end in range(3):
            spread=.61+end*.043
            beam("Loose ground straw",((spread-.093)*x,(spread-.093)*y,.043),
                 (spread*x,spread*y,.019),.011,.013,"thatch_straw",bevel=0)
    beam("Worn pitchfork haft",(-.42,-.22,0),(.33,-.12,1.15),.045,.042,"wood_planed",bevel=.005)
    for i in (-1,0,1):
        beam("Iron pitchfork tine",(.30+i*.044,-.115,1.10),(.43+i*.05,-.10,1.26),.013,.013,"metal_iron",bevel=.002)


def barrel():
    rings=[(.255,0),(.270,.067),(.321,.26),(.322,.43),(.275,.67),(.255,.707)]
    profile_z("Coopered staves",rings,"wood_old_planks",sides=20,cap=True)
    for middle,radius in ((.080,.276),(.222,.321),(.493,.32),(.645,.287)):
        profile_z("Dulled iron hoops",[(radius-.002,middle-.021),(radius+.007,middle-.015),
                  (radius+.007,middle+.016),(radius-.002,middle+.023)],"metal_iron",sides=20)
    profile_z("Recessed wooden barrel lid",[(.244,.709),(.239,.717)],"wood_planed",sides=20,cap=True)
    box("Slightly raised lid crosspiece",(0,-.139,.728),(.34,.052,.034),"wood_old_planks",bevel=.008)
    profile_z("Tapped oak bung",[(.031,.717),(.034,.730),(.028,.740)],
              "wood_old_planks",center=(.10,.04),sides=9,cap=True)


def cart():
    for i in range(7):
        y=(i-3)*.163
        box("Ragged walnut wagon bed planks",(0,y,.63),(.86,.158,.091),"wood_old_planks",bevel=.007)
    for x in (-.438,.438):
        for z in (.73,.89):
            beam("Stake wagon side rails",(x,-.498,z),(x,.56,z+.02),.072,.073,"wood_old_planks")
        for y in (-.50,.06,.49):
            beam("Stake",(x,y,.62),(x,y,.991),.063,.067,"wood_planed")
        beam("Long swept draught shaft",(x,.32,.68),(x*.66,-1.27,.49),.069,.081,"wood_planed")
        beam("Shaft binding over the axle",(x,-.114,.444),(x,.236,.631),.091,.083,"wood_old_planks",bevel=.009)
    axle=.349
    beam("Cross-cart axle",(-.59,.11,axle),(.59,.11,axle),.081,.081,"metal_iron",bevel=.009)
    for x in (-.562,.562):
        rim=[(x,.11+.335*cos(i*tau/24),axle+.335*sin(i*tau/24)) for i in range(25)]
        tube("Iron-shod wagonwheel",rim,.038,"metal_iron",sides=5)
        for j in range(10):
            a=j*tau/10
            tube("Mortised wagon spoke",[(x,.11,axle),(x,.11+.314*cos(a),axle+.314*sin(a))],
                 .024,"wood_old_planks",sides=6)
        beam("Oak wheel hub",(x-.065,.11,axle),(x+.065,.11,axle),.158,.151,"wood_planed",bevel=.028)


def flagpole(decals):
    profile_z("Low stone standard socket",[(.225,0),(.223,.068),(.169,.14),(.119,.161)],
              "stone_rough",sides=12,cap=True)
    x,y,z=banner("west_europe",decals,(-.237,0,1.85),.51,.78,floor=.145)
    profile_z("Small pear-shaped iron finial",[(.042,z-.02),(.046,z+.041),(.017,z+.083)],
              "metal_iron",center=(x,y),sides=10,cap=True)


def fire_cards():
    # Emissive, alpha-cut curved sheets reproduce the tapered curling flame.
    x,z=np.meshgrid(np.linspace(-1,1,192),np.linspace(0,1,192))
    center=.19*np.sin(z*8-.32)+.13*z
    width=(1-z)**.61*(.65+.17*np.sin(z*19))
    distance=np.abs(x-center)/np.maximum(.019,width)
    profile=(distance<1)&(z>.078+.063*np.cos(x*5))
    hot=np.clip(1-distance*.69-z*.34,0,1)**1.29
    colors=np.stack((np.ones_like(x),.115+.63*hot,.008+.195*hot**1.3,profile.astype(float)),axis=-1)
    surface=plain("Banked campfire flame",(1,.38,.04),.81)
    tree=surface.node_tree
    tex=tree.nodes.new("ShaderNodeTexImage")
    tex.image=image_texture("campfire_flame",colors)
    shader=tree.nodes.get("Principled BSDF")
    tree.links.new(tex.outputs["Color"],shader.inputs["Base Color"])
    tree.links.new(tex.outputs["Color"],shader.inputs["Emission Color"])
    shader.inputs["Emission Strength"].default_value=1.55
    cutoff=tree.nodes.new("ShaderNodeMath")
    cutoff.operation="GREATER_THAN"
    cutoff.inputs[1].default_value=.42
    tree.links.new(tex.outputs["Alpha"],cutoff.inputs[0])
    tree.links.new(cutoff.outputs[0],shader.inputs["Alpha"])
    for i,(spread,high) in enumerate(((.42,.55),(.35,.51),(.43,.38))):
        angle=tau*i/6+.63
        direction=(cos(angle),sin(angle))
        vertices=[]
        for v in (0,.32,.71,1):
            for u in (-.5,.5):
                bend=.038*sin(v*3.8+i*.9)
                vertices.append((spread*u*direction[0]-bend*direction[1],
                                 spread*u*direction[1]+bend*direction[0],.064+high*v))
        flame=mesh("Warped leaf-shaped flame sheet",vertices,[(2*i,2*i+1,2*i+3,2*i+2) for i in range(3)],
                   surface,smooth=True,auto_uv=False)
        uv=flame.data.uv_layers.new(name=UV_SURFACE)
        for p in flame.data.loops:
            uv.data[p.index].uv=(p.vertex_index%2,(p.vertex_index//2)/3)


def campfire():
    rng=Random(671)
    for i in range(10):
        a=tau*i/10
        r=rng.uniform(.33,.42)
        center=(r*cos(a),r*sin(a))
        scale=rng.uniform(.84,1.21)
        profile_z("Soot-stained fire-ring fieldstone",[(scale*r,z) for r,z in ((.082,0),(.112,.07),(.086,.143),(.045,.173))],
                  "stone_rough",center=center,sides=7,cap=True)
    for i in range(6):
        a=tau*i/6
        beam("Crossed campfire wood",(.325*cos(a),.325*sin(a),.059),(-.06*cos(a),-.06*sin(a),.349),
             .079,.090,"wood_bark",bevel=.01)
    coal=plain("Banked charcoal",(.095,.028,.016),.88)
    ember=plain("Low glowing coal",(.235,.065,.018),.88)
    shader=ember.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Emission Color"].default_value=(1,.29,.06,1)
    shader.inputs["Emission Strength"].default_value=1.8
    for i in range(15):
        a=2.399963*i
        r=rng.uniform(.045,.26)
        x,y=r*cos(a),r*sin(a)
        z=rng.uniform(.019,.063)
        box("Coals under the sticks",(x,y,z+.025),(.06,.055,.046),ember if i%3==1 else coal,bevel=.009)
    fire_cards()


def build(key, decals):
    if key=="flagpole":
        flagpole(decals)
    else:
        globals()[key]()
