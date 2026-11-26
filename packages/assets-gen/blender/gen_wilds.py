"""Painted forest, ore and reliquary studies for the miniature landscape.

gen_nature_pack imports the revised spruce and gold seam. The CLI adds the
deciduous tree, palm, deer and relic to the same nature directory.
"""
from math import cos, sin, tau, pi
from pathlib import Path
import random
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, palette
from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from wilds_paint import add_sprays, apply_atlas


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
        self.brush_uv = {}
        self.species = None

    def solid(self, points, faces, mat):
        start = len(self.verts)
        super().solid(points, faces, mat)
        if self.joint:
            self.groups.setdefault(self.joint, []).extend(range(start, len(self.verts)))

    def spray(self,x,y,z,angle,length,width,droop):
        """Folded painted twigs fan directly from the crown into its silhouette."""
        forward=Vector((cos(angle),sin(angle),0))
        side=Vector((-sin(angle),cos(angle),0))
        base=Vector((x,y,z))
        points=[]
        for t,width_at_t in [(0,width*.67),(1,width*.88)]:
            axis=base+forward*length*t+Vector((0,0,.06*sin(pi*t)-droop*t))
            points.extend([axis-side*width_at_t/2-Vector((0,0,.018)),
                           axis+side*width_at_t/2+Vector((0,0,.048))])
        start=len(self.verts)
        self.solid(points,[(0,2,3,1)],"spray")
        for index,uv in enumerate([(0,0),(0,1),(1,0),(1,1)]):
            self.brush_uv[start+index]=uv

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
        if self.brush_uv:
            add_sprays(obj.data,bpy.data.materials["MAT_FOLIAGE_SPRAYS"], self.brush_uv, self.species)
        for joint, indices in self.groups.items():
            obj.vertex_groups.new(name=joint).add(indices, 1, 'REPLACE')
        return obj, offset


def root_flare(g, radius):
    for i in range(5):
        a = i*tau/5+.25
        c, s = cos(a), sin(a)
        length = radius*(1+.12*sin(2*a))
        p = [(0,0,.035),(c*length,s*length,.010),
             (c*.12-s*.047,s*.12+c*.047,.012),(c*.12+s*.048,s*.12-c*.048,.012),
             (c*.082,s*.082,.21),(c*.18,s*.18,.047)]
        g.solid(p, [(0,2,1,3),(0,4,2),(0,3,4),(2,4,5),(4,3,5),(1,2,5),(3,1,5)],
                ["bark_shade","bark","bark","lichen","bark_lit","lichen","lichen_gold"])


def forest_floor(g, cx, cy):
    for i, (dx,dy,r) in enumerate([(-.17,-.054,.104),(.12,-.114,.092),(.15,.076,.074),(-.18,.105,.067)]):
        g.horizontal_rings([(cx+dx,cy+dy,0,r,r*.67),(cx+dx,cy+dy,.045,r*1.1,r*.72),
                            (cx+dx+.012,cy+dy,.09 if i<2 else .07,r*.66,r*.48)],
                           5,["shale"]+["slate"]*5+["rock_lit"]*5+["lichen"])


