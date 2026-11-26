"""Build the oak, date palm, stag and reliquary for the miniature landscape."""
from math import cos, sin, tau, pi
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, palette
from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from hero_ecology import build_oak_tree
from wilds_paint import apply_atlas


PIGMENTS = {
    "bark": "a38158", "bark_lit": "be9565", "bark_shade": "513f36",
    "lichen": "879048", "lichen_gold": "aaa152", "earth": "6f5a47",
    "spruce": "52725d", "spruce_mid": "6e8a68", "spruce_light": "91a477",
    "spruce_deep": "405e51", "oak_green": "829347", "oak_lime": "a1af61",
    "oak_shade": "576d39", "oak_sage": "91a451",
    "frond": "8e994a", "frond_dark": "727d46", "frond_light": "bfc262",
    "dates": "a65f38", "sand": "bdae81", "palm_bark": "ad8660",
    "shale": "857668", "slate": "a39584", "rock_lit": "c8b194", "quartz": "c1ac8c",
    "ochre": "a67a45", "ore": "e2a83f", "electrum": "ffe08a",
    "gold": "d89a37", "brass": "ae7331", "gilt": "f7cc68",
    "indigo": "fff0d9", "enamel": "fff1d8", "ruby": "ce4f35", "amber": "ffbc5d",
    "stone": "b4a188", "lip": "d8c7a3", "recess": "f3e5cb",
    "pelt": "fff5df", "coat": "b47646", "back": "965432", "cheek": "d9a169", "belly": "ead2a5",
    "legs": "8d6446", "ivory": "fff0c5", "eye": "362c2a", "horn": "8c714e",
}


