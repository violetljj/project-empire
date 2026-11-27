"""Wave 3 roster, with hand-crafted garrison architecture and transparent portraits."""
from math import cos, pi, radians, sin, tau
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
from mathutils import Matrix, Vector
from building_craft import Joinery, barrel, doorway, pennant, shield
from common_utils import export_glb, reset_scene
from gen_m11_cultural import fit_model, transparent_icon
from gen_royal import square_flag, steps
from generator_cli import generator_args, selected_assets
from m9c_eco_helpers import finish_building, verge
from royal_masonry import clipped, crest_banner, lancet, opening, place, spun


SIZES = {  # Blender horizontal X/Y, then height in metres.
    'war_camp': (1.95,1.95,1.90), 'treasury_vault': (2.85,2.85,2.55),
    'stone_bastion': (2.90,2.90,3.85), 'jousting_arena': (2.88,2.84,1.98),
    'khan_ger_fort': (2.88,2.86,2.27), 'pagoda_beacon': (1.95,1.95,3.95),
    'madrasa_dome': (2.86,2.86,3.12), 'runestone_circle': (1.90,1.90,1.78),
    'theodosian_bastion': (2.90,2.90,3.95), 'obsidian_forge': (1.90,1.90,1.64),
    'iron_rail_depot': (2.86,2.84,2.68),
}
FIGURES = ('shield_swordsman','halberdier','hussar_raider','royal_longbowman')
FLEET = ('viking_longboat','treasure_junk','mamluk_dhow','dromon_fire_ship')
PAINT = {
    'canvas': ('dbc9a3','cloth'), 'hemp': ('b39767','rope'), 'stake': ('856247','bark'),
    'fresh': ('c9a479','endgrain'), 'earthwall': ('69685b','stone'), 'wallshade': ('767a77','stone'),
    'wallmain': ('98978a','stone'), 'wallwarm': ('adab98','stone'), 'limelight': ('c4c0ad','stone'),
    'gunshadow': ('393c40','armour'), 'vaultgold': ('d7a248','gold'), 'staroof': ('484f59','shingle'),
    'verdigris': ('69837a','bronze'), 'vaultdoor': ('524943','armour'), 'lockmetal': ('b98a48','bronze'),
}


def fabric(g, corners, tag, thickness=.007):
    g.rings([corners,[(x,y,z-thickness) for x,y,z in corners]],tag)


