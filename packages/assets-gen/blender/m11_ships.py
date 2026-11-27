"""Six shipwright miniatures; bow points to Blender -Y / glTF +Z."""

from math import cos, pi, radians, sin
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

from common_utils import export_glb, reset_scene
from m11_shipyard import Hull, beam, box, finish, keg, lateen, mast, paint, pennant, ring, rope, sheet, square_sail
from unit_mesh import UnitMesh


SHIP_FOOTPRINTS = {
    'fishing_boat': (1.10,1.50), 'transport_ship': (1.40,2.00),
    'war_galley': (1.20,2.20), 'fire_ship': (1.20,2.10),
    'demolition_raft': (1.15,1.75), 'cannon_galleon': (1.65,2.65),
}


def shields(b,hull,positions,r,quarters=False):
    for side in (-1,1):
        for i,y in enumerate(positions):
            x=side*(hull.width(y)+.020)
            z=hull.sheer(y)+.010
            beam(b,(x-side*.017,y,z),(x+side*.009,y,z),r,'gilt',r,12)
            face=x+side*.012
            for k in range(4):
                arc=[(face,y+.90*r*cos((k+j/3)*pi/2),z+.90*r*sin((k+j/3)*pi/2)) for j in range(4)]
                tag=('cream' if k%2 else 'team') if quarters else ('wine' if i%2 else 'team')
                b.plate([(face,y,z)]+arc,(.005,0,0),tag)
            b.jewel((face+side*.012,y,z),(.022,.031,.031),'gilt')


def rail(b,x,y0,y1,z,slope=0):
    span=y1-y0
    for t in (0,.33,.67,1):
        beam(b,(x,y0+span*t,z+slope*t),(x,y0+span*t,z+.12+slope*t),.015,'honey')
    beam(b,(x,y0,z+.125),(x,y1,z+.125+slope),.016,'honey')


def fishing_boat(mesh):
    b=mesh.brush('Hull')
    line=Hull(b,.34,.29,stern=.09,open_boat=True)
    for y in (-.60,-.11,.38,.71):
        box(b,0,y,line.sheer(y)-.10,line.width(y)*1.77,.10,.027,'teak')
    lateen(mesh,-.20,.19,1.21,.82,.28)
    rope(b,(0,-.20,1.19),(0,-.96,.48),.009)
    for x,y in ((-.115,-.42),(.11,-.45)):
        keg(b,x,y,.21,.095,.14,True)
        for j in range(3):
            # Silver fish nested in wicker; the tail sits above the rim.
            yy=y+(j-1)*.032
            b.jewel((x,yy,.36),(.061,.020,.018),'silver')
            b.plate([(x+.041,yy,.36),(x+.082,yy-.022,.375),(x+.082,yy+.021,.375)],(0,0,.012),'silver')
    for i in range(3):
        ring(b,-.08,.39,.245+i*.011,.076-i*.012,.008,'rope')
    # Diamond seine net, hanging under its own weight with floats on the lower hem.
    side=.33
    for y in (.12,.82):
        beam(b,(side-.02,y,.25),(side+.09,y,.61),.019,'honey')
    beam(b,(side+.09,.08,.61),(side+.09,.86,.61),.022,'honey')
    def net(u,v):
        return (side+.09+.054*sin(pi*v),.12+.70*u,.606-v*(.075+.255*sin(pi*u)))
    for slope in (-1,1):
        for k in range(-6,12):
            lo=max(0,-k/8) if slope==1 else max(0,(k-8)/8)
            hi=min(1,(8-k)/8) if slope==1 else min(1,k/8)
            if hi-lo <= .01: continue
            points=[net(k/8+slope*t,t) for t in (lo,(lo+hi)*.5,hi)]
            for a,c in zip(points,points[1:]): rope(b,a,c,.005,tag='rope')
    for i in range(7):
        x,y,z=net(i/6,1)
        b.jewel((x,y,z),(.022,.025,.030),'honey')


