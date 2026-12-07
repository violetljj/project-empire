"""National cuts, headwear, lacing and insignia, tailored on the neutral human armature."""
from math import cos, sin, tau, pi
from unittest.mock import patch

from mathutils import Vector

from task269_b4 import finish_kit
from task271_official_clothes import panel
from task271_official_gear import fabric_face
from unit_mesh import UnitMesh
from villagers.body import body_subset, ease, head_proportions, merge, soften_skin
from villagers.mounted_workwear import reduce
from villagers.textiles import SWATCH, make_atlas
from villagers.workwear_parts import surface_tree


ARMOR={"halberdier","heavy_crossbowman","shield_swordsman","spearman","pavise_warden","hand_cannoneer","repeater_crossbowman"}
LABOR={"field_pioneer","villager","petard"}
PIGMENTS={"cinnabar":("d5ccaa","linen"),"inkcloth":("323c3b","wool"),"lapis":("465b67","wool"),
    "madder":("874e3b","linen"),"cream":("d8c7a3","linen"),"brass":("ab8750","brass"),
    "bronze":("797b6d","iron"),"ochre":("b08953","linen"),"charcoal":("4b4a47","wool")}


def rings(cuts,n=20):
    return [[((rx+.003*cos(6*a))*sin(a),.025-(ry+.003*cos(6*a))*cos(a),z)
             for a in (i*tau/n for i in range(n))] for z,rx,ry in cuts]


def coat(rig,role,east,cloth,dye,livery=None):
    bottom=.825 if role in ARMOR else .788 if role in LABOR else .804
    cuts=((bottom+.028,.224,.155),(bottom,.236,.164),(bottom+.023,.235,.165),(.930,.214,.153),
          (1.040,.175,.138),(1.104,.178,.143),(1.239,.207,.169),(1.362,.219,.166),
          (1.44,.201,.141),(1.485,.139,.102),(1.520,.082,.078))
    def weights(i,p):
        side="L" if p.x>0 else "R"; t=.50*(1-ease(bottom,1.025,p.z));c=ease(1.085,1.375,p.z)
        return {"Thigh."+side:t,"Spine":1-t-c,"Chest":c}
    if livery:
        return livery.tunic(rig,role,east,cloth,dye,rings(cuts),weights)
    return panel("Cross-wrapped tunic" if east else "Side-vented coast kaftan",rings(cuts),
                 ["inkcloth","ochre",*(["cinnabar"]*7),"cream"],rig,cloth,weights,dyed=dye)


def limbs(rig,side,cloth,dye,bodice,east,role,livery=None):
    armed=role in ARMOR
    active_cut=east and role in {"field_pioneer","pavise_warden","halberdier"}
    bones=rig.data.bones
    a,b,c=[bones[j+"."+side].head_local for j in ("Arm","Fore","Hand")]
    axis=(c-a).normalized();u=Vector((0,-1,0));u=(u-axis*axis.dot(u)).normalized();v=axis.cross(u)
    cuts=[(-.12,.064),(.12,.084),(.49,.079),(.86,.078),(1.08,.072),(1.48,.067),(1.75,.061),(1.84,.057),(1.88,.049)]
    rows=[];tree=surface_tree(bodice)
    for i,(t,r) in enumerate(cuts):
        mid=a.lerp(b,t) if t<1 else b.lerp(c,t-1)
        row=[]
        for j in range(12):
            th=tau*j/12
            p=mid+(u*cos(th)+v*sin(th))*(r+(.002 if j%2 else -.002))
            if i<2:
                near,n,_,_=tree.find_nearest(p);p=p.lerp(near-.007*n,1 if i==0 else .42)
            row.append(p)
        rows.append(row)
    def weights(i,p):
        t=cuts[i][0]; fore=ease(.60,1.22,t); chest=([.88,.23] if active_cut else [.92,.42])[i] if i<2 else 0.
        return {"Chest":chest,"Arm."+side:1-fore-chest,"Fore."+side:fore}
    sleeve_tags = (livery.sleeves(role,east) if livery else
                   ["cinnabar"]*5+["inkcloth" if armed else "cream","brass" if armed else "ochre","inkcloth"])
    sleeve=panel("Wrapped vambrace and surcoat sleeve "+side,rows,sleeve_tags,rig,cloth,weights,
                 dyed=None if livery else dye)
    thigh,knee,ankle=[bones[j+"."+side].head_local for j in ("Thigh","Shin","Foot")]
    legcuts=((-0.03,.084),(.24,.103),(.62,.087),(.94,.074),(1.13,.073),(1.48,.060),(1.82,.054),(1.89,.051))
    rows=[]
    for t,r in legcuts:
        mid=thigh.lerp(knee,t) if t<1 else knee.lerp(ankle,t-1)
        rows.append([mid+Vector((r*sin(tau*j/14),-r*1.02*cos(tau*j/14),0)) for j in range(14)])
    def legweights(i,p):
        leg=ease(.77,1.27,legcuts[i][0]) if active_cut else ease(.73,1.21,legcuts[i][0])
        return {"Thigh."+side:1-leg,"Shin."+side:leg}
    pants=panel("Gusseted narrow trousers "+side,rows,["inkcloth" if east else "cream"]*4+["charcoal","ochre","charcoal"],
                rig,cloth,legweights,reverse=True)
    return [sleeve,pants]


