"""Two everyday Crescent structures: an open water source and a shaded trading court."""
from math import cos, pi, sin, tau
from pathlib import Path

import bpy
import numpy as np

from building_fittings import foundation, team_cloth
from heraldry import make_decal
from mesh import UV_SURFACE, beam, box, material, mesh, plain, profile_z, tube
from task263_eco import prism


EARTH="earth_rammed"
STONE="stone_limestone"
LIME="plaster_lime"
WOOD="wood_old_planks"
CEDAR="wood_planed"
LINEN="cloth_linen"
CLAY="tile_terracotta"
COPPER="metal_copper"
ROPE="thatch_reed"


def warm_lime(work):
    """A fresh ivory limewash; retain the scanned plaster grain, normal and roughness."""
    name = "Crescent limewash / cured ivory"
    if existing := bpy.data.materials.get(name):
        return existing
    finish = material(LIME).copy()
    finish.name = name
    texture = next(n for n in finish.node_tree.nodes if n.label == "Base color")
    albedo = texture.image.copy()
    albedo.scale(512, 512)
    pixels = np.empty(512 * 512 * 4, np.float32)
    albedo.pixels.foreach_get(pixels)
    rgba = pixels.reshape(-1, 4)
    grain = rgba[:, :3].mean(axis=1)
    # Calibrated in the exported PNG: median sRGB (244,233,202), retaining scan grain.
    rgba[:, :3] = np.clip((grain - np.median(grain))[:, None] * .40 + (.956, .913, .791), 0, 1)
    albedo.pixels.foreach_set(pixels)
    albedo.filepath_raw = str(Path(work) / "cured-ivory-limewash.png")
    albedo.file_format = "PNG"
    albedo.save()
    texture.image = bpy.data.images.load(albedo.filepath_raw, check_existing=False)
    return finish


def rod(name,a,b,r,mat=WOOD,sides=8):
    return tube(name,[a,b],r,mat,sides=sides)


def plank(name,p,s,mat=WOOD):
    return box(name,p,s,mat,bevel=0)


def striped_shade(x0,x1,front,rear,low,high,bands):
    """Warp stripes are separate dyed yarn. The warp runs down the slope, over its scalloped lip."""
    dye=team_cloth()
    for band in range(bands):
        verts=[]
        faces=[]
        for j in range(5):
            for i in range(5):
                u=(band+i/4)/bands
                v=j/4
                sag=.095*sin(pi*u)**.8*sin(pi*v)
                fold=.026*cos(tau*u*bands*.5)*(.45+.55*cos(pi*v/2))
                verts.append((x0+(x1-x0)*u,front+(rear-front)*v,low+(high-low)*v-sag+fold))
        for j in range(4):
            for i in range(4):
                k=5*j+i
                faces.append((k,k+1,k+6,k+5))
        mat=dye if band%2==0 else LINEN
        mesh("Woven awning · dyed warp" if band%2==0 else "Woven awning · natural flax",
             verts,faces,mat,smooth=True)
        fringe=[]
        for i in range(5):
            x,y,z=verts[i]
            fringe.extend(((x,y,z),(x,y-.009,z-.069-.032*sin(pi*i/4))))
        mesh("Rounded scallop of woven edging",fringe,[(2*i,2*i+1,2*i+3,2*i+2) for i in range(4)],mat)


def sign(work,x,y,z,size):
    """A framed fixed ivory crescent above the identifying counter; the timber is not player colour."""
    plank("Dark recessed merchant seal board",(x,y,z),(size,.030,size*1.09),WOOD)
    for s in (-1,1):
        plank("Bronze edge to the civic mark",(x+s*size*.50,y-.018,z),(.019,.024,size*1.10),COPPER)
        plank("Bronze edge to the civic mark",(x,y-.018,z+s*size*.535),(size,.024,.016),COPPER)
    marked=(bpy.data.materials.get("MAT_HERALDRY_DESERT_OASIS")
            or make_decal("desert_oasis",Path(work)/"desert-market-seal.png"))
    a=size*.48
    obj=mesh("Inlaid Crescent water-and-trade seal",[(x-a,y-.020,z-a),(x+a,y-.020,z-a),
             (x+a,y-.020,z+a),(x-a,y-.020,z+a)],[(0,1,2,3)],marked,auto_uv=False)
    uv=obj.data.uv_layers.new(name=UV_SURFACE)
    for l in obj.data.loops:
        uv.data[l.index].uv=((0,0),(1,0),(1,1),(0,1))[l.vertex_index]


