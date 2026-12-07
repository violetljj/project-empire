"""A fitted crimson court robe, pleated skirts and hanging sleeves for the ward inspector."""
from math import cos, pi, sin, tau

from mathutils import Vector

from villagers.body import ease, shell
from villagers.textiles import assign_atlas
from villagers.workwear_parts import surface_tree


PIGMENTS = {
    "cinnabar": ("965447", "wool"), "cinnabar_edge": ("493f39", "edge"),
    "silk_ink": ("393837", "linen"), "silk_shade": ("524b49", "edge"),
    "cloud": ("d6c8ac", "linen"), "ochre_silk": ("cbab70", "edge"),
    "seal_ink": ("714b44", "wood"), "ledger": ("455554", "linen"),
    "paper": ("d5c39f", "linen"), "legcloth": ("675d53", "wool"),
}


def panel(name, rows, tags, rig, cloth, skin_weights, *, reverse=False, dyed=None, dye_tag="cinnabar"):
    """Closed circumferential panels, with the hem and cuff turnbacks in the same mesh."""
    columns = len(rows[0])
    verts = [Vector(p) for row in rows for p in row]
    faces, labels = [], []
    for r, tag in enumerate(tags):
        for c in range(columns):
            after = (c+1) % columns
            f = (r*columns+c, r*columns+after, (r+1)*columns+after, (r+1)*columns+c)
            faces.append(tuple(reversed(f)) if reverse else f)
            labels.append(tag)
    obj = shell(name, verts, faces)
    for index, point in enumerate(verts):
        for bone, weight in skin_weights(index//columns, point).items():
            if weight:
                group = obj.vertex_groups.get(bone) or obj.vertex_groups.new(name=bone)
                group.add([index], weight, "REPLACE")
    mat, cells = cloth
    obj.data.materials.append(mat)
    assign_atlas(obj, labels, None, "skirt", cells, verts)
    if dyed is not None:
        obj.data.materials.append(dyed)
        for face, label in zip(obj.data.polygons,labels,strict=True):
            if label==dye_tag:
                face.material_index=1
    obj.parent = rig
    return obj


def robe(rig, cloth, dye):
    # The quartered hem has side slits and soft pressed folds, not a cylindrical tube.
    sections = ((.856,.230,.162,.150),(.741,.242,.174,.155),(.619,.247,.179,.168),(.569,.252,.184,.180),(.550,.256,.187,.183),(.560,.263,.193,.188),
                (.591,.259,.190,.183),(.711,.257,.191,.173),(.823,.251,.185,.169),
                (.963,.218,.170,.147),(1.044,.189,.152,.135),(1.069,.174,.147,.134),
                (1.178,.185,.165,.142),(1.324,.222,.161,.160),(1.419,.217,.141,.148),
                (1.471,.167,.113,.124),(1.511,.098,.089,.089),(1.526,.080,.069,.076))
    rows = []
    for z, xrad, front, back in sections:
        row = []
        hang = 1-ease(.57,1.04,z)
        for i in range(32):
            a = i*tau/32
            fold = hang*(.009*cos(9*a+.42)+.004*cos(13*a-.9))
            row.append(((xrad+fold)*sin(a),.025-((front if cos(a)>0 else back)+fold)*cos(a),
                        z+hang*(.045*abs(sin(a))**16+.008*cos(7*a))))
        rows.append(row)
    def weights(_, p):
        x,y,z = p
        if z<1.043:
            t = .44*(1-ease(.55,1.043,z))
            side = ease(-.098,.098,x)
            return {"Spine":1-t, "Thigh.R":t*(1-side), "Thigh.L":t*side}
        shoulder = ease(1.11,1.37,z)
        return {"Spine":1-shoulder, "Chest":shoulder}
    return panel("Court robe 路 pleated walking gores",rows,
                 ["cinnabar_edge"]*6+["cinnabar"]*11,rig,cloth,weights,dyed=dye)


def sleeve(rig, side, cloth, bodice, dye):
    bones = rig.data.bones
    shoulder, elbow, wrist = [bones[f"{b}.{side}"].head_local for b in ("Arm","Fore","Hand")]
    direction = (wrist-shoulder).normalized()
    forward = Vector((0,-1,0))
    forward = (forward-direction*forward.dot(direction)).normalized()
    across = direction.cross(forward)
    # Outer bell, contrasting facing, inner cuff and bare wrist share a turned opening.
    seam = surface_tree(bodice)
    cuts = ((-.13,.064,.071),(.10,.079,.082),(.46,.079,.087),(.88,.091,.106),
            (1.12,.097,.119),(1.48,.106,.137),(1.72,.102,.139),(1.75,.103,.137),
            (1.76,.092,.122),(1.61,.085,.106),(1.60,.048,.053),(1.88,.044,.047))
    rows = []
    for t, width, depth in cuts:
        center = shoulder.lerp(elbow,t) if t<1 else elbow.lerp(wrist,t-1)
        row = []
        for j in range(18):
            a = tau*j/18
            fold = .004*sin(5*a+.65*t)+.003*cos(8*a-1.3*t)
            point = center+(width+fold)*cos(a)*forward+(depth+fold)*sin(a)*across
            if t < .11:
                sewn, normal, _, _ = seam.find_nearest(point)
                point = point.lerp(sewn-.009*normal, 1. if t<0 else .43)
            row.append(point)
        rows.append(row)
    def weights(i, _):
        t = cuts[i][0]
        upper = 1-ease(.56,1.22,t)
        sewn = .94 if i==0 else .48 if i==1 else .0
        return {"Chest":sewn, f"Arm.{side}":upper-sewn, f"Fore.{side}":1-upper}
    return panel("Court robe 路 bell sleeve "+side,rows,
                 ["cinnabar"]*6+["cinnabar_edge","ochre_silk","cinnabar_edge","cloud","cloud"],
                 rig,cloth,weights,dyed=dye)


def leggings(rig, side, cloth):
    sign = 1 if side=="L" else -1
    cuts = ((.200,.053,.053),(.301,.060,.065),(.410,.067,.070),
            (.520,.076,.078),(.646,.084,.089),(.757,.091,.093),(.832,.080,.075),(.880,.072,.060))
    rows = []
    for z,rx,ry in cuts:
        x = sign*(.162-.033*ease(.20,.76,z))
        rows.append([(x+rx*sin(tau*i/16),.048-ry*cos(tau*i/16),z) for i in range(16)])
    def weights(_,p):
        above=ease(.407,.604,p.z)
        return {f"Thigh.{side}":above, f"Shin.{side}":1-above}
    return panel("Undyed riding trousers "+side,rows,["legcloth"]*7,rig,cloth,weights)


def court_trim(kit, garment, team):
    from task271_official_gear import fabric_face
    surface = surface_tree(garment)
    def contact(x,z,front,raise_by):
        sign = -1 if front else 1
        point, normal, _, _ = surface.ray_cast(Vector((x,sign*.52,z)),Vector((0,-sign,0)),1.04)
        return Vector((x,point.y+sign*raise_by,z))
    for front in (True,False):
        # Square rank patch on both faces: a fixed old-gold frame and eight-point star.
        cloth = kit.brush("Chest")
        dye = team.brush("Chest")
        z0=1.275 if front else 1.330
        hw,hh = (.100,.105) if front else (.117,.123)
        def spot(x,h,d):
            return contact(x,z0+h,front,d)
        for brush,w,h,depth,tag in ((cloth,hw+.009,hh+.009,.005,"ochre_silk"),
                                    (dye,hw,hh,.009,"team")):
            grid = [[spot(i*w/2,j*h/2,depth) for i in range(-2,3)] for j in range(-2,3)]
            pts=[v for line in grid for v in line]
            faces=[(i,i+1,i+6,i+5) for i in range(20) if i%5<4]
            fabric_face(brush,pts,faces if front else [f[::-1] for f in faces],tag)
        star=[spot(0,0,.015)]
        for i in range(16):
            a=i*pi/8
            radius=(.79 if i%4==0 else .62) if i%2==0 else .23
            star.append(spot(hw*radius*sin(a),hh*radius*cos(a),.015))
        faces=[(0,(i+1)%16+1,i+1) for i in range(16)]
        fabric_face(cloth,star,faces if front else [f[::-1] for f in faces],"ochre_silk")
    lapel=kit.brush("Chest")
    for sign in (-1,1):
        rows=[]
        for i in range(7):
            t=i/6
            x=sign*(.057*(1-t)-.026*t)
            z=1.501*(1-t)+1.411*t
            rows.extend([contact(x+k*.011,z+k*.009,True,.006) for k in (-1,1)])
        fabric_face(lapel,rows,[(i,i+2,i+3,i+1) for i in range(0,12,2)],"silk_ink")


def belt(kit):
    brush = kit.brush("Spine")
    cuts = ((1.004,.197,.159),(1.010,.200,.162),(1.064,.196,.158),(1.070,.188,.151))
    for (z,rx,ry),(h,sx,sy) in zip(cuts,cuts[1:]):
        brush.sections([[((x+.003)*sin(tau*i/24),.025-y*cos(tau*i/24),height)
                         for i in range(24)] for height,x,y in ((z,rx,ry),(h,sx,sy))],
                       "belt",(False,False))
    for j in range(11):
        a=tau*j/11
        q=Vector((.200*sin(a),.025-.164*cos(a),1.037))
        dx=Vector((.018*cos(a),.018*sin(a),0))
        dz=Vector((0,0,.013))
        brush.plate([q-dx-dz,q+dx-dz,q+dx+dz,q-dx+dz],
                    (.005*sin(a),-.005*cos(a),0),"fitting")