def war_camp(g):
    verge(g,2,'war_camp')
    # Sixteen tailored gores run up to an elongated ridgeline. The front
    # canvas is drawn away from the opening, revealing a table and lantern.
    cy = .13
    def seam(i,t):
        a = tau*i/16
        width = .72*(1-t)+.305*t
        depth = .61*(1-t)+.06*t
        return (width*cos(a),cy+depth*sin(a),.87+.53*t-.062*sin(pi*t))
    for i in range(16):
        tint = 'team' if i%4 in (1,2) else 'canvas'
        for u,v in ((0,.12),(.12,.48),(.48,.77),(.77,1)):
            fabric(g,[seam(i,u),seam(i+1,u),seam(i+1,v),seam(i,v)],tint)
        a,b = seam(i,0),seam(i+1,0)
        g.stick(a,b,.027,'hemp',n=5)
        mid=Vector(a).lerp(Vector(b),.5)
        hem=[a,b,(b[0],b[1],b[2]-.061),(mid.x,mid.y,mid.z-.099),(a[0],a[1],a[2]-.061)]
        g.solid(hem,[(0,1,2,3,4),(4,3,2,1,0)],'team' if i%4<3 else 'canvas')
        if i not in (11,12):
            curtain=[(x*.93,cy+(y-cy)*.93,.105) for x,y,_ in (a,b)]
            curtain.extend((x*.94,cy+(y-cy)*.94,.87) for x,y,_ in (b,a))
            g.rings([curtain,[(x*.982,cy+(y-cy)*.982,z) for x,y,z in curtain]],tint)
        if i%2==0:
            peg=(a[0]*1.19,cy+(a[1]-cy)*1.22,.105)
            g.stick(a,peg,.012,'hemp',n=5)
            g.stick(peg,(peg[0]+.012,peg[1],.158),.024,'stake',n=5)
    fabric(g,[seam(i,1) for i in range(16)],'canvas')
    g.stick((-.32,cy,1.405),(.32,cy,1.405),.085,'oak',n=7)
    for s in (-1,1):
        g.stick((s*.30,cy,1.418),(s*.38,cy,1.454),.046,'oak',.030,n=7)
        g.stick((s*.38,cy,1.454),(s*.39,cy,1.495),.030,'brass',.012,n=7)
        g.pillar(s*.3,cy,1.392,.031,.011,.117,'brass',8)
        g.stick((s*.286,-.675,.075),(s*.286,-.675,.715),.039,'oak',n=7)
        fabric(g,[(0,-.682,.913),(s*.294,-.677,.705),
                  (s*.294,-.375,.855),(0,-.38,1.025)],'canvas' if s<0 else 'team')
        g.stick((s*.294,-.682,.705),(0,-.69,.92),.036,'oak',n=6)
        g.stick((s*.286,-.675,.54),(s*.286,-.53,.775),.019,'hemp',n=5)
    g.box(0,-.13,.34,.40,.21,.035,'sap')
    for x in (-.16,.16): g.box(x,-.13,.105,.034,.17,.235,'wood')
    g.pillar(.091,-.13,.376,.027,.018,.063,'amber',6)
    # Uneven split-oak pales enclose three sides; leave a gap at the entry.
    for side in range(4):
        yaw=side*pi/2
        panel=Joinery()
        for j in range(15):
            x=(j-7)*.105
            if side==0 and abs(x)<.28: continue
            h=.36+.044*sin(j*1.8+side)
            spun(panel,x,-.82,[(.048,.052),(h,.051),(h+.078,.013)],5,
                 ['stake' if j%3 else 'wood','fresh'], .4*j)
        for x,w in ((-.56,.42),(.56,.42)) if side==0 else ((0,1.54),):
            for z in (.18,.29): panel.box(x,-.785,z,w,.035,.032,'wood')
        place(g,panel,0,0,0,yaw)
    for j in range(4):
        x,y=-.78+j*.059,-.28
        g.stick((x,y,.10),(x+.037,y+.06,.71+.04*(j%2)),.017,'oak',n=5)
        g.pillar(x+.037,y+.06,.68+.04*(j%2),.027,.003,.112,'metal',4)
    g.box(-.665,-.245,.316,.35,.039,.055,'wood')
    barrel(g,.70,-.43,.07,.097,.20)
    barrel(g,.74,-.17,.07,.074,.168)
    square_flag(g,-.72,.38,.075,1.54,.50)