def stern_gallery(b,hull,y0,y1,z,height,rich=False):
    width=hull.width(y0)*.94
    rear=width*.89
    rows=[[(s*w,yy,z+h) for s in (-1,1)] for yy,w,h in ((y0,width,0),(y1,rear,.065))]
    sheet(b,rows,'deck')
    for s in (-1,1):
        x0,x1=s*width,s*rear
        b.plate([(x0,y0,z-.015),(x1,y1,z+.05),(x1*.94,y1,z-height),(x0*.94,y0,z-height)],(.018,0,0),'wale')
        beam(b,(x0,y0,z),(x1,y1,z+.066),.022,'gilt' if rich else 'honey')
        for i in range(4):
            t=(i+.5)/4; x=x0+(x1-x0)*t; y=y0+(y1-y0)*t
            box(b,x,y,z+.07+t*.065,.042,.056,.13,'honey')
            if rich:
                box(b,x+s*.013,y,z-.085+t*.06,.018,.080,.095,'amber')
                box(b,x+s*.025,y,z-.085+t*.06,.010,.010,.10,'gilt')
        beam(b,(x0,y0,z+.105),(x1,y1,z+.17),.015,'gilt' if rich else 'honey')
    b.plate([(-rear,y1,z+.06),(rear,y1,z+.06),(rear*.9,y1,z-height),(-rear*.9,y1,z-height)],(0,.026,0),'wale')
    for k in range(-2,3):
        if rich:
            box(b,k*rear*.35,y1+.016,z-.018,.077,.019,.096,'amber')
            box(b,k*rear*.35,y1+.028,z-.018,.011,.008,.105,'gilt')
        else: box(b,k*rear*.42,y1,z+.096,.071,.055,.074,'honey')
    if not rich:
        b.plate([(-.07,y1+.022,z+.078),(.07,y1+.022,z+.078),(.07,y1+.022,z-.12),
                 (0,y1+.022,z-.16),(-.07,y1+.022,z-.12)],(0,.009,0),'team')
    for i in range(5):
        box(b,0,y0-.26+i*.054,z-height+.035+i*height/5,.17,.067,.026,'teak')


def transport_ship(mesh):
    b=mesh.brush('Hull')
    hull=Hull(b,.38,.35,stern=.57)
    z=.61
    stern_gallery(b,hull,.48,.99,z,.24)
    for s in (-1,1): rail(b,s*.335,-.53,.43,.35)
    shields(b,hull,[-.63,-.42,-.20,.03,.26,.47],.068,True)
    square_sail(mesh,'Great square',-.16,.31,1.46,.99,.69,True,.34)
    for y in (-.93,.89): rope(b,(0,-.16,1.41),(0,y,hull.sheer(y)+.022),.010,sag=.025)
    for x in (-.12,.11): keg(b,x,-.60,hull.floor(-.60),.068,.13)
    box(b,.16,.18,.30,.13,.15,.10,'honey')
    for x in (.13,.20): box(b,x,.18,.404,.012,.16,.008,'line')


def galley_canvas(mesh):
    y=-.02; b=mast(mesh,'Lateen',y,.28,1.17,.235)
    def p(u,v):
        return ((u-.5)*.33+.17*sin(pi*u)*(1-.32*v),
                -.67+1.28*u+v*(.12+.26*u),.42+.022*sin(pi*u)+v*(.43+.47*u))
    sheet(b,[[p(i/10,j/5) for i in range(11)] for j in range(6)],'team')
    spar0,spar1=Vector(p(0,1)),Vector(p(1,1))
    beam(b,spar0.lerp(spar1,-.045),spar0.lerp(spar1,1.045),.020,'honey',.012)
    for i in range(7):
        u=(i+.4)/7
        rope(b,spar0.lerp(spar1,u),p(u,.985),.009,tag='rope')
    for u in (0,1): rope(b,p(u,0),(p(u,0)[0]*.7,p(u,0)[1]-.05,.29),.007)
    for y0 in (-.89,.84): rope(mesh.brush('Hull'),(0,y,1.15),(0,y0,.37),.008,sag=.02)


def war_galley(mesh):
    b=mesh.brush('Hull')
    hull=Hull(b,.255,.275,stern=.38)
    galley_canvas(mesh)
    for s in (-1,1):
        name='Oars port' if s<0 else 'Oars starboard'
        mesh.bone(name,(s*.23,0,.19),'Hull')
        blades=mesh.brush(name)
        for i in range(9):
            y=-.66+i*.146
            beam(blades,(s*.21,y,.208),(s*.53,y+.105,.079),.010,'honey',.008)
            blades.plate([(s*.43,y+.060,.131),(s*.48,y+.123,.107),
                          (s*.62,y+.165,.030),(s*.617,y+.122,.030)],(0,.012,.009),'honey')
        for i in range(5):
            y=-.58+i*.234
            beam(blades,(s*.20,y,.142),(s*.53,y+.12,.058),.009,'teak',.007)
            blades.plate([(s*.44,y+.076,.086),(s*.48,y+.133,.067),
                          (s*.59,y+.157,.018),(s*.59,y+.121,.018)],(0,.010,.009),'teak')
    shields(b,hull,[-.69+i*.17 for i in range(9)],.055)
    # Bent metal bird figurehead, black-glass eye, and awning over the after-seat.
    b.loft([(0,-.98,.17,.055,.067),(0,-1.023,.30,.052,.064),
            (0,-1.061,.46,.041,.061),(0,-1.085,.50,.040,.070)],'gilt',10)
    b.plate([(0,-1.042,.537),(0,-1.123,.526),(0,-1.194,.475),(0,-1.208,.436),
             (0,-1.158,.462),(0,-1.069,.472)],(.068,0,0),'gilt')
    for s in (-1,1):
        b.jewel((s*.038,-1.101,.501),(.008,.010,.008),'tar')
        for yy in (.48,.77): beam(b,(s*.16,yy,.28),(s*.16,yy,.57),.012,'gilt')
    b.loft([(0,.627,.568,.245,.233),(0,.627,.589,.245,.233),(0,.627,.680,.027,.024)],'wine',4)
    b.jewel((0,.627,.696),(.024,.024,.035),'gilt')
    beam(b,(0,.88,.40),(0,.88,.65),.016,'honey')
    pennant(b,.88,.65,.22)


