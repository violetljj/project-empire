"""Aegis kettle hat, belted tabard and spear fitted to the authored human rig."""

from math import cos, sin, tau

from mathutils import Vector
from mathutils.bvhtree import BVHTree

from heraldry import make_decal
from mesh import UV_SURFACE
from unit_mesh import UnitMesh
from villagers.body import SCALE, fit, head_proportions, shell
from villagers.garments import GRIP
from villagers.textiles import assign_atlas, make_atlas


ID = "v2_spearman_west_europe"
CLIPS = ("idle", "walk", "run", "attack", "death")
WEST = "west_europe"


def uniform_tags(tags):
    dye = {"tunic": "gambeson", "linen": "mail", "smoke": "hose"}
    return [dye.get(tag, tag) for tag in tags]


def kettle_hat():
    kit = UnitMesh("Dished cap and iron brim")
    hat = kit.brush("Head")
    hat.loft([(0,.012,1.724,.106,.133), (0,.016,1.755,.111,.128),
              (0,.020,1.824,.100,.115), (0,.025,1.883,.078,.088),
              (0,.029,1.925,.046,.058), (0,.030,1.940,.013,.024)], "helmet", 16)
    rim = [(1.690,.108,.131), (1.672,.165,.163), (1.682,.172,.171), (1.725,.112,.134)]
    loops = [[(width*cos(a), .012+depth*sin(a), z+.012*sin(a))
              for a in (i*tau/18 for i in range(18))] for z,width,depth in rim]
    hat.sections(loops,"steel",(False,False))
    hat.sections((loops[0],loops[-1]),"belt",(False,False))
    for x in (-.082,.082):
        hat.jewel((x,-.067,1.777),(.008,.009,.008),"fitting")
    obj = shell(kit.name, [head_proportions(fit(v)) for v in kit.vertices], kit.faces, bone="Head")
    return obj,kit.face_materials,"gear",None


def tabard_surface(body):
    body.data.calc_loop_triangles()
    skin = BVHTree.FromPolygons([v.co for v in body.data.vertices],
                                [tuple(t.vertices) for t in body.data.loop_triangles], all_triangles=True)

    def project(x, z, side, folds=0):
        point = fit((x,0,z))
        ray = Vector((0,-side,0))
        hit, _, _, _ = skin.ray_cast(Vector((point.x,side*.54,point.z)),ray,.54)
        extent = abs(hit.y) if hit is not None else 0
        width = max(.075, .215 - .89*x*x) if z < 1.10 else max(.069,.153-.91*x*x)
        point.y = side*(max(extent+.015,width*SCALE)+folds*SCALE)
        return point

    return project


def coat_panels(body, identity, scratch):
    project = tabard_surface(body)
    positions, neutral, colors, charts, trim_tags = [], [], [], [], []
    torso = ((1.520,.170),(1.460,.189),(1.365,.181),(1.266,.157),(1.176,.155),
             (1.097,.168),(1.032,.180),(.979,.187),(.878,.204),(.744,.223),(.620,.232),(.585,.229))
    fractions = (-1,-.91,-.72,-.38,-.11,.11,.38,.72,.91,1)
    width = len(fractions)
    for side in (-1,1):
        start = len(positions)
        for row,(z,span) in enumerate(torso):
            for col,s in enumerate(fractions):
                x = span*s
                sweep = max(0,1-z)*.011*sin(8*s+.28*row) + .0035*cos(4*s+.22*row)
                if 1.03 <= z <= 1.10:
                    sweep += .009
                notch = .035*max(0,1-abs(s)*4) if row == len(torso)-1 else 0
                positions.append(project(x,z+notch,side,sweep))
                if row == len(torso)-1 or col == width-1:
                    continue
                if col == 4 and row >= len(torso)-3:
                    continue
                a = start+row*width+col
                face = (a,a+width,a+width+1,a+1) if side < 0 else (a+1,a+width+1,a+width,a)
                belt = z == 1.097
                if belt or col in (0,width-2) or row == len(torso)-2:
                    neutral.append(face)
                    trim_tags.append("belt" if belt else "linen_edge")
                else:
                    colors.append(face)
                    u0,u1 = ((fractions[j]+1)*.5 for j in (col,col+1))
                    v0,v1 = (1-j/(len(torso)-1) for j in (row,row+1))
                    uv = ((u0,v0),(u0,v1),(u1,v1),(u1,v0))
                    charts.append(uv if side < 0 else uv[::-1])
    # Visible joins over the shoulders close each side of the overgarment.
    for sign in (-1,1):
        start = len(positions)
        for y,z in ((-.149,1.520),(-.071,1.550),(.030,1.574),(.099,1.549),(.151,1.510)):
            positions.extend(fit((sign*x,y,z)) for x in (.122,.170))
        for i in range(4):
            a = start+2*i
            face = (a,a+1,a+3,a+2)
            neutral.append(face if sign > 0 else face[::-1])
            trim_tags.append("linen_edge")
    trim = shell("Turned linen edges and shoulder joins", positions, neutral, body=body)
    cloth = shell("Separate dyed tabard front and back", positions, colors, body=body)
    team, cells = make_atlas(identity, ("team",), team=True)
    cloth.data.materials.append(team)
    assign_atlas(cloth, ["team"]*len(colors), charts, "sleeve", cells)
    crest = coat_badge(body, project, scratch)
    return (trim,trim_tags,"sleeve",None),cloth,crest