def treasury(g):
    verge(g,3,'treasury')
    clipped(g,0,.08,.055,2.17,1.96,.22,'ashlar')
    clipped(g,0,.08,.256,2.01,1.83,.084,'creamstone')
    clipped(g,0,.09,.33,1.86,1.69,1.15,'mortar')
    for side in range(4):
        wall=Joinery()
        w=1.84 if side%2==0 else 1.66
        depth=.853 if side%2==0 else .939
        for row in range(7):
            n=6
            joints = [-w/2]+[-w/2+(j+.5*(row%2))*w/n for j in range(n) if 0<j+.5*(row%2)<n]+[w/2]
            for col,(a,b) in enumerate(zip(joints,joints[1:])):
                wall.box((a+b)/2,-.012,.338+row*.162,b-a-.006,.065,.154,
                         ('ashlar','wallwarm','lightstone','ashlar')[(row*3+col)%4])
        if side:
            for j in (-1,0,1): lancet(wall,j*.36,-.072,.65,.195,.57,glow=False)
        yaw=side*pi/2
        place(g,wall,depth*sin(yaw),.09-depth*cos(yaw),0,yaw)
    for x in (-.89,.89):
        for y in (-.72,.9):
            for j in range(5): clipped(g,x,y,.31+j*.239,.30,.29,.234,'ashlar' if j%2 else 'wallwarm',.03)
            clipped(g,x,y,1.50,.35,.33,.078,'creamstone')
    for z,w,d,h,tag in [(1.45,2.02,1.82,.069,'dark'),(1.514,2.13,1.92,.072,'vaultgold'),
                         (1.57,2.06,1.87,.081,'wallwarm'),(1.644,1.88,1.69,.055,'staroof')]:
        clipped(g,0,.09,z,w,d,h,tag)
    # Arsenal-grade iron vault doors: bars, centre escutcheon and a five-spoke seal.
    doorway(g,0,-.813,.325,.73,.986)
    g.front([(-.359,.33),(.359,.33),(.359,.96),(.305,1.13),(.174,1.25),
             (0,1.286),(-.174,1.25),(-.305,1.13),(-.359,.96)],-.91,.032,'vaultdoor')
    opening(g,0,-.982,.322,.375,.61,.365,.101,.153)
    for j in range(9):
        x=(j-4)*.079
        g.box(x,-.932,.35,.009,.014,.60+.31*max(0,1-(x/.35)**2)**.5,'iron')
    for z in (.50,.82,1.05):
        g.box(0,-.943,z,.68,.017,.032,'lockmetal')
    g.stick((0,-.954,.77),(0,-.979,.77),.174,'vaultgold',n=12)
    for j in range(5):
        a=tau*j/5
        g.stick((0,-.984,.77),(.065*cos(a),-.984,.77+.065*sin(a)),.015,'dark',n=5)
    for side in (-1,1):
        crest_banner(g,side*.70,-.929,1.52,.26,.65)
        for v in (-.70,.84):
            clipped(g,side*.88,v,1.69,.24,.24,.105,'ashlar',.035)
            clipped(g,side*.88,v,1.793,.26,.26,.035,'vaultgold',.035)
        fabric(g,[(side*.965,-.24,1.06),(side*1.205,-.24,.91),
                  (side*1.205,.41,.91),(side*.965,.41,1.06)],'team')
        for y in (-.24,.41):
            g.stick((side*1.195,y,.121),(side*1.195,y,.917),.031,'oak',n=7)
    steps(g,0,-1.31,.77,4)
    # Ribbed gilded dome on its clerestory, filigree running up the metal gores.
    levels=[(1.681,.435),(1.73,.465),(1.78,.433),(1.91,.427),(1.936,.468),
            (2.02,.438),(2.16,.337),(2.256,.164),(2.287,.059)]
    spun(g,0,.1,levels,20,['dark','vaultgold','wallwarm','vaultgold','verdigris','verdigris','verdigris','vaultgold'])
    for j in range(12):
        a=tau*j/12
        for (z,r),(zz,rr) in zip(levels[4:],levels[5:]):
            g.stick((cos(a)*r,.1+sin(a)*r,z),(cos(a)*rr,.1+sin(a)*rr,zz),.019,'vaultgold',n=5)
        x,y=.436*cos(a),.1+.436*sin(a)
        g.stick((x,y,1.778),(x,y,1.91),.031,'brass',n=6)
    spun(g,0,.1,[(2.279,.049),(2.331,.046),(2.364,.013),(2.406,.003)],8,['bronze','vaultgold','vaultgold'])
    for x in (-1.13,1.13):
        g.box(x,-.22,.101,.25,.38,.203,'oak')
        for y in (-.35,-.10): g.box(x,y,.305,.27,.033,.018,'brass')