def stern_lamp(b,x,y,z,size=1):
    levels=((0,.013),(.036,.041),(.055,.045),(.105,.058),(.145,.051),(.164,.062),(.196,.018))
    for k,((h,r),(hh,rr)) in enumerate(zip(levels,levels[1:])):
        b.loft([(x,y,z+h*size,r*size,r*size),(x,y,z+hh*size,rr*size,rr*size)],
               'amber' if k in (2,3) else 'gilt',6)
    for k in range(4):
        a=pi/4+k*pi/2
        beam(b,(x+.040*size*cos(a),y+.040*size*sin(a),z+.045*size),
             (x+.055*size*cos(a),y+.055*size*sin(a),z+.153*size),.006*size,'bronze',sides=4)
    b.jewel((x,y,z+.207*size),(.013*size,.013*size,.020*size),'gilt')


def cannon_galleon(mesh):
    b=mesh.brush('Hull')
    hull=Hull(b,.32,.48,stern=.76,plated=True)
    # The galleries overhang each other, ending in three amber poop lanterns.
    stern_gallery(b,hull,.42,.96,.65,.21,True)
    stern_gallery(b,hull,.63,.995,.83,.17,True)
    stern_gallery(b,hull,.76,1.01,.995,.16,True)
    for s in (-1,1):
        stern_lamp(b,s*.179,.997,1.086,.92)
    stern_lamp(b,0,1.018,1.103,1.12)
    # Blunt painted brass ornaments and recessed port surrounds make a gun deck in silhouette.
    for s in (-1,1):
        for i in range(6):
            y=-.65+i*.237
            x=s*hull.width(y)*.98
            z=hull.sheer(y)-.088
            box(b,x,y,z,.029,.115,.093,'tar')
            box(b,x+s*.021,y,z+.054,.031,.130,.013,'gilt')
            a=(x,y,z); tip=(x+s*.08,y,z+.007)
            beam(b,a,tip,.042,'bronze',.035,10)
            beam(b,(tip[0]-s*.009,y,tip[2]),(tip[0]+s*.009,y,tip[2]),.040,'gilt',sides=10)
            beam(b,(tip[0]+s*.010,y,tip[2]),(tip[0]+s*.012,y,tip[2]),.026,'tar',sides=10)
            b.jewel((x+s*.025,y,z-.065),(.013,.022,.044),'gilt')
        for k in range(3):
            y=-.35+k*.35
            x=s*hull.width(y)
            b.plate([(x,y-.042,.48),(x,y,.439),(x,y+.042,.48),(x,y,.455)],(.014,0,0),'gilt')
    # A projecting beakhead and pair of open, gilded head rails.
    beam(b,(0,-.71,.49),(0,-1.34,.74),.038,'honey',.014,8)
    for s in (-1,1):
        points=[(s*.19,-.75,.51),(s*.14,-.92,.49),(s*.075,-1.07,.52),(s*.027,-1.18,.63)]
        for a,c in zip(points,points[1:]): beam(b,a,c,.015,'gilt')
        b.jewel((s*.021,-1.13,.58),(.031,.067,.041),'gilt')
    square_sail(mesh,'Fore course',-.59,.46,1.254,.88,.475,angle=.29,topsail=.31)
    square_sail(mesh,'Main course',.015,.445,1.49,1.03,.64,angle=.34,topsail=.38)
    square_sail(mesh,'Mizzen',.57,.665,1.49,.615,.43,angle=.41)
    for y,top in ((-.59,1.31),(.015,1.55),(.57,1.47)):
        for s in (-1,1):
            # Shrouds make an open fan on each side of each mast.
            for dy in (-.12,0,.12):
                rope(b,(0,y,top),(s*hull.width(y)*.94,y+dy,.48),.006)
            for n in range(1,5):
                t=n/6
                x=s*hull.width(y)*.94*(1-t)
                rope(b,(x,y-.12*(1-t),.48+t*(top-.48)),(x,y+.12*(1-t),.48+t*(top-.48)),.005)
    rope(b,(0,-1.31,.735),(0,-.59,1.563),.007,sag=.026)
    rope(b,(0,-.59,1.58),(0,.015,1.92),.007,sag=.026)
    rope(b,(0,.015,1.92),(0,.57,1.53),.007,sag=.028)