def vessel(x,y,floor,r,h,mat=CLAY):
    profile_z("Wide-shouldered water jar",[(r*.52,floor),(r*.8,floor+h*.13),(r,floor+h*.48),
              (r*.91,floor+h*.71),(r*.47,floor+h*.84),(r*.42,floor+h*.95),(r*.53,floor+h),
              (r*.36,floor+h),(r*.33,floor+h*.90)],mat,center=(x,y),sides=12)


def masonry_ring(label,x,y,outer,inner,low,high,count,shift=0):
    # Individual through-stones: both the outside joint and the inside wall stay visible.
    for i in range(count):
        a0=shift+tau*(i+.013)/count
        a1=shift+tau*(i+.987)/count
        verts=[(x+r*cos(a),y+r*sin(a),z) for z in (low,high)
               for r,a in ((inner,a0),(outer,a0),(outer,a1),(inner,a1))]
        faces=((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7))
        mesh(label,verts,faces,STONE)


def wheel(x,y,z,r):
    pts=[(x,y+r*cos(tau*i/24),z+r*sin(tau*i/24)) for i in range(25)]
    tube("Open-spoked cedar hoist wheel",pts,.031,CEDAR,sides=7)
    for k in range(6):
        a=tau*k/6
        beam("Winch wheel spoke",(x,y,z),(x,y+r*cos(a),z+r*sin(a)),.037,.041,CEDAR,bevel=0)
    end=(x+.015,y-.19,z+.045)
    beam("Hand crank lever",(x,y,z),end,.039,.051,WOOD,bevel=0)
    rod("Turned crank handle",end,(x+.12,end[1],end[2]),.028,CEDAR)


def oasis_well(footprint,work):
    foundation("Packed sandy ground at the caravan well",footprint,.062,"terrain_sand")
    x,y=-.115,-.133
    # The water sits below the coping, not on the yard; a continuous dark drum
    # behind the joints makes the change in depth read even in the 24 px view.
    profile_z("Cool inner lining",[(.435,.105),(.435,.459)],"stone_rough",center=(x,y),sides=30)
    water=plain("Sheltered green well water",(.030,.165,.159),.20,.18)
    profile_z("Visible well water",[(.432,.242),(.432,.250)],water,center=(x,y),sides=36,cap=True)
    masonry_ring("Lower course of well curb",x,y,.552,.432,.066,.239,13)
    masonry_ring("Offset upper well course",x,y,.550,.432,.239,.420,13,pi/13)
    masonry_ring("Worn projecting limestone coping",x,y,.603,.417,.422,.511,15)
    # Reflections are broken crescent shapes, not opaque rings over the shaft.
    glint=plain("Diffuse sky caught in the well",(.107,.327,.302),.34,.10)
    for k,(radius,start,span) in enumerate(((.194,.34,1.32),(.266,1.55,.93),(.337,3.49,.95))):
        vertices=[]
        for i in range(15):
            a=start+span*i/14
            for radius_delta in (0,(.008 if k==0 else .005)*sin(pi*i/14)):
                vertices.append((x+(radius+radius_delta)*cos(a),y+(radius+radius_delta)*sin(a),.252))
        mesh("Quiet rings in the water",vertices,[(2*i,2*i+2,2*i+3,2*i+1) for i in range(14)],glint)
    axle_y=y+.11
    for px in (x-.575,x+.585):
        box("Stone socket for hoist fork",(px,axle_y,.185),(.188,.212,.241),STONE,bevel=.012)
        plank("Recessed cedar bearing post",(px,axle_y,.818),(.125,.140,1.16),WOOD)
        plank("Hardwood bearing cap",(px,axle_y,1.357),(.172,.186,.075),CEDAR)
        beam("Splayed hoist brace",(px,axle_y+.29,.125),(px,axle_y+.025,.75),.078,.082,WOOD,bevel=0)
    rod("Through axle",(x-.70,axle_y,1.238),(x+.79,axle_y,1.238),.060,CEDAR,12)
    rod("Turned rope barrel",(x-.262,axle_y,1.238),(x+.240,axle_y,1.238),.091,WOOD,14)
    for px in (x-.256,x+.233):
        rod("Iron-cheeked reel flange",(px-.016,axle_y,1.238),(px+.016,axle_y,1.238),.123,"metal_iron",14)
    coil=[(x-.19+.34*i/66,axle_y+.091*cos(tau*6*i/66),1.238+.091*sin(tau*6*i/66)) for i in range(67)]
    tube("Laid rope on the hoist",coil,.012,ROPE,sides=5)
    wheel(x+.741,axle_y,1.238,.259)
    bx,by=x+.15,axle_y+.091
    rod("Line descending into the shaft",(bx,by,.535),(bx,by,1.238),.012,ROPE,6)
    tube("Bucket bail",[(bx-.092,by,.444),(bx-.082,by,.502),(bx,by,.550),(bx+.082,by,.502),
         (bx+.092,by,.444)],.012,"metal_iron",sides=6)
    profile_z("Open wooden draw bucket",[(.065,.281),(.090,.283),(.106,.443),(.087,.443),(.073,.299)],
              CEDAR,center=(bx,by),sides=12)
    for z,r in ((.305,.094),(.424,.105)):
        profile_z("Bucket iron band",[(r,z),(r+.001,z+.014)],"metal_iron",center=(bx,by),sides=12)
    # A short shade serves the waiting jars. It never roofs over the mouth.
    for px in (-.70,.29):
        beam("Jar shade upright",(px,.780,.068),(px,.780,1.14),.061,.062,WOOD,bevel=0)
        beam("Raking awning spar",(px,.350,.907),(px,.792,1.154),.047,.053,CEDAR,bevel=0)
        beam("Awning knee brace",(px,.776,.650),(px,.473,.968),.034,.040,WOOD,bevel=0)
    striped_shade(-.739,.332,.337,.822,.928,1.171,5)
    for px,py,r,h in ((-.48,.637,.104,.298),(-.28,.731,.089,.230),(-.11,.632,.073,.191)):
        vessel(px,py,.063,r,h)
    sign(work,-.673,axle_y-.087,.80,.185)