def bastion_tier(g, outline, base, top, taper, guns):
    """Battered walls. The reveal of each embrasure is cut through the face."""
    count=len(outline)
    def ring(z,r):
        return [(p.x*r,p.y*r,z) for p in outline]
    for i,a in enumerate(outline):
        b=outline[(i+1)%count]
        exposed=i in guns
        def wall(u,v,d=0):
            p=a.lerp(b,u)*(1-v*(1-taper)-d)
            return p.x,p.y,base+(top-base)*v
        for row in range(6):
            # Leave the horizontal edges of the port aligned with two stone courses.
            splits = (0,.24,.76,1) if exposed and row in (2,3) else (
                (0,.23,.53,.81,1) if row%2 else (0,.36,.68,1))
            for j,(u,v) in enumerate(zip(splits,splits[1:])):
                if exposed and row in (2,3) and j==1: continue
                lo,hi=row/6,(row+1)/6
                face=[wall(u,lo),wall(v,lo),wall(v,hi),wall(u,hi)]
                g.solid(face,[(0,1,2,3)],('wallmain','wallshade','wallwarm','wallmain')[(i+row+j*3)%4])
                g.solid([wall(u,lo),wall(v,lo),wall(v,lo+.009,.002),wall(u,lo+.009,.002)],
                        [(0,1,2,3)],'earthwall')
        if exposed:
            front=[wall(u,v) for u,v in ((.24,2/6),(.76,2/6),(.76,4/6),(.24,4/6))]
            rear=[wall(u,v,.10) for u,v in ((.30,.38),(.70,.38),(.70,.62),(.30,.62))]
            g.solid(front+rear,[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)],
                    ['limelight','earthwall','earthwall','wallshade','gunshadow'])
            g.stick(wall(.50,.47,.08),wall(.50,.47,-.012),.073,'gunshadow',.090,n=10)
    g.rings([ring(base+.008,.996),ring(base+.052,.995)],'wallshade')
    g.rings([ring(top-.045,taper),ring(top+.02,taper+.025),ring(top+.074,taper+.025)],
            'limelight')
    for i,a in enumerate(outline):
        b=outline[(i+1)%count]
        blocks=max(1,round((a-b).length/.22))
        for j in range(blocks):
            p=a.lerp(b,(j+.13)/blocks)*taper
            q=a.lerp(b,(j+.75)/blocks)*taper
            points=[p,q,q*.915,p*.915]
            g.rings([[(v.x,v.y,z) for v in points] for z in (top+.066,top+.165)],'wallmain')


def stone_bastion(g):
    outline=[]
    for i in range(8):
        for theta,r in ((-.20,1.12),(0,1.51),(.20,1.12)):
            a=tau*i/8+theta+pi/8
            outline.append(Vector((r*cos(a),r*sin(a))))
    bastion_tier(g,outline,0,1.10,.78,set(range(2,len(outline),3)))
    drum=[Vector((.979*cos(pi/8+k*pi/4),.979*sin(pi/8+k*pi/4))) for k in range(8)]
    bastion_tier(g,drum,1.135,1.85,.91,set(range(8)))
    # Covered command terrace gives the fort a distinct high point above its star.
    spun(g,0,.08,[(1.927,.451),(1.97,.475),(2.015,.443)],8,['wallshade','limelight'],pi/8)
    for j in range(8):
        a=pi/8+j*pi/4
        g.pillar(.35*cos(a),.08+.35*sin(a),1.988,.033,.031,.38,'wood',8)
    spun(g,0,.08,[(2.35,.454),(2.381,.461),(2.55,.16),(2.70,.032)],8,
         ['wallwarm','team','staroof'],pi/8)
    square_flag(g,0,.08,2.68,.63,.68)
    for k in (1,3,5):
        a=k*pi/4
        pennant(g,.89*cos(a),.89*sin(a),1.355,.56,.235)
    # Deep portal and flanking banners break the length of the outer stone skirt.
    gate=Joinery()
    gate.front([(-.287,0),(.287,0),(.287,.49),(.223,.64),(.133,.716),(0,.739),
                (-.133,.716),(-.223,.64),(-.287,.49)],-.03,.085,'dark')
    doorway(gate,0,-.069,.03,.48,.63)
    opening(gate,0,-.13,.01,.268,.43,.272,.082,.14)
    for s in (-1,1):
        clipped(gate,s*.40,-.10,.01,.22,.22,.77,'wallmain',.04)
        crest_banner(gate,s*.40,-.228,.80,.216,.46)
    place(g,gate,0,-1.13)