def fit_footprint(mesh,width,length):
    xs,ys,zs=zip(*mesh.vertices)
    # Footprint is the allowable water surface. Keep naturally slender fishing boats and galleys.
    length_scale=.96*length/(max(ys)-min(ys))
    scale_x=min(.96*width/(max(xs)-min(xs)),length_scale*1.18)
    factors=Vector((scale_x,length_scale,length_scale))
    mesh.vertices[:]=[v*factors for v in mesh.vertices]
    for name,(pivot,parent) in mesh.bones.items():
        mesh.bones[name]=(pivot*factors,parent)
    return length_scale


def sail_motion(rig,kind,scale):
    scene=bpy.context.scene
    scene.render.fps=24
    bones=rig.pose.bones
    rig.animation_data_create()
    hull=bones['Hull']
    for name in ('idle','walk','attack','death'):
        for part in bones:
            part.rotation_mode='XYZ'
            part.matrix_basis=Matrix.Identity(4)
        action=bpy.data.actions.new(name)
        action.use_fake_user=True
        rig.animation_data.action=action
        if name in ('idle','walk'):
            end=65 if name=='idle' else 41
            motion=[]
            for i in range(9):
                t=i*pi/4
                size=.65 if name=='idle' else 1
                motion.append((1+(end-1)*i//8,1.9*size*sin(t),2.9*size*sin(t*2),
                               .029*size*(1-cos(t)),3.8*size*sin(t),0,0))
        elif name=='attack':
            # Snap the ship through a short wave or broadside recoil and settle back on the waterline.
            ranged=kind in ('cannon_galleon','fire_ship')
            motion=[(f,(-2 if ranged else 8)*a,(8 if ranged else 2)*a,-.025*a,-6*a,0,-.07*a)
                    for f,a in ((1,0),(7,-.32),(10,1),(15,.48),(19,-.18),(29,0))]
        else:
            motion=[(f,19*a,58*a,-.89*a,-17*a,0,.10*a)
                    for f,a in ((1,0),(10,.04),(20,.29),(31,.64),(49,1))]
        for f,pitch,roll,z,cloth,x,y in motion:
            hull.rotation_euler=(radians(pitch),radians(roll),0)
            hull.location=(x*scale,y*scale,z*scale)
            hull.keyframe_insert(data_path='rotation_euler',frame=f,group=hull.name)
            hull.keyframe_insert(data_path='location',frame=f,group=hull.name)
            for part in bones:
                if part==hull: continue
                if part.name.startswith('Oars'):
                    side=1 if 'starboard' in part.name else -1
                    t=(f-1)*pi/20
                    dip=(1-cos(t))*6 if name=='walk' else cloth*.65
                    part.rotation_euler=(0,radians(side*dip),radians(side*cloth*1.35))
                else:
                    part.rotation_euler=(radians(cloth*.21),0,radians(cloth))
                part.keyframe_insert(data_path='rotation_euler',frame=f,group=part.name)
    rig.animation_data.action=None
    for part in bones: part.matrix_basis=Matrix.Identity(4)
    scene.frame_set(1)


def build_ship(asset_id,outdir):
    reset_scene()
    mesh=UnitMesh(asset_id)
    mesh.bone('Hull',(0,0,.11))
    paint(mesh)
    if asset_id in ('fire_ship','demolition_raft'):
        from m11_fireboats import fire_ship, demolition_raft
        sculpt=fire_ship if asset_id=='fire_ship' else demolition_raft
    else:
        sculpt={'fishing_boat':fishing_boat,'transport_ship':transport_ship,
                'war_galley':war_galley,'cannon_galleon':cannon_galleon}[asset_id]
    sculpt(mesh)
    scale=fit_footprint(mesh,*SHIP_FOOTPRINTS[asset_id])
    rig=mesh.assemble()
    finish(mesh,rig)
    sail_motion(rig,asset_id,scale)
    filepath=Path(outdir)/(asset_id+'.glb')
    export_glb(str(filepath),rigid_parts=True,export_skins=True,export_animation_mode='ACTIONS',
               export_force_sampling=True,export_tangents=True,export_vertex_color='ACTIVE')