def headwear(kit,role,east):
    b=kit.brush("Head")
    def ring(z,rx,ry,h,tag):
        b.loft(((0,.027,z,rx,ry),(0,.027,z+h,rx*.98,ry*.98)),tag,20,(False,False))
    if east:
        if role=="king":
            b.loft(((0,.03,1.682,.121,.141),(0,.03,1.718,.120,.135),(0,.03,1.814,.085,.10)),"inkcloth",20)
            b.plate([(-.142,-.138,1.815),(.142,-.138,1.815),(.142,.173,1.853),(-.142,.173,1.853)],(0,0,.020),"charcoal")
            for i in range(7):
                x=(i-3)*.036
                b.rod((x,-.137,1.805),(x,-.142,1.747-.004*(i%2)),.0035,.0035,"brass",5)
                b.jewel((x,-.142,1.742-.004*(i%2)),(.007,.006,.008),"cream")
            ring(1.693,.120,.140,.021,"brass")
        elif role in LABOR:
            b.loft(((0,.033,1.694,.202,.206),(0,.033,1.701,.205,.208),(0,.033,1.749,.143,.149),
                    (0,.028,1.813,.047,.05),(0,.03,1.818,.028,.030)),"ochre",24)
            ring(1.702,.199,.205,.005,"belt")
            for j in range(8):
                a=tau*j/8
                b.rod((.191*cos(a),.033+.195*sin(a),1.707),(.046*cos(a),.03+.048*sin(a),1.814),.0028,.002,"linen_edge",4)
        elif role in ARMOR or role in {"archer","skirmisher"}:
            b.loft(((0,.032,1.675,.137,.145),(0,.032,1.689,.152,.157),(0,.037,1.707,.130,.144),
                    (0,.039,1.759,.107,.113),(0,.042,1.820,.042,.048),(0,.043,1.832,.024,.027)),"bronze",20)
            ring(1.688,.149,.155,.007,"brass")
            for a in (0,pi/2,pi,3*pi/2):
                b.rod((.128*cos(a),.037+.137*sin(a),1.710),(.031*cos(a),.042+.036*sin(a),1.823),.004,.003,"brass",5)
            b.loft(((0,.042,1.824,.021,.021),(0,.053,1.859,.031,.032),(0,.082,1.897,.016,.022),(0,.112,1.911,.005,.01)),"madder",10)
        else:
            b.loft(((0,.027,1.675,.122,.136),(0,.034,1.709,.118,.132),(0,.05,1.767,.092,.106),(0,.056,1.798,.050,.059)),
                   "cream" if role=="monk" else "inkcloth",20)
            ring(1.688,.121,.137,.018,"ochre")
    else:
        tall=.052 if role=="king" else .018 if role in ARMOR else 0
        b.loft(((0,.032,1.675,.123,.141),(0,.039,1.713,.147,.151),(0,.036,1.757,.145,.146),
                (0,.043,1.798+tall,.095,.105),(0,.043,1.808+tall,.05,.060)),"lapis" if role=="king" else "cream",20)
        for row in range(3):
            loops=[]
            for rise in (0,.025):
                pts=[]
                for j in range(24):
                    a=tau*j/24
                    slant=.016*cos(a+.95*row)
                    pts.append((.145*cos(a),.034+.152*sin(a),1.691+row*.032+slant+rise+row*tall*.15))
                loops.append(pts)
            b.sections(loops,"ochre" if role=="king" and row==1 else "cream" if row%2==0 else "linen", (False,False))
        if role=="king":
            b.jewel((0,-.128,1.751),(.023,.013,.036),"brass")
        else:
            b.plate([(.067,.133,1.735),(.129,.096,1.728),(.135,.134,1.556),(.092,.155,1.582)],(0,.007,0),"cream")