def artillery_wheel(mesh,side):
    from gen_siege_art import beam
    x=side*.488
    center=Vector((x,-.10,.34))
    name='Wheel_'+('left' if side<0 else 'right')
    mesh.bone(name,center,'Carriage')
    wheel=mesh.brush(name)
    def point(t,r,depth):
        return center+Vector((side*depth,r*cos(t),r*sin(t)))
    for k in range(16):
        a,b=tau*k/16,tau*(k+1)/16
        for inner,outer,w,tag in ((.264,.329,.049,'honey' if k%3 else 'teak'),(.328,.34,.056,'slate')):
            wheel.sections([[point(t,r,d) for r,d in ((inner,-w),(outer,-w),(outer,w),(inner,w))]
                            for t in (a,b)],tag)
        pin=point((a+b)/2,.310,.051)
        wheel.jewel(pin,(.013,.016,.016),'gilt')
        if k%2==0: beam(wheel,point(a,.055,0),point(a,.268,0),.046,.038,'strake')
    wheel.rod(point(0,0,-.079),point(0,0,.10),.08,.075,'iron',12)
    wheel.rod(point(0,0,.10),point(0,0,.133),.072,.042,'gilt',12)


def artillery_pose(rig):
    bones=rig.pose.bones
    rig.animation_data_create()
    for clip in ('idle','walk','attack','death'):
        rig.animation_data.action=None
        for bone in bones:
            bone.rotation_mode='XYZ'
            bone.matrix_basis=Matrix.Identity(4)
        action=bpy.data.actions.new(clip)
        action.use_fake_user=True
        rig.animation_data.action=action
        def turn(bone,frame,angles):
            bones[bone].rotation_euler=tuple(radians(a) for a in angles)
            bones[bone].keyframe_insert(data_path='rotation_euler',frame=frame,group=bone)
        if clip in ('idle','walk'):
            for n in range(9):
                frame=1+n*(5 if clip=='idle' else 3)
                wave=sin(n*pi/4)
                turn('Standard',frame,(4*wave,0,8*wave))
                if clip=='walk':
                    for w in ('Wheel_left','Wheel_right'): turn(w,frame,(n*45,0,0))
                    turn('Carriage',frame,(1.2*sin(n*pi/2),1.1*wave,0))
        elif clip=='attack':
            for f,k in ((1,0),(8,-.15),(12,1),(16,-.31),(23,.14),(32,0)):
                turn('Fan',f,(8*k,0,0))
                turn('Carriage',f,(2.7*k,0,0))
                turn('Standard',f,(-16*k,0,-10*k))
        else:
            for f,k in ((1,0),(10,.11),(19,.61),(30,1),(40,.95)):
                turn('Carriage',f,(-12*k,53*k,5*k))
                turn('Fan',f,(-18*k,4*k,0))
                turn('Standard',f,(14*k,0,-38*k))
                bones['Carriage'].location=(0,0,-.18*k)
                bones['Carriage'].keyframe_insert(data_path='location',frame=f,group='Carriage')
    rig.animation_data.action=None
    for bone in bones: bone.matrix_basis=Matrix.Identity(4)
    bpy.context.scene.frame_set(1)