def coat_badge(body, project, scratch):
    vertices, faces = [], []
    count = 5
    for row in range(count):
        for col in range(count):
            s,t = col/(count-1),row/(count-1)
            vertices.append(project(.236*(s-.5),1.201+.230*t,-1,.015))
            if row < count-1 and col < count-1:
                a = row*count+col
                faces.append((a,a+1,a+count+1,a+count))
    decal = shell("Aegis cross decal on the tabard", vertices, faces, body=body)
    decal.data.materials.append(make_decal(WEST,scratch/"aegis-emblem.png"))
    uv = decal.data.uv_layers.new(name=UV_SURFACE)
    for loop in decal.data.loops:
        row,col = divmod(loop.vertex_index,count)
        uv.data[loop.index].uv = (col/(count-1),row/(count-1))
    return decal


def waist_kit(body):
    kit = UnitMesh("Waist belt and iron buckle")
    belt = kit.brush("Chest")
    for sign in (-1,1):
        rows = [(sign*x,y,z) for x,y in ((.162,-.205),(.201,-.14),(.214,-.064),(.204,.076),(.161,.200))
                for z in (1.034,1.093)]
        faces = [(2*i,2*i+2,2*i+3,2*i+1) for i in range(4)]
        belt.solid(rows,faces if sign>0 else [f[::-1] for f in faces],"belt")
    y = -.241
    for a,b in (((-.031,y,1.043),(.031,y,1.043)),((-.031,y,1.081),(.031,y,1.081)),
                ((-.031,y,1.043),(-.031,y,1.081)),((.031,y,1.043),(.031,y,1.081)),
                ((-.028,y-.008,1.062),(.025,y-.008,1.062))):
        belt.rod(a,b,.006,.005,"fitting",5)
    obj = shell(kit.name,[fit(v) for v in kit.vertices],kit.faces,body=body)
    return obj,kit.face_materials,"gear",None


def spear():
    kit = UnitMesh("Ash spear and forged socket")
    brush = kit.brush("WorkTool")
    axis = Vector((-.045,-.14,1)).normalized()
    butt = GRIP-axis*.884
    shoulder = GRIP+axis*1.126
    front = Vector((0,-1,0))
    cross = axis.cross(front).normalized()
    brush.rod(butt,shoulder,.016,.014,"ash",9)
    brush.rod(butt,butt+axis*.091,.019,.017,"helmet",8)
    brush.rod(GRIP-axis*.092,GRIP+axis*.103,.021,.020,"hide",9)
    brush.rod(shoulder-axis*.083,shoulder+axis*.079,.024,.018,"steel",9)
    rows = []
    for distance,span,depth in ((.039,.014,.013),(.110,.044,.014),(.173,.031,.010),(.285,.003,.003)):
        middle = shoulder+axis*distance
        rows.append([middle-cross*span,middle+front*depth,middle+cross*span,middle-front*depth])
    start = len(kit.faces)
    brush.sections(rows,"steel")
    for row in range(len(rows)-1):
        kit.face_materials[start+1+4*row] = "edge"
    obj = shell(kit.name,[fit(v) for v in kit.vertices],kit.faces,bone="WorkTool")
    return obj,kit.face_materials,"gear",None