def portal(name,origin,along,width,floor,spring,rise,top,depth):
    """An actual recess: thick spandrels, their scalloped soffit and open air below."""
    half=width/2
    path=[(-1,0),(-.97,.23),(-.824,.45),(-.775,.53),(-.576,.66),(-.50,.77),
          (-.267,.854),(0,1),(.267,.854),(.50,.77),(.576,.66),(.775,.53),(.824,.45),(.97,.23),(1,0)]
    profile=[(half*u,spring+rise*v) for u,v in path]
    for (x0,z0),(x1,z1) in zip(profile,profile[1:]):
        prism(name+" · load-bearing arch",[(x0,z0),(x1,z1),(x1,top),(x0,top)],origin,along,depth,EARTH)
        rim=[(x0,z0-.008),(x1,z1-.008),(x1*1.058,z1+.041),(x0*1.058,z0+.041)]
        dx,dy=along
        front=(origin[0]+dy*(depth/2+.005),origin[1]-dx*(depth/2+.005))
        prism(name+" · limestone reveal",rim,front,along,.036,STONE)
    for s in (-1,1):
        dx,dy=along
        px=origin[0]+s*dx*(half+.042);py=origin[1]+s*dy*(half+.042)
        dims=(.09,depth+.008) if dx else (depth+.008,.09)
        plank(name+" · pier", (px,py,(floor+spring)/2),(*dims,spring-floor),EARTH)
        plank(name+" · impost",(px,py,spring-.012),(dims[0]+.033,dims[1]+.029,.065),STONE)


def dome(x,y,floor,r,rise,finish):
    profile_z("Octagonal whitewashed drum",[(r*.96,floor),(r*.97,floor+.112),
              (r*1.03,floor+.126),(r*1.03,floor+.164)],finish,center=(x,y),sides=12,cap=True)
    rings=[(r*(.025+.975*cos(pi*i/18)),floor+.162+rise*sin(pi*i/18)) for i in range(10)]
    profile_z("Hand-burnished white lime market vault",rings,finish,center=(x,y),sides=32,cap=True)
    profile_z("Bronze knob of the vault",[(.046,rings[-1][1]),(.043,rings[-1][1]+.036),
              (.016,rings[-1][1]+.068)],COPPER,center=(x,y),sides=9,cap=True)