def build_pine_tree(out_path):
    reset_scene()
    g = Landscape()
    # A crooked spine carries horizontally fanned old boughs and an off-centre crown.
    g.skin([(-.12,0,.025,.115),(-.10,-.02,.26,.095),(.015,-.025,.55,.083),
            (.052,.018,.84,.063),(.164,.027,1.12,.048),(.140,.030,1.34,.030),
            (.263,.038,1.52,.014)], 7, "bark")
    first_root=len(g.verts)
    root_flare(g,.31)
    for v in g.verts[first_root:]:
        v.x-=.12
    forest_floor(g,-.103,0)
    boughs=[((.00,-.02,.47),(-.42,-.02,.66),.23,.21),
            ((.01,-.02,.57),(.39,.19,.76),.22,.21),
            ((.03,0,.76),(-.26,-.27,.99),.22,.24),
            ((.055,.01,.82),(.42,-.02,1.00),.26,.18),
            ((.08,.012,.92),(-.15,.31,1.13),.23,.19),
            ((.13,.02,1.10),(-.27,-.04,1.32),.23,.21),
            ((.156,.03,1.17),(.38,.17,1.34),.21,.17),
            ((.15,.03,1.34),(.24,-.095,1.52),.25,.22)]
    rng=random.Random(993)
    g.species="pine"
    for idx,(start,end,w,d) in enumerate(boughs):
        x,y,z=end
        mid=(start[0]*.53+x*.47,start[1]*.50+y*.50,start[2]*.70+z*.30)
        g.skin([(*start,.04 if idx<5 else .025),(*mid,.030),(*end,.012)],4,"bark_lit")
        canopy_z=z+.077
        for j in range(1):
            a=idx*1.92+j*2.32
            xx=x+.092*cos(a)
            yy=y+.085*sin(a)
            lift=.040*j+.020*rng.random()
            reach=(.82+.18*rng.random())
            count=7
            rim=[]
            for k in range(count):
                t=tau*k/count+a
                r=(1.15 if k%2 else .84)*reach*.80
                rim.append((xx+w*r*cos(t),yy+d*r*sin(t),canopy_z+lift+.025*sin(t*2+.2)))
            low=(xx,yy,canopy_z+lift-.056)
            high=(xx+.034,yy-.022,canopy_z+lift+.103)
            faces=[(count,k,(k+1)%count) for k in range(count)]+[(count+1,(k+1)%count,k) for k in range(count)]
            colors=["spruce_deep"]*count+["spruce_light" if (k+j)%4==0 else "spruce_mid" for k in range(count)]
            g.solid(rim+[low,high],faces,colors)
        for j in range(2):
            a=idx*.79+j*2.85
            cx=x+w*.38*cos(a)
            cy=y+d*.38*sin(a)
            petal=[(cx+w*.45*cos(a+k*tau/6),cy+d*.50*sin(a+k*tau/6),
                    canopy_z+.046+.021*cos(k*1.5)) for k in range(6)]
            tip=(cx+.02,cy-.015,canopy_z+.142)
            base=(cx,cy,canopy_z+.014)
            g.solid(petal+[tip,base],[(i,(i+1)%6,6) for i in range(6)]+[(i,7,(i+1)%6) for i in range(6)],
                    ["spruce_light" if (j+i)%4==0 else "spruce_mid" for i in range(6)]+["spruce"]*6)
        for j in range(5):
            a=idx*.68+j*tau/5
            g.spray(x+.017*cos(a),y+.017*sin(a),canopy_z+.055*(j%2),a,
                    w*(.96+.26*rng.random()),.17+.065*rng.random(),.012+.03*rng.random())
    for v in g.verts:
        v.x=.88*(v.x+.19*(v.z/1.75-.45))
        v.y+=.14*(v.z/1.75-.45)
    g.carve("Wind-carved highland pine")
    export_glb(str(out_path), export_vertex_color='ACTIVE')


def crown(g, rng, x,y,z, w,d,h, color, n=6):
    """Interlocking scalloped pads with uneven rim breaks and an offset crest."""
    rim=[]
    cap=[]
    for i in range(n):
        a=i*tau/n+rng.uniform(-.12,.12)
        r=rng.uniform(.84,1.12)
        rim.append((x+w*r*cos(a),y+d*r*sin(a),z+h*rng.uniform(-.35,.09)))
        cap.append((x+w*r*.66*cos(a+.28),y+d*r*.66*sin(a+.28),z+h*rng.uniform(.36,.75)))
    bottom=(x,y,z-h*.63)
    top=(x+w*.14,y-d*.12,z+h*.96)
    inds=range(n)
    faces=[(2*n,i,(i+1)%n) for i in inds]
    faces += [(i,(i+1)%n,(i+1)%n+n,i+n) for i in inds]
    faces += [(2*n+1,n+(i+1)%n,n+i) for i in inds]
    g.solid(rim+cap+[bottom,top],faces,["oak_shade"]*n+[color]*n+[color]*n)


