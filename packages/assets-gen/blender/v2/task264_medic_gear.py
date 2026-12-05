"""Fitted dressing panniers and an unarmed Khanate standard, in workwear metres."""

from math import cos, pi, radians, sin, tau

import bpy
from mathutils import Quaternion, Vector

from heraldry import TEAM_MATERIAL
from unit_mesh import UnitMesh
from villagers.body import fit, shell
from villagers.garments import GRIP
from villagers.textiles import assign_atlas, make_atlas


HAND = fit(GRIP)
STAFF_AXIS = Vector((0, 0, 1))
STAFF_HEEL = HAND - STAFF_AXIS * .850
STAFF_TOP = HAND + STAFF_AXIS * 1.610
POCKET_MOUTH = Vector((.245, -.135, 1.010))


def cut_panel(brush, vertices, faces, swatch):
    # Folding cloth can be concave; keep the front/back winding from its flat pattern.
    kit = brush.mesh
    first = len(kit.vertices)
    kit.vertices.extend(Vector(p) for p in vertices)
    kit.groups.setdefault(brush.bone, []).extend(range(first, first + len(vertices)))
    kit.faces.extend(tuple(first+i for i in face) for face in faces)
    kit.face_materials.extend([swatch]*len(faces))
    return first


def standard(kit, charts):
    brush = kit.brush("WorkTool")
    h = HAND
    along = Vector((-.76,-.65,0)).normalized()
    normal = Vector((along.y,-along.x,0))
    # The grip is a thin oval of ash, wrapped in leather where the hand closes.
    def stave(levels,tag,caps=(True,True)):
        rows=[]
        for z,w,d in levels:
            mid=Vector((h.x,h.y,z))
            rows.append([mid+along*(w*cos(tau*j/10))+normal*(d*sin(tau*j/10)) for j in range(10)])
        brush.sections(rows,tag,caps)
    stave(((STAFF_HEEL.z,.026,.010),(STAFF_HEEL.z+.028,.0292,.012),
           (h.z-.100,.0288,.0108),(h.z+.104,.0288,.0108),(STAFF_TOP.z-.067,.0292,.0116)),"ash")
    stave(((STAFF_TOP.z-.076,.0288,.0124),(STAFF_TOP.z-.060,.0308,.0144),
           (STAFF_TOP.z-.029,.030,.0136),(STAFF_TOP.z,.018,.010)),"fitting")
    stave(((h.z-.106,.030,.012),(h.z+.104,.030,.012)),"belt",(False,False))
    # The first vertical set of loops wraps inside the pole. Once posed,
    # there's no hairline background sliver along the hoist, on either side.
    turn = Quaternion(STAFF_AXIS,radians(4))
    fly_axis,fly_normal = turn@along,turn@normal
    def cloth(u,v,depth=0):
        fly = .5472*u
        top = STAFF_TOP.z-.116-.0344*u
        foot = top-.472+.0384*sin(2.5*pi*u)**2-.032*u**4
        ripple = u*(.0152*sin(tau*u+.37*v)+.008*sin(pi*v-.52*u))
        return Vector((h.x,h.y,foot+v*(top-foot))) + fly_axis*fly + fly_normal*(ripple+depth)

    cols,rows=8,3
    uv=[(i/cols,j/rows) for j in range(rows+1) for i in range(cols+1)]
    n=len(uv)
    points=[cloth(u,v,d) for d in (.004,-.004) for u,v in uv]
    front=[(j*(cols+1)+i,j*(cols+1)+i+1,(j+1)*(cols+1)+i+1,(j+1)*(cols+1)+i)
           for j in range(rows) for i in range(cols)]
    edge=[*range(cols+1),*(j*(cols+1)+cols for j in range(1,rows+1)),
          *range(n-2,n-cols-2,-1),*(j*(cols+1) for j in range(rows-1,0,-1))]
    faces=front+[tuple(n+i for i in reversed(face)) for face in front]
    faces.extend((a,b,n+b,n+a) for a,b in zip(edge,edge[1:]+edge[:1]))
    start=cut_panel(brush,points,faces,"team")
    charts.update((start+i,(.028+.944*u,.028+.944*v)) for i,(u,v) in enumerate(uv+uv))

    for z in (cloth(0,0).z+.035,cloth(0,.52).z,cloth(0,1).z-.020):
        stave(((z-.012,.0304,.0128),(z+.012,.0304,.0128)),"belt",(False,False))
    # Work in the actual triangulated cloth surface so the bright appliques
    # sit on the facing, including where the lower cut rises between panels.
    def sewn(u,v,side):
        cx=min(cols-1,int(u*cols)); cy=min(rows-1,int(v*rows))
        x=u*cols-cx; y=v*rows-cy
        corner=(cy*(cols+1)+cx)+(0 if side>0 else n)
        a,b,c,d=(points[corner+i] for i in (0,1,cols+2,cols+1))
        p=a*(1-x)+b*(x-y)+c*y if x>=y else a*(1-y)+c*x+d*(y-x)
        return p+fly_normal*side*.0028
    for side in (-1,1):
        for height in (.31,.57):
            us=(.19,.25,.375,.49,.50,.625,.75,.82)
            patch=[]
            for u in us:
                peak=height+.205*(1-max((.49-u)/.30,(u-.49)/.33))
                patch.extend((sewn(u,peak-.095,side),sewn(u,peak,side)))
            strip=[(2*i,2*i+2,2*i+3,2*i+1) for i in range(len(us)-1)]
            cut_panel(brush,patch,strip if side>0 else [face[::-1] for face in strip],"linen_edge")

    # Seat the narrower handle against the inside of the gripping fingers.
    # A small rake in the socket brings the pole upright in the relaxed carry.
    rake = Quaternion((1,0,0),radians(-1.2)) @ Quaternion((0,1,0),radians(4))
    grip = h + Vector((.01035,.00607,0))
    for index in kit.groups["WorkTool"]:
        kit.vertices[index] = grip + rake @ (kit.vertices[index]-h)