def market(footprint,work):
    foundation("Earth courtyard between the caravan stalls",footprint,.083,"terrain_desert_track")
    floor=.144
    box("Raised floor inside the trading arcade",(.006,.249,.110),(2.640,2.262,.101),STONE,bevel=.018)
    back_y=.802
    box("Adobes of the merchant counting hall",(-.042,back_y,.825),(2.405,.998,1.342),EARTH,bevel=.026)
    box("Whitewashed parapet band",(-.042,back_y,1.511),(2.471,1.073,.103),LIME,bevel=.018)
    dome(-.53,back_y,1.562,.503,.375,warm_lime(work))
    # The arcade has no painted-in portals. The dark, open porch runs all
    # the way to the office wall; the east return is open from the game camera.
    centers=(-.831,0,.831)
    setback=-.490
    for px in centers:
        portal("Market arcade",(px,setback),(1,0),.736,floor,1.014,.334,1.474,.180)
    for px in (-1.255,1.255):
        portal("Return of the shaded gallery",(px,-.025),(0,1),.710,floor,.991,.318,1.470,.108)
    box("Sun roof over open arcade",(0,-.075,1.493),(2.652,.998,.094),EARTH,bevel=.015)
    plank("Pale flared drip course",(0,-.085,1.548),(2.673,1.024,.055),LIME)
    for px in (-1.02,-.53,0,.5,1.02):
        plank("Exposed cedar rafter",(px,-.571,1.447),(.081,.185,.081),WOOD)
    for px in (-.779,-.027,.778):
        plank("Shutter in the cool depth of arcade",(px,.290,.790),(.482,.045,.915),WOOD)
        for xoff in (-.167,0,.167):
            plank("Worn vertical shutter joint",(px+xoff,.262,.790),(.015,.017,.874),CEDAR)
    # Shop canopy is deliberately lower and wider than the council dome.
    for px in (-1.182,.587):
        rod("Stall post in the yard",(px,-1.193,.092),(px,-1.193,1.042),.033,WOOD)
        beam("Canopy side spar",(px,-1.206,1.027),(px,-.474,1.367),.048,.049,CEDAR,bevel=0)
        rod("Bronze finial on stall",(px,-1.193,1.04),(px,-1.193,1.102),.037,COPPER)
    rod("Awning rail",(-1.223,-1.191,1.043),(.644,-1.191,1.043),.027,CEDAR)
    striped_shade(-1.259,.668,-1.230,-.471,1.068,1.378,9)
    box("Low timber merchant's counter",(-.322,-.927,.340),(1.620,.358,.458),WOOD,bevel=.017)
    plank("Bleached counter board",(-.322,-.936,.582),(1.687,.413,.053),CEDAR)
    for px in (-1.033,-.469,.102,.431):
        plank("Counter stiles",(px,-1.111,.345),(.055,.024,.397),CEDAR)
    # Two open bins contain grain and spice mounds instead of generic crates.
    for px,mat in ((-.815,"thatch_straw"),(-.476,"plaster_clay")):
        plank("Bin base",(px,-.932,.625),(.304,.258,.049),WOOD)
        for s in (-1,1):
            plank("Bin lip",(px+s*.151,-.932,.676),(.019,.258,.095),CEDAR)
            plank("Bin lip",(px,-.932+s*.122,.676),(.295,.016,.095),CEDAR)
        profile_z("Mound of weighed merchandise",[(.111,.649),(.132,.680),(.081,.716),(.012,.743)],
                  mat,center=(px,-.931),sides=9,cap=True)
    for px,py,r,h in ((.044,-.925,.074,.167),(.237,-.934,.062,.142),(-.148,-.970,.055,.125),
                       (1.134,-.438,.116,.290),(1.246,-.263,.082,.213)):
        vessel(px,py,.608 if px<.5 else floor,r,h)
    # A separate service desk in the uncovered eastern bay is the hire counter.
    box("Paymaster's counter",(.941,-.689,.359),(.642,.477,.422),EARTH,bevel=.019)
    plank("Dark cedar counter top",(.941,-.709,.586),(.695,.523,.056),WOOD)
    sign(work,.935,-.963,.369,.281)
    rod("Bronze scale upright",(.956,-.703,.615),(.956,-.703,.929),.013,COPPER,6)
    rod("Short weighing yoke",(.795,-.703,.925),(1.121,-.703,.925),.011,COPPER,6)
    for px in (.806,1.109):
        for sign_x in (-1,1):
            rod("Scale thread",(px,-.703,.919),(px+sign_x*.052,-.703,.777),.004,ROPE,4)
        profile_z("Copper scale pan",[(.010,.749),(.062,.767),(.066,.781)],COPPER,
                  center=(px,-.703),sides=9,cap=True)
    for px,py in ((.995,.621),(.995,.862)):
        plank("Folded caravan rugs",(px,py,1.594),(.285,.193,.069),LINEN)