def build_oak_tree(out_path):
    reset_scene()
    g=Landscape()
    rng=random.Random(848)
    root_flare(g,.36)
    forest_floor(g,-.04,0)
    g.skin([(0,0,.02,.157),(-.105,-.01,.32,.125),(.055,.007,.60,.116),
            (.165,.030,.84,.100),(.08,.054,1.16,.056)], 6, "bark")
    for angle, reach, base, top in [(3.24,.46,.52,.95),(-1.03,.43,.68,1.13),
                                    (.76,.38,.71,1.19),(-2.05,.30,.86,1.34)]:
        c,s=cos(angle),sin(angle)
        g.skin([(.065,.004,base,.077),(c*reach*.6,s*reach*.6,base+.12,.058),
                (c*reach,s*reach,top,.024)], 5, "bark_lit")
    clusters=[(-.34,-.055,1.24,.36,.35,.27,"oak_green"),
              (.25,-.26,1.42,.39,.33,.35,"oak_sage"),
              (.34,.21,1.53,.35,.36,.32,"oak_green"),
              (-.17,.29,1.58,.39,.32,.35,"oak_sage"),
              (-.26,-.21,1.65,.33,.32,.31,"oak_lime"),
              (.045,.045,1.83,.38,.36,.31,"oak_lime")]
    g.species="oak"
    for cluster in clusters:
        x,y,z,w,d,h,color=cluster
        crown(g,rng,x,y,z-.22,w*.72,d*.72,h*.53,color)
        for j in range(2):
            a=(j+.26)*pi+rng.uniform(-.42,.42)
            xx=x+w*.47*cos(a)
            yy=y+d*.47*sin(a)
            crown(g,rng,xx,yy,z-.205+.032*j,w*.57,d*.55,h*.36,color,5)
        phase=rng.uniform(0,tau)
        for j in range(7):
            angle=phase+j*tau/7
            xx=x+w*.35*cos(angle)
            yy=y+d*.35*sin(angle)
            g.spray(xx,yy,z-.19+.042*(j%3),angle,w*.72,.212,.052)
    for v in g.verts:
        v.x*=.942
    g.carve("Old split-limbed oak")
    export_glb(str(out_path), export_vertex_color='ACTIVE')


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

def build_gold_mine(out_path):
    reset_scene()
    g=Landscape()
    rng=random.Random(5410)
    # A weathered gneiss rib with one dipping metal-bearing contact through each ledge.
    for x,y,w,d,h,turn in [(-.08,.12,.42,.29,.49,.3),(.22,.13,.27,.24,.35,.9),
                           (-.29,-.18,.23,.17,.22,1.0),(.18,-.21,.27,.18,.24,.32)]:
        count=6
        base=[(w*rng.uniform(.85,1.10)*cos(turn+i*tau/count),
               d*rng.uniform(.88,1.08)*sin(turn+i*tau/count)) for i in range(count)]
        rings=[]
        for t,scale in [(0,.82),(.27,1),(.39,.97),(.44,.978),(1,.61)]:
            rings.append([(x+px*scale+.11*t, y+py*scale, max(0,h*t+(px*.33-py*.23+.018*sin(12*py))*min(1,t*3)))
                          for px,py in base])
        bands=["shale","slate","ore","rock_lit"]
        g.buried_rings(rings,["shale"]+[name for name in bands for i in range(count)]+["rock_lit"])
    for x,y,z,rise,w,lean in [(-.16,-.035,.29,.31,.118,-.12),(-.028,-.02,.33,.35,.125,.105),
                             (.123,.028,.28,.27,.110,.13),(-.26,-.17,.14,.19,.073,-.10),
                             (.18,-.22,.14,.17,.079,-.035),(.30,.10,.23,.18,.091,.075)]:
        n=5
        phase=rng.uniform(0,tau)
        rings=[]
        for t,scale in [(0,.78),(.37,1.),(.74,.83),(1.,.30)]:
            rings.append([(x+lean*t+w*scale*cos(phase+i*tau/n),
                           y+.027*t+w*scale*sin(phase+i*tau/n),z+rise*t+.021*cos(phase+i*tau/n))
                          for i in range(n)])
        colors=["brass"]+["ore" if (i+j)%4 else "gold" for j in range(2) for i in range(n)]
        colors+=["electrum" if i%3 else "gilt" for i in range(n)]+["electrum"]
        g.buried_rings(rings,colors)
    for x,y,size in [(-.36,-.36,.062),(.40,-.19,.046),(.11,-.409,.046),(-.035,-.31,.041),(.105,-.24,.038)]:
        g.spec((x,y,.036),(size,size*.76,.035),"ore")
    g.carve("Electrum seam in weathered gneiss")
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