def dressing_bags(kit):
    bag=kit.brush("Spine")
    p=POCKET_MOUTH
    # The outer wall broadens towards the bottom like a soft leather panier.
    bag.loft([(p.x-.009,p.y+.009,.706,.075,.095),(p.x+.004,p.y+.008,.732,.106,.127),
              (p.x+.009,p.y,.820,.116,.131),(p.x+.005,p.y,.935,.114,.121),
              (p.x,p.y,1.010,.094,.104)],"hide",10)
    bag.loft([(p.x+.003,p.y,.985,.102,.111),(p.x,p.y,1.014,.098,.108)],
             "belt",10,(False,False))
    # A turned lid lies back over the forward wall, leaving the rolls visible.
    flap=[(.176,-.216,1.007),(.236,-.251,1.010),(.289,-.255,.992),
          (.329,-.218,.971),(.327,-.231,.901),(.296,-.251,.869),
          (.231,-.265,.856),(.183,-.243,.881)]
    bag.plate(flap,(0,.009,0),"boot_edge")
    bag.plate([(.251,-.258,.978),(.271,-.257,.978),(.272,-.264,.845),
               (.255,-.267,.835)],(0,.006,0),"belt")
    bag.jewel((.264,-.267,.883),(.022,.009,.014),"fitting")
    # Dressings have a visible dark bore, linen core, and cotton tape. Their
    # end grain faces the field camera (+X, -Y), away from the wearer's body.
    direction=Vector((.80,-.57,.17)).normalized()
    for center,r,len_ in ((p+Vector((.002,-.012,.022)),.045,.199),
                          (p+Vector((.010,.070,.032)),.049,.215)):
        a=center-direction*len_/2
        b=center+direction*len_/2
        bag.rod(a,b,r*.94,r,"hood",11)
        bag.rod(a.lerp(b,.43),a.lerp(b,.54),r+.002,r+.002,"linen",10,(False,False))
        bag.rod(b,b+direction*.0025,r*.43,r*.43,"hide",9,(False,True))
        bag.rod(b+direction*.003,b+direction*.0045,r*.22,r*.22,"lining",8,(False,True))
    # The smaller pouch balances the dressing bag under the staff arm. A
    # corked bottle protrudes from its throat, above the retaining belt loop.
    bx,by=-.208,-.064
    bag.loft([(bx,by,.752,.055,.061),(bx-.014,by,.778,.077,.076),
              (bx-.016,by,.873,.082,.080),(bx,by,.961,.063,.061)],"hide",8)
    bag.loft([(bx,by,.933,.067,.068),(bx,by,.959,.066,.063)],"belt",8,(False,False))
    bag.loft([(bx,by,.927,.042,.044),(bx,by,.977,.047,.046),
              (bx,by,.994,.025,.024),(bx,by,1.022,.018,.018)],"boot",8)
    bag.rod((bx,by,1.020),(bx,by,1.043),.020,.022,"ash",7)
    for x,y in ((.185,-.108),(-.180,-.060)):
        bag.plate([(x-.017,y,1.053),(x+.017,y,1.053),(x+.023,y-.028,.940),
                   (x-.016,y-.029,.940)],(0,.009,0),"belt")


def equipment_chart(face, verts):
    points=[verts[i] for i in face]
    normal=(points[1]-points[0]).cross(points[2]-points[0])
    axis=max(range(3),key=lambda i:abs(normal[i]))
    u,v=((1,2),(0,2),(0,1))[axis]
    left,bottom=min(p[u] for p in points),min(p[v] for p in points)
    width=max(.28,max(p[u] for p in points)-left)
    height=max(.36,max(p[v] for p in points)-bottom)
    return [(.035+.93*(p[u]-left)/width,.035+.93*(p[v]-bottom)/height) for p in points]


def gear(rig):
    """Return one weighted object to join before villagers.build.fit_rig."""
    team=bpy.data.materials[TEAM_MATERIAL]
    kit=UnitMesh("Khanate field medical gear")
    cloth_uv={}
    standard(kit,cloth_uv)
    dressing_bags(kit)
    obj=shell(kit.name,kit.vertices,kit.faces)
    for name,ids in kit.groups.items():
        obj.vertex_groups.new(name=name).add(ids,1,"REPLACE")
    neutral,cells=make_atlas(kit.name,set(kit.face_materials)-{"team"})
    obj.data.materials.append(neutral)
    obj.data.materials.append(team)
    cells["team"]=(0,0,1)
    uv=[[cloth_uv[i] for i in face] if tag=="team" else equipment_chart(face,kit.vertices)
        for face,tag in zip(kit.faces,kit.face_materials,strict=True)]
    assign_atlas(obj,kit.face_materials,uv,None,cells)
    for face,tag in zip(obj.data.polygons,kit.face_materials,strict=True):
        if tag=="team":
            face.material_index=1
    obj.data.set_sharp_from_angle(angle=.85)
    return [obj]