def decor(kit,role,east,bodice):
    body=kit.brush("Chest"); waist=kit.brush("Spine");tree=surface_tree(bodice)
    def front(x,z,back=False):
        sign=1 if back else -1
        p,n,_,_=tree.ray_cast(Vector((x,sign*.55,z)),Vector((0,-sign,0)),1.1)
        return Vector((x,p.y+sign*.005,z))
    waist.loft(((0,.025,1.011,.186,.148),(0,.025,1.021,.190,.152),(0,.025,1.071,.185,.149),(0,.025,1.080,.180,.148)),
               "belt" if east else "lapis",20,(False,False))
    for i in (-1,0,1):
        waist.jewel((.033*i,-.130,1.046),(.014,.009,.014),"brass")
    for back in (False,True):
        grid=[]
        for j in range(6):
            z=1.149+j*.050
            x=(-.113+.033*j) if east else (.107-.040*j)
            for w in (-1,1): grid.append(front(x+w*(.012 if east else .032),z,back))
        faces=[(a,a+1,a+3,a+2) for a in range(0,10,2)]
        fabric_face(body,grid,[f[::-1] for f in faces] if back else faces,"brass" if east else "cream")
        midx=.074 if east else -.070;z0=1.344
        if east:
            p=[front(midx,z0,back)]
            for j in range(16):
                a=tau*j/16;r=.050 if j%2==0 else .018
                p.append(front(midx+r*sin(a),z0+r*cos(a),back))
            faces=[(0,(i+1)%16+1,i+1) for i in range(16)]
        else:
            p=[]
            for j in range(11):
                t=j/10;ang=pi*(.32+1.37*t)
                for off in (0,.017*sin(pi*t)):
                    p.append(front(midx+(.046-off)*cos(ang),z0+(.05-off)*sin(ang),back))
            faces=[(j,j+1,j+3,j+2) for j in range(0,20,2)]
        for q in p:q.y+=.004 if back else -.004
        fabric_face(body,p,[f[::-1] for f in faces] if back else faces,"brass")
    if role in ARMOR:
        # Two tiers of laced, overlapping shoulder scales, clear of the drawing wrist.
        for side in (-1,1):
            bind=kit.brush("Arm."+("L" if side==1 else "R"))
            for j in range(2):
                for k in range(4):
                    a=-1.12+k*.53; x=side*(.209+.038*j+.033*cos(a));y=.018+.083*sin(a);z=1.421-.055*j
                    bind.plate([(x,y-.021,z),(x,y+.023,z),(x+side*.013,y+.020,z-.049),(x+side*.017,y,z-.060),
                                (x+side*.013,y-.021,z-.049)],(.008*side,0,0),"bronze")
    if role in LABOR or role in {"monk","king","hospitaller_standard"}:
        waist.loft(((.168,.027,.885,.035,.030),(.172,.027,.905,.042,.044),
                    (.168,.027,.988,.042,.040),(.169,.028,1.005,.038,.037)),"hide" if role in LABOR else "lapis",10)
        waist.rod((.172,0,1.001),(.172,-.006,.939),.006,.006,"brass",6)


def build(rig,base,role,east,retained_faces,ref,fitting,livery=None):
    for vertex in base.data.vertices: vertex.co=head_proportions(vertex.co)
    base.data.update()
    tags=[None if 1.49<p.center.z<1.752 and abs(p.center.x)<.155 else "covered" for p in base.data.polygons]
    skin=body_subset(base,tags,skin=True);soften_skin(skin)
    with patch.dict(SWATCH,{**PIGMENTS,**(livery.PIGMENTS if livery else {})}):
        cloth=make_atlas("Xuanyao field silks" if east else "Oasis cotton and indigo",
                         [*dict.fromkeys([*PIGMENTS,*(livery.PIGMENTS if livery else ())])])
        dye,_=make_atlas("Regimental dyed coat",["team"],team=True)
        bodice=coat(rig,role,east,cloth,dye,livery)
        pieces=[bodice]
        for side in ("R","L"):pieces.extend(limbs(rig,side,cloth,dye,bodice,east,role,livery))
        kit=UnitMesh("Eight-ray fittings" if east else "Oasis crescent fittings")
        headwear(kit,role,east);decor(kit,role,east,bodice)
        from task271_foot_role import role_layers,national_badge
        role_layers(kit,rig,role,east)
        issued_decals=len(kit.faces)
        national_badge(kit,rig,ref,fitting,role,east)
        if role=="repeater_crossbowman":
            from task271_foot_role import repeater_case
            repeater_case(kit,rig)
        if livery:
            # Budget the face against the original wardrobe, not the new
            # fittings. Replacing a cap cannot silently re-decimate the head.
            original=finish_kit(kit,rig)
            for o in [*pieces,original]:o.data.calc_loop_triangles()
            original_faces=sum(len(o.data.loop_triangles) for o in [*pieces,original])
            if not east and role in {"shield_swordsman","skirmisher","militia"}:
                del kit.faces[issued_decals:]
                del kit.face_materials[issued_decals:]
                if not getattr(livery,"custom_shield",False):
                    national_badge(kit,rig,ref,fitting,role,east,replace_shield=True)
            livery.replace_fittings(kit,role,east,bodice)
            import bpy
            bpy.data.objects.remove(original,do_unlink=True)
        else:
            original_faces=None
        finished=finish_kit(kit,rig)
        if livery: livery.dye_fittings(finished,kit,dye)
        pieces.append(finished)
    for o in pieces:o.data.calc_loop_triangles()
    budget=5940-retained_faces-(original_faces if livery else sum(len(p.data.loop_triangles) for p in pieces))
    if budget<350:raise ValueError(f"Insufficient remaining head budget: {budget}")
    skin.data.calc_loop_triangles()
    if len(skin.data.loop_triangles)>budget:reduce(skin,budget)
    return merge([*pieces,skin])