def pigments():
    result = palette()
    matte = result["stone"][0]
    metal = result["brass"][0]
    glow = make_pbr_material("MAT_RELIC_GLOW", (1, 1, 1, 1), .36, .15,
                             emission_color=(1.0, .34, .048, 1), emission_strength=.55)
    node = glow.node_tree.nodes.new("ShaderNodeVertexColor")
    node.layer_name = "Pigment"
    glow.node_tree.links.new(node.outputs["Color"], glow.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    for name, value in PIGMENTS.items():
        rgb = tuple(int(value[i:i+2], 16) / 255 for i in (0, 2, 4))
        linear = tuple(c / 12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in rgb)
        material = metal if name in ("ore", "gold", "electrum", "brass", "gilt") else matte
        result[name] = (glow if name == "amber" else material, (*linear, 1))
    result["spray"] = (make_pbr_material("MAT_FOLIAGE_SPRAYS",(1,1,1,1),.92), (1.,1.,1.,1.))
    return result


class Landscape(Joinery):
    """Shape sections remain in world-space authoring coordinates, even for rigid actors."""
    def __init__(self):
        super().__init__()
        self.joint = None
        self.groups = {}

    def solid(self, points, faces, mat):
        start = len(self.verts)
        super().solid(points, faces, mat)
        if self.joint:
            self.groups.setdefault(self.joint, []).extend(range(start, len(self.verts)))

    def buried_rings(self, rings, material):
        # The root of a crystal, limb or ore ledge is embedded in opaque geometry.
        first_face=len(self.faces)
        self.rings(rings,material)
        del self.faces[first_face]
        del self.materials[first_face]

    def skin(self, path, sides, mat, turn=.18):
        """A tapered, curved limb; sections are normal to its centreline."""
        centers = [Vector(item[:3]) for item in path]
        direction = (centers[-1]-centers[0]).normalized()
        basis = Vector((0, 1, 0)) if abs(direction.y) < .8 else Vector((1, 0, 0))
        rings = []
        for j, point in enumerate(centers):
            tangent = (centers[min(j+1, len(centers)-1)] - centers[max(0, j-1)]).normalized()
            across = tangent.cross(basis).normalized()
            up = tangent.cross(across)
            radius = path[j][3]
            rings.append([point + radius*(across*cos(turn+i*tau/sides) + up*sin(turn+i*tau/sides))
                          for i in range(sides)])
        self.buried_rings(rings, mat)

    def spec(self, pos, scale, mat):
        x, y, z = pos
        w, d, h = scale
        pts = [(x+w,y,z),(x,y+d,z),(x-w,y,z),(x,y-d,z),(x,y,z+h),(x,y,z-h)]
        self.solid(pts, [(i,(i+1)%4,k) for i in range(4) for k in (4,5)], mat)

    def horizontal_rings(self, levels, sides, mat, angle=.17):
        self.rings([[(x + w*cos(angle+i*tau/sides), y + d*sin(angle+i*tau/sides), z)
                     for i in range(sides)] for x,y,z,w,d in levels], mat)

    def carve(self, name):
        axes = [list(v[i] for v in self.verts) for i in range(3)]
        offset = Vector((-(min(axes[0])+max(axes[0]))/2, -(min(axes[1])+max(axes[1]))/2, -min(axes[2])))
        self.verts = [v+offset for v in self.verts]
        obj = self.object(name, pigments(), ao=True)
        apply_atlas(obj, self.materials, offset)
        for joint, indices in self.groups.items():
            obj.vertex_groups.new(name=joint).add(indices, 1, 'REPLACE')
        return obj, offset


def forest_floor(g, cx, cy):
    for i, (dx,dy,r) in enumerate([(-.17,-.054,.104),(.12,-.114,.092),(.15,.076,.074),(-.18,.105,.067)]):
        g.horizontal_rings([(cx+dx,cy+dy,0,r,r*.67),(cx+dx,cy+dy,.045,r*1.1,r*.72),
                            (cx+dx+.012,cy+dy,.09 if i<2 else .07,r*.66,r*.48)],
                           5,["shale"]+["slate"]*5+["rock_lit"]*5+["lichen"])


def build_palm_tree(out_path):
    reset_scene()
    g=Landscape()
    levels = [(0,0,.015,.098,.093),(.07,-.045,.34,.079,.074),(.16,-.052,.68,.069,.063),
              (.19,-.033,1.04,.065,.059),(.232,.003,1.34,.069,.061),
              (.212,.03,1.54,.090,.082),(.21,.03,1.63,.068,.062)]
    g.horizontal_rings(levels, 7, "palm_bark")
    # Persistent leaf-base scars curve around the taper and alternate with bare bark.
    for j in range(1,6):
        x,y,z,w,d=levels[j]
        g.horizontal_rings([(x,y,z-.025,w*1.09,d*1.09),(x,y,z+.017,w*.99,d*.99)],
                           6,"bark_lit",angle=.28+j*.12)
    for i in range(9):
        a=i*tau/9+.22
        c,s=cos(a),sin(a)
        r=.55+.065*sin(i*3.4)
        pitch=-.015+.11*cos(i*2.2)
        def point(t, lateral, extra=0):
            return (.215+c*r*t-s*lateral, .025+s*r*t+c*lateral,
                    1.58+.29*sin(t*pi)-(.25+pitch)*t*t+extra)
        central = [point(j/6,0,.006) for j in range(7)]
        # Four pairs of tapering pinnae swept toward the tip; negative spaces survive at HUD scale.
        for j in range(6):
            t0=j/6
            t1=(j+1)/6
            halfwidth=.115*sin(pi*(.14+.77*(t0+.10)))+.023
            for side in (-1,1):
                p0, p1=central[j],central[j+1]
                outer=point(t1+.095,side*halfwidth,-.050)
                inside=point(t0+.07,side*halfwidth*.46,-.018)
                loop=[p0,p1,outer,inside]
                if side==-1:
                    loop.reverse()
                g.solid(loop,[(0,1,2),(0,2,3)],
                        ["frond_light" if i%3!=0 else "frond","frond" if i%3!=0 else "frond_dark"])
        spine=[]
        for j in range(4):
            t=j/3
            q=.007*(1-.65*t)
            spine.extend([point(t,-q,.010),point(t,q,.010)])
        g.solid(spine,[(k,k+2,k+3,k+1) for k in range(0,6,2)],"lichen_gold")
    forest_floor(g,-.013,.034)
    for side in (-1,1):
        for j in range(3):
            g.spec((.2+side*(.073+.020*j),-.047+.026*j,1.50-.045*j),(.046,.041,.062),"dates")
    for v in g.verts:
        v.x+=.10*(min(1,v.z/1.52)-.55)
        v.y+=.12*(min(1,v.z/1.52)-.55)
    g.carve("Date palm with divided pinnae")
    export_glb(str(out_path), export_vertex_color='ACTIVE')

def clipped_rectangle(x, y, z, width, depth, bevel):
    w,d=width/2,depth/2
    return [(x+dx, y+dy, z) for dx,dy in [(-w+bevel,-d),(w-bevel,-d),(w,-d+bevel),
            (w,d-bevel),(w-bevel,d),(-w+bevel,d),(-w,d-bevel),(-w,-d+bevel)]]


def build_relic(out_path):
    reset_scene()
    g=Landscape()
    def table(levels, mat):
        g.rings([clipped_rectangle(0,0,z,w,d,b) for z,w,d,b in levels],mat)
    table([(0,.70,.55,.085),(.045,.76,.60,.085),(.094,.72,.56,.08)],"stone")
    table([(.09,.65,.50,.07),(.135,.54,.42,.065),(.245,.50,.40,.055),
           (.29,.64,.51,.065),(.33,.62,.50,.066)], ["lip"]+["stone"]*8+["recess"]*8+["stone"]*8+["lip"]*9)
    table([(.33,.46,.27,.028),(.35,.53,.33,.03),(.386,.52,.32,.03)],"brass")
    # Jewel suspended behind the open lancet arcade. The two galleries are actual apertures.
    g.spec((0,0,.475),(.171,.115,.112),"amber")
    table([(.40,.39,.19,.025),(.48,.402,.19,.023),(.569,.39,.185,.022)],"enamel")
    for sy in (-1,1):
        y=sy*.143
        nodes=[-.222,0,.222]
        for x in nodes:
            g.horizontal_rings([(x,y,.383,.021,.019),(x,y,.398,.026,.024),
                                (x,y,.528,.020,.019),(x,y,.548,.030,.026)],4,"gilt",pi/4)
        for l,r in zip(nodes,nodes[1:]):
            mid=(l+r)/2
            # Three curve segments meet at the apex. Each is its own closed ribbon.
            inner=[(l+.012,.518),(l+.045,.552),(mid,.595),(r-.045,.552),(r-.012,.518)]
            for (x0,z0),(x1,z1) in zip(inner,inner[1:]):
                g.front([(x0,z0),(x1,z1),(x1,z1+.020),(x0,z0+.020)],y-.010,.020,"gold")
    # Enamel roof, gilded eaves, open gables and ridge crest of a portable shrine.
    for side in (-1,1):
        y=side*.177
        pts=[(-.264,y,.590),(.264,y,.590),(.230,0,.731),(-.230,0,.731)]
        g.solid(pts+[(x,yy,z-.018) for x,yy,z in pts],
                [(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)],"indigo")
        g.stick((-.267,y,.602),(.267,y,.602),.025,"gilt",n=4)
        for x in (-.244,.244):
            g.stick((x,y,.601),(x,0,.744),.023,"gold",n=4)
    g.stick((-.252,0,.742),(.252,0,.742),.032,"gilt",n=4)
    for x in (-.19,0,.19):
        g.spec((x,0,.769),(.023,.021,.040),"amber" if x==0 else "gilt")
    g.horizontal_rings([(0,0,.762,.025,.024),(0,0,.780,.038,.037),
                        (0,0,.806,.027,.026),(0,0,.842,.005,.005)],6,"gilt")
    obj,_=g.carve("Enamel shrine of the amber light")
    for vert in obj.data.vertices:
        v=vert.co
        if v.z > .331:
            v.x*=1.24
            v.y*=1.34
            v.z=.264+(v.z-.328)*.90
        else:
            v.z*=.81
    obj.data.update()
    export_glb(str(out_path), export_vertex_color='ACTIVE')


def deer_body(g, levels, n, colors):
    """Elliptical transverse sections of the torso/head; underside and spine painted separately."""
    rings=[]
    for y,z,w,h in levels:
        rings.append([(w*cos(i*tau/n),y,z+h*sin(i*tau/n)) for i in range(n)])
    mats=[colors[0]]
    for _ in range(len(levels)-1):
        for i in range(n):
            v=sin((i+.5)*tau/n)
            mats.append(colors[2] if v<-.60 else colors[1] if v>.88 else colors[0])
    g.rings(rings,mats+[colors[0]])


def build_deer(out_path):
    reset_scene()
    g=Landscape()
    joints={"Back":((0,.03,.38),None), "Neck":((0,-.157,.476),"Back")}
    g.joint="Back"
    deer_body(g,[(.292,.469,.064,.091),(.204,.464,.12,.139),(.074,.452,.127,.131),
                 (-.046,.468,.115,.111),(-.165,.471,.109,.139),(-.229,.494,.061,.084)],
              8,("pelt","pelt","belly"))
    g.skin([(0,.257,.53,.044),(0,.316,.52,.040),(0,.35,.484,.012)],5,"belly")
    g.joint="Neck"
    g.skin([(0,-.155,.470,.094),(0,-.216,.61,.077),(0,-.295,.728,.058)],6,"cheek")
    deer_body(g,[(-.249,.733,.046,.058),(-.300,.741,.074,.083),
                 (-.365,.728,.062,.066),(-.460,.690,.031,.034)],7,("coat","back","cheek"))
    g.spec((0,-.459,.707),(.033,.023,.026),"eye")
    for side in (-1,1):
        g.spec((side*.057,-.340,.756),(.017,.020,.013),"eye")
        # Folded petal ears frame antler beams but keep their own silhouette.
        pts=[(side*.046,-.280,.763),(side*.091,-.256,.776),(side*.164,-.208,.811),
             (side*.127,-.217,.846),(side*.070,-.253,.810),(side*.099,-.257,.809)]
        g.solid(pts,[(0,1,5),(1,2,5),(2,3,5),(3,4,5),(4,0,5),(0,4,3,2,1)],
                ["cheek","belly","belly","cheek","coat","back"])
        g.skin([(side*.044,-.286,.796,.024),(side*.070,-.232,.887,.021),
                (side*.120,-.158,.964,.013),(side*.142,-.101,1.009,.004)],4,"horn")
        g.skin([(side*.055,-.261,.844,.017),(side*.081,-.313,.906,.012),
                (side*.094,-.326,.943,.003)],4,"horn")
        g.skin([(side*.095,-.194,.931,.014),(side*.130,-.203,1.006,.004)],4,"horn")
        g.skin([(side*.124,-.148,.970,.011),(side*.166,-.126,.983,.003)],3,"horn")
        for front,y in ((True,-.147),(False,.196)):
            x=side*.078
            leg=("Fore" if front else "Hind")+("L" if side<0 else "R")
            knee=y+(.002 if front else -.048)
            hock=y+(.014 if front else .060)
            joints[leg]=((x,y,.438),"Back")
            joints[leg+"Shank"]=((x,knee,.25),leg)
            g.joint=leg
            g.skin([(x,y,.452,.053 if front else .065),(x,knee,.269,.034),
                    (x,knee,.240,.027)],5,"coat")
            g.joint=leg+"Shank"
            g.skin([(x,knee,.256,.030),(x,hock,.147,.022),
                    (x,y+.026,.045,.014)],4,"legs")
            g.horizontal_rings([(x,y+.012,0,.021,.036),(x,y+.015,.019,.024,.034),
                                (x,y+.024,.051,.016,.019)],5,"eye")
        g.joint="Neck"
    obj,offset=g.carve("Spotted stag")
    data=bpy.data.armatures.new("Stag joints")
    rig=bpy.data.objects.new("Stag gait",data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    for name,(pos,parent) in joints.items():
        bone=data.edit_bones.new(name)
        bone.head=Vector(pos)+offset
        bone.tail=bone.head+Vector((0,.04,0))
        if parent:
            bone.parent=data.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    obj.parent=rig
    obj.modifiers.new("Joint binding","ARMATURE").object=rig
    rig.animation_data_create()
    for clip, frames in [('idle',72),('walk',24)]:
        action=bpy.data.actions.new(clip)
        action.use_fake_user=True
        rig.animation_data.action=action
        for step in range(13):
            phase=tau*(step%12)/12
            frame=1+step*frames//12
            for name in joints:
                bone=rig.pose.bones[name]
                bone.rotation_mode='XYZ'
                if name=="Neck":
                    nod=(.084*sin(phase) if clip=='idle' else .067*sin(2*phase))
                    bone.rotation_euler=(nod,0,.11*sin(phase) if clip=='idle' else 0)
                elif name=="Back":
                    bone.location=(0,0,(.004 if clip=='idle' else .009)*(1-cos(phase*(1 if clip=='idle' else 2))))
                    bone.keyframe_insert('location',frame=frame)
                    continue
                elif clip=='walk':
                    limb=name.removesuffix("Shank")
                    phase_offset={"ForeL":0,"HindR":.33,"ForeR":pi,"HindL":pi+.33}[limb]
                    t=phase+phase_offset
                    curl=max(0,cos(t))
                    angle=.41*sin(t) if name==limb else (-.34 if limb.startswith("Fore") else -.48)*curl
                    bone.rotation_euler=(angle,0,0)
                else:
                    bone.rotation_euler=(0,0,0)
                bone.keyframe_insert('rotation_euler',frame=frame)
    rig.animation_data.action=None
    for bone in rig.pose.bones:
        bone.matrix_basis=Matrix.Identity(4)
    bpy.context.scene.frame_set(1)
    export_glb(str(out_path), rigid_parts=True, export_animation_mode='ACTIONS', export_vertex_color='ACTIVE')


if __name__ == "__main__":
    destination, only = generator_args()
    recipes = [("oak_tree",build_oak_tree),("palm_tree",build_palm_tree),
               ("deer",build_deer),("relic",build_relic)]
    for key, recipe in selected_assets(recipes, only):
        recipe(destination/(key+".glb"))
