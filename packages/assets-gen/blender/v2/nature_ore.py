"""Gold lodes share vertices with the fractured host rock they cross."""

from math import cos, sin, tau
from random import Random

from mesh import material, mesh, plain


def host_rock(rng, host, ore):
    corners = 14
    low_gold = 3
    lode_heights = (.661,.631,.574,.487,.461,.509,.586,.612,.542,.446,.412,.456,.535,.607)
    lode_widths = (.095,.080,.030,.018,.022,.068,.057,.023,.024,.056,.086,.102,.151,.121)
    points = []
    for ring, base_radius in enumerate((.74,.99,.96,.91,.87,.77,.56,.38)):
        for k in range(corners):
            angle = tau*k/corners
            vein = lode_heights[k]
            width = lode_widths[k]
            shoulder = max(.754,vein+width*.5+.071)
            heights = (0,.145,.29,vein-width*.5,vein+width*.5,shoulder,.888,.958)
            height = heights[ring]
            if ring in (1,2,6,7):
                height += rng.uniform(-.037,.041)
            outline = (1+.11*sin(3*angle+.54)+.087*cos(5*angle-.41))
            radius = (base_radius + rng.uniform(-.045,.047)) * outline
            x = .878*radius*cos(angle)-.075*height
            y = .698*radius*sin(angle)+.098*height
            points.append((x,y,height))
    faces, materials = [], []
    for ring in range(7):
        for corner in range(corners):
            left = ring*corners + corner
            right = ring*corners + (corner+1) % corners
            quad = (left,right,right+corners,left+corners)
            triangles = ((quad[0],quad[1],quad[2]),(quad[0],quad[2],quad[3]))
            for side, triangle in enumerate(triangles):
                faces.append(triangle)
                # The main seam crosses the front and carries round two adjacent faces.
                exposed = ring == low_gold and (corner >= 9 or corner <= 1)
                # Wedges branch into the host at the joints, with their narrow ends buried.
                if exposed or (ring,corner,side) in ((2,10,1),(4,12,0),(4,13,1),(2,0,1)):
                    materials.append(1 if (corner+side) % 4 else 2)
                elif ring == low_gold and corner in (5,6):
                    materials.append(2)
                else:
                    materials.append(0)
    faces.append(tuple(range(corners))[::-1])
    faces.append(tuple(range(len(points)-corners,len(points))))
    materials.extend((0,0))
    obj = mesh("Angular continuous gold-bearing bedrock", points, faces, host)
    for surface in ore:
        obj.data.materials.append(surface)
    for face, index in zip(obj.data.polygons,materials,strict=True):
        face.material_index = index


def talus(rng, label, center, widths, host):
    n = 7
    cx,cy = center
    sx,sy,sz = widths
    vertices = []
    for ring, radius in enumerate((.86,1,.59)):
        for i in range(n):
            a = tau*i/n+i*.025
            r = radius*rng.uniform(.82,1.17)
            z = (0,sz*.36,sz*rng.uniform(.73,1.14))[ring]
            vertices.append((cx+cos(a)*sx*r+.07*ring*sx,cy+sin(a)*sy*r,z))
    faces = [tuple(range(n))[::-1], tuple(range(2*n,3*n))]
    for ring in range(2):
        for i in range(n):
            j = (i+1) % n
            a,b,c,d = ring*n+i,ring*n+j,(ring+1)*n+j,(ring+1)*n+i
            faces.extend(((a,b,c),(a,c,d)))
    mesh(label, vertices, faces, host)


def gold_deposit():
    rng = Random(79811)
    host = material("stone_rough")
    clean = plain("Native gold lode faces",(.98,.687,.227),.31,.73)
    rind = plain("Tarnished gold lode in contact rock",(.49,.323,.080),.49,.57)
    host_rock(rng, host, (clean,rind))
    for center, dimensions in (((-.53,-.56),(.26,.22,.25)),((.48,-.54),(.25,.18,.29)),
                               ((.65,.41),(.19,.26,.20)),((-.35,.53),(.15,.18,.19))):
        talus(rng,"Displaced host-rock chips at the base",center,dimensions,host)