def organ_gun(outdir):
    from gen_siege_art import beam, lily
    from m11_shipyard import box, finish, paint
    from m11_ships import fit_footprint
    from unit_mesh import UnitMesh
    mesh=UnitMesh('organ_gun')
    paint(mesh)
    mesh.bone('Carriage',(0,-.10,.34))
    mesh.bone('Fan',(0,-.04,.53),'Carriage')
    mesh.bone('Standard',(0,-.45,.45),'Carriage')
    bed,fan,flag=(mesh.brush(x) for x in ('Carriage','Fan','Standard'))
    for side in (-1,1):
        artillery_wheel(mesh,side)
        beam(bed,(side*.326,-.48,.405),(side*.084,.71,.15),.097,.11,'strake')
        beam(bed,(side*.323,-.43,.466),(side*.28,.30,.48),.106,.099,'honey')
        for j in range(3):
            y=-.34+j*.195
            box(bed,side*.33,y,.46,.089,.041,.148,'iron')
        for j in range(7):
            y=-.34+j*.071
            bed.jewel((side*.387,y,.48),(.010,.014,.014),'gilt')
    beam(bed,(-.55,-.1,.34),(.55,-.1,.34),.079,.083,'iron')
    for j in range(7): box(bed,0,-.357+j*.095,.465,.622,.089,.041,'teak' if j%2 else 'honey')
    beam(bed,(-.10,.704,.15),(.10,.704,.15),.093,.085,'slate')
    for k in range(-2,3):
        root=Vector((.093*k,.22,.505))
        axis=Vector((.12*k,-1,.45-.018*abs(k))).normalized()
        levels=[(-.06,.065),(.01,.083),(.115,.083),(.128,.072),(.29,.067),
                (.31,.081),(.342,.081),(.356,.069),(.65,.085),(.705,.104),(.745,.103)]
        for j,((a,r),(b,s)) in enumerate(zip(levels,levels[1:])):
            fan.rod(root+a*axis,root+b*axis,r,s,'bronze' if j in (3,7) else 'gilt',14,(j==0,False))
        # Dark recessed face behind the rolled bell rim of each decorative barrel.
        fan.rod(root+.745*axis,root+.700*axis,.080,.068,'slate',14,(False,True))
        across=axis.cross(Vector((0,0,1))).normalized()
        up=across.cross(axis).normalized()
        for j in range(14):
            a,b=tau*j/14,tau*(j+1)/14
            ring=[root+.745*axis + r*(across*cos(t)+up*sin(t)) for r,t in
                  ((.080,a),(.104,a),(.104,b),(.080,b))]
            fan.solid(ring,[(0,1,2,3),(3,2,1,0)],'gilt')
    # Blue presentation shield, cut in a pointed silhouette, and an embroidered drop at its foot.
    def badge(brush,y,z,w,h):
        edges=[(-.50,1),(.50,1),(.46,.43),(.32,.25),(0,0),(-.32,.25),(-.46,.43)]
        for scale,depth,tag in ((1,0,'gilt'),(.89,-.014,'team')):
            brush.plate([(x*w*scale,y+depth,z+h*(.51+(v-.51)*scale)) for x,v in edges],(0,.016,0),tag)
        lily(brush,(0,y-.03,z+h*.52),(1,0,0),(0,0,1),w*.48,h*.48)
    badge(flag,-.520,.129,.485,.476)
    for side in (-1,1):
        # A folded blazon over the side rail shows the team colour astern as well.
        points=[(-.20,.703),(.19,.686),(.17,.471),(.012,.411),(-.175,.482)]
        for scale,outset,tag in ((1,0,'gilt'),(.86,.009,'team')):
            panel=[(side*(.404+outset),.04+y*scale,.56+(z-.56)*scale) for y,z in points]
            bed.plate(panel,(side*.007,0,0),tag)
        lily(bed,(side*.425,.044,.568),(0,1,0),(0,0,1),.13,.16)
    fit_footprint(mesh,1.38,1.62)
    rig=mesh.assemble()
    finish(mesh,rig)
    artillery_pose(rig)
    export_glb(str(outdir/'organ_gun.glb'),rigid_parts=True,export_skins=True,
               export_animation_mode='ACTIONS',export_force_sampling=True,
               export_tangents=True,export_vertex_color='ACTIVE')


def build(root, ids):
    local={'war_camp':war_camp,'treasury_vault':treasury,'stone_bastion':stone_bastion}
    icons=root.parent/'icons'
    icons.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix='.portraits-',dir=icons) as studio:
        for name in selected_assets((*SIZES,*FIGURES,'organ_gun',*FLEET),ids,key=str):
            folder=root/('buildings' if name in SIZES else 'units')
            folder.mkdir(parents=True,exist_ok=True)
            reset_scene()
            if name in SIZES:
                geom=Joinery()
                if name in local:
                    local[name](geom)
                    colors=PAINT
                else:
                    from m11w3_civ_buildings import BUILDERS, PAINT as civic_colors
                    BUILDERS[name](geom)
                    colors=civic_colors
                finish_building(geom,name,colors)
                fit_model(SIZES[name],9500)
                export_glb(str(folder/(name+'.glb')),export_tangents=True,export_vertex_color='ACTIVE')
            elif name in FLEET:
                from m11w3_civ_units import build_ship
                build_ship(name,folder)
            elif name in FIGURES:
                from m11w3_generic import build_figure
                build_figure(name,folder)
            else:
                organ_gun(folder)
            transparent_icon(folder/(name+'.glb'),icons/(name+'.png'),Path(studio)/'exposure.png')


if __name__=='__main__':
    build(*generator_args())
