"""Tailored felt gers, crown rings, horsehair standards and the khan's ceremonial drum."""

import math
import sys
from pathlib import Path
from mathutils import Vector
import bpy
import imbuf
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, fence, palette, plot
from architectural_paint import apply_architectural_paint
from common_utils import add_socket, export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets


DYES = {
    "felt": "ecdfc5", "fleck": "dfcfae", "seam": "bda883", "saffron": "d8a344",
    "madder": "a84932", "wine": "783c35", "hide": "b87943", "indigo": "384b63",
    "bone": "efe2b6", "mahogany": "6d3828", "wool": "e9ca89",
}


def radial(x, y, angle, radius, z):
    return (x + radius*math.sin(angle), y - radius*math.cos(angle), z)


def cloth_surface(g, points, faces, dye):
    # These are open exterior panels; preserve their authored outward winding.
    offset=len(g.verts)
    g.verts.extend(Vector(p) for p in points)
    for face in faces:
        g.faces.append(tuple(offset+i for i in face))
        g.materials.append(dye)


def ribbon(g, x, y, lower, upper, color, count=24):
    """A continuous fabric band, including the sloped transition between layers."""
    r0, z0 = lower
    r1, z1 = upper
    loops = [[radial(x, y, i*math.tau/count, r, z) for i in range(count)]
             for r, z in ((r0,z0),(r1,z1))]
    # Open annular strip. Capping this mesh would fill the crown's smoke hole.
    base = len(g.verts)
    g.verts.extend(Vector(p) for loop in loops for p in loop)
    for i in range(count):
        j = (i+1) % count
        g.faces.append((base+i,base+j,base+count+j,base+count+i))
        g.materials.append(color)


def wool_tent(g, x, y, r, royal=False):
    z = .094
    n = 20 if royal else 16
    h = r * (.77 if royal else .88)
    # Narrow oval smoke opening at the apex of a stretched crown; gently concave wall skirt.
    cloth = [(1.00,.04),(.975,.19),(.953,.88),(.985,1.00),
             (.968,1.07),(.80,1.28),(.57,1.49),(.34,1.62),(.193,1.67)]
    def point(a, radius, height):
        return radial(x,y,a,r*radius,z+h*height)
    for k in range(n):
        # The front panels end either side of the carved door opening.
        left, right = (k-.5)*math.tau/n, (k+.5)*math.tau/n
        mid = (left+right)/2
        for level, ((r0,h0),(r1,h1)) in enumerate(zip(cloth,cloth[1:])):
            if k==0 and level<3:
                continue
            # The midline bulges out slightly where wool sits between tension ropes.
            rings = [[point(left,rr,hh),point(mid,rr+.008,hh+.004),point(right,rr,hh)]
                     for rr,hh in ((r0,h0),(r1,h1))]
            pts = rings[0]+rings[1]
            color = "felt"
            if level>=4 and k%5==1:
                color = "wool" if royal else "fleck"
            elif level==0:
                color = "seam"
            cloth_surface(g, pts, [(0,1,4,3),(1,2,5,4)], color)

    # Tension belt sits proud of the padded panels. The upper strip follows the rolled eave.
    ribbon(g,x,y,(r*.996,z+h*.60),(r*.992,z+h*.827),"team",n*2)
    ribbon(g,x,y,(r*1.001,z+h*.58),(r*.999,z+h*.626),"madder",n*2)
    ribbon(g,x,y,(r*.997,z+h*.811),(r*.996,z+h*.851),"madder",n*2)
    ribbon(g,x,y,(r*1.005,z+h*.995),(r*1.002,z+h*1.034),"saffron",n*2)
    for k in range(1,n):
        a = k*math.tau/n
        def fabric(da, level):
            return point(a+da,1.002,level)
        # Contrasting woven diamonds and border create a legible repeating motif at map scale.
        cloth_surface(g,[fabric(-.100,.717),fabric(0,.802),fabric(.100,.717),fabric(0,.632)],
                     [(3,2,1,0)],"bone")
        cloth_surface(g,[point(a-.053,1.006,.717),point(a,1.006,.766),
                         point(a+.053,1.006,.717),point(a,1.006,.670)],[(3,2,1,0)],"madder")
        if k%2==0:
            # Twin latched roof straps taper as they rise from the eave to the crown.
            path = [(.958,1.091),(.809,1.295),(.577,1.504),(.350,1.639),(.198,1.685)]
            for (ra,ha),(rb,hb) in zip(path,path[1:]):
                cloth_surface(g,[point(a-.017,ra,ha),point(a+.017,ra,ha),
                                 point(a+.017,rb,hb),point(a-.017,rb,hb)],[(0,1,2,3)],
                              "wine" if royal else "seam")
    # Crown is a genuinely open wooden ring with crossed roof poles and dark lining under it.
    ribbon(g,x,y,(r*.199,z+h*1.654),(r*.210,z+h*1.72),"wood",n)
    ribbon(g,x,y,(r*.210,z+h*1.72),(r*.155,z+h*1.73),"brass",n)
    g.pillar(x,y,z+h*1.58,r*.17,r*.17,h*.018,"dark",n)
    for a in (math.pi/4,3*math.pi/4):
        g.stick(point(a,.157,1.672),point(a+math.pi,.157,1.672),r*.030,"sap",n=4)
    if royal:
        # The upper roof is a second cover of overlapping, gold-edged felt petals.
        petal_count=14
        def cap(u):
            for (ra,ha),(rb,hb) in zip(cloth[4:],cloth[5:]):
                if rb <= u <= ra:
                    return hb+(ha-hb)*(u-rb)/(ra-rb)
            raise ValueError("Petal edge is outside the roof profile")
        for i in range(petal_count):
            a=math.tau*i/petal_count
            half=math.pi/petal_count
            for u in (.21,.42):
                inner=[point(a+t*half,u,cap(u)+.036) for t in (-1,0,1)]
                outer=[]
                for t in (-1,0,1):
                    v=.42 if u<.3 else (.63 if t else .73)
                    outer.append(point(a+t*half,v,cap(v)+.036))
                pts=inner+outer
                cloth_surface(g,pts,[(0,3,4,1),(1,4,5,2)],"wool" if i%4==0 else "felt")
                if u>.4:
                    # Only the exposed outer lip needs geometry for the bound edge.
                    inner_hem=[point(a+t*half,v-.016,cap(v-.016)+.040)
                               for t,v in ((-1,.63),(0,.73),(1,.63))]
                    for j in (0,1):
                        cloth_surface(g,[inner_hem[j],outer[j],outer[j+1],inner_hem[j+1]],
                                      [(0,1,2,3)],"brass")
        crown=z+h*1.72
        g.pillar(x,y,crown,r*.146,r*.092,h*.115,"indigo",16)
        g.pillar(x,y,crown+h*.106,r*.106,r*.041,h*.079,"brass",12)
        g.pillar(x,y,crown+h*.177,r*.047,r*.046,h*.057,"saffron",8)
        for sign in (-1,1):
            g.front([(x,crown+h*.23),(x+sign*r*.10,crown+h*.25),
                     (x+sign*r*.13,crown+h*.32),(x+sign*r*.105,crown+h*.406),
                     (x+sign*r*.078,crown+h*.313),(x,crown+h*.28)],
                    y-.018,.036,"brass")

    # A solid, stepped carved timber door jamb overlaps the open front wall sector.
    front = y-r*.984
    width = r*(.49 if royal else .53)
    door_height = h*.90
    g.bevel_box(x,front+.027,z,width,.10,door_height,"mahogany",bevel=.018)
    for side in (-1,1):
        g.bevel_box(x+side*width*.48,front-.030,z,width*.13,.10,door_height,"saffron",bevel=.015)
        g.bevel_box(x+side*width*.213,front-.032,z+.026,width*.39,.026,door_height*.83,"oak",bevel=.008)
        for t in (.27,.63):
            g.box(x+side*width*.213,front-.053,z+door_height*t,width*.33,.018,.029,"brass")
        for t in (.43,.75):
            cx=x+side*width*.215; cz=z+door_height*t
            for i in (-1,1):
                g.stick((cx,front-.056,cz-.059*r),(cx+i*.064*r,front-.056,cz),
                        r*.014,"wool")
                g.stick((cx+i*.064*r,front-.056,cz),(cx,front-.056,cz+.059*r),
                        r*.014,"wool")
    g.bevel_box(x,front-.042,z+door_height*.84,width*1.23,.16,door_height*.16,"madder",bevel=.025)
    g.front([(x-width*.59,z+door_height),(x,z+door_height+.15*r),(x+width*.59,z+door_height)],
            front-.10,.10,"team")
    if royal:
        # Two lacquered panels sit in real timber jambs and retain their gilt interlace in close-up.
        for side in (-1,1):
            cx=x+side*width*.214
            left,right=cx-width*.17,cx+width*.17
            bottom,top=z+door_height*.075,z+door_height*.81
            cloth_surface(g,[(left,front-.071,bottom),(right,front-.071,bottom),
                             (right,front-.071,top),(left,front-.071,top)],[(0,1,2,3)],"lacquer")


def ground_rug(g, x, y, w, d):
    z=.093
    g.box(x,y,z,w,d,.015,"wine")
    g.box(x,y,z+.016,w*.9,d*.85,.005,"wool")
    g.box(x,y,z+.021,w*.83,d*.77,.006,"madder")
    for step in (-1,0,1):
        cy=y+step*d*.234
        g.horizontal([(x-w*.22,cy),(x,cy-d*.105),(x+w*.22,cy),(x,cy+d*.105)],z+.028,.003,"indigo")
        g.horizontal([(x-w*.083,cy),(x,cy-d*.037),(x+w*.083,cy),(x,cy+d*.037)],z+.031,.002,"wool")
    for i in range(9):
        xx=x-w*.40+i*w*.10
        for side in (-1,1):
            yy=y+side*d*.518
            cloth_surface(g,[(xx-w*.014,yy-d*.023,z+.012),(xx+w*.014,yy-d*.023,z+.012),
                             (xx+w*.014,yy+d*.023,z+.012),(xx-w*.014,yy+d*.023,z+.012)],
                          [(0,1,2,3)],"bone")


def baggage_ger(g,x,y,r):
    """A lower supply shelter with a tied door flap, set behind the drum."""
    z=.092
    profile=[(r,z),(r*.99,z+r*.48),(r*.96,z+r*.91),
             (r*.70,z+r*1.18),(r*.40,z+r*1.36),(r*.17,z+r*1.42)]
    for (r0,z0),(r1,z1) in zip(profile,profile[1:]):
        ribbon(g,x,y,(r0,z0),(r1,z1),"fleck",14)
    ribbon(g,x,y,(r*1.004,z+r*.52),(r*.993,z+r*.62),"madder",14)
    ribbon(g,x,y,(r*.982,z+r*.90),(r*.95,z+r*.97),"saffron",14)
    g.pillar(x,y,z+r*1.392,r*.18,r*.15,.028,"wood",10)
    for side in (-1,1):
        for i in (0,1):
            t=side*(.35+i*1.30)
            for (ra,za),(rb,zb) in zip(profile[2:],profile[3:]):
                p=radial(x,y,t,ra+.007,za+.008); q=radial(x,y,t,rb+.007,zb+.008)
                g.stick(p,q,r*.024,"hide",n=4)
    front=y-r*.99
    g.front([(x-.15,z),(x+.15,z),(x+.129,z+r*.77),(x-.129,z+r*.77)],front-.003,.048,"wood")
    g.front([(x-.124,z+.025),(x+.125,z+.043),(x+.115,z+r*.72),(x-.116,z+r*.72)],
            front-.013,.014,"indigo")
    g.stick((x-.16,front-.011,z+r*.76),(x+.16,front-.011,z+r*.76),.048,"wool",n=6)


def felt_material(g, paints):
    """Packed seamless felt grain. Pigment and contact shadow remain in COLOR_0."""
    n=256
    y,x=np.indices((n,n),dtype=float)
    rng=np.random.default_rng(8305)
    grain=rng.normal(0,.018,(n,n))
    for kx,ky,amplitude in ((3,4,.025),(7,-5,.021),(11,8,.015),(21,43,.013),(89,13,.009)):
        grain+=amplitude*np.sin((x*kx+y*ky)*math.tau/n + rng.uniform(0,math.tau))
    flecks=np.clip(.91+grain,.68,1)
    rgba=np.ones((n,n,4),dtype=np.float32)
    rgba[:,:,:3]=flecks[:,:,None]
    tex=bpy.data.images.new("Fulled wool · natural fibres",width=n,height=n,alpha=False)
    tex.pixels.foreach_set(rgba.ravel())
    tex.pack()
    mat=make_pbr_material("MAT_FULLED_WOOL",(1,1,1,1),roughness=.97)
    tree=mat.node_tree
    image=tree.nodes.new("ShaderNodeTexImage")
    image.image=tex
    vertex=tree.nodes.new("ShaderNodeVertexColor")
    vertex.layer_name="Pigment"
    multiply=tree.nodes.new("ShaderNodeMixRGB")
    multiply.blend_type="MULTIPLY"
    multiply.inputs[0].default_value=1
    tree.links.new(image.outputs["Color"],multiply.inputs[1])
    tree.links.new(vertex.outputs["Color"],multiply.inputs[2])
    tree.links.new(multiply.outputs["Color"],tree.nodes["Principled BSDF"].inputs["Base Color"])
    for dye in ("felt","fleck","wool","seam"):
        paints[dye]=(mat,paints[dye][1])
    if "lacquer" in g.materials:
        # Rectify the gilt panel from our original civilisation plate into its own small texture.
        board=imbuf.load(str(Path(__file__).resolve().parents[1]/"concepts"/"civilizations.png"))
        with board.with_buffer() as view:
            artwork=np.asarray(view)[::-1,:,:3].copy()
        board.free()
        v,u=np.mgrid[0:160,0:64]/np.array([159,63])[:,None,None]
        a,b,c,d=map(np.array,[(533,503),(559,504),(559,421),(534,420)])
        xy=((1-v[:,:,None])*((1-u[:,:,None])*a+u[:,:,None]*b)
            +v[:,:,None]*((1-u[:,:,None])*d+u[:,:,None]*c))
        xx,yy=np.rint(xy).astype(int).transpose(2,0,1)
        pixels=np.ones((160,64,4),dtype=np.float32)
        pixels[:,:,:3]=artwork[yy,xx]/255
        inset=bpy.data.images.new("Khan's door · gilt interlace",width=64,height=160,alpha=False)
        inset.pixels.foreach_set(pixels.ravel())
        inset.pack()
        lacquer=make_pbr_material("MAT_CARVED_GILT_PORTAL",(1,1,1,1),roughness=.65,metallic=.12)
        tree=lacquer.node_tree
        sampler=tree.nodes.new("ShaderNodeTexImage")
        sampler.image=inset
        sampler.extension="EXTEND"
        tree.links.new(sampler.outputs["Color"],tree.nodes["Principled BSDF"].inputs["Base Color"])
        paints["lacquer"]=(lacquer,(1.,1.,1.,1.))
    obj=g.object("Felt court",paints,ao=True)
    uv=obj.data.uv_layers.new(name="Wool fibres")
    for face,dye in zip(obj.data.polygons,g.materials):
        if dye=="lacquer":
            for index,coord in zip(face.loop_indices,((0,0),(1,0),(1,1),(0,1))):
                uv.data[index].uv=coord
            continue
        normal=face.normal
        if abs(normal.z)>=max(abs(normal.x),abs(normal.y)):
            axes=(0,1)
        else:
            axes=(0,2) if abs(normal.y)>abs(normal.x) else (1,2)
        for li in face.loop_indices:
            co=obj.data.vertices[obj.data.loops[li].vertex_index].co
            uv.data[li].uv=(co[axes[0]]/.55,co[axes[1]]/.55)
    return obj


def standard(g,x,y,z,height):
    # Horsehair tug: branching horn crossbar, three tapered tails, central cutout spearhead.
    g.stick((x,y,z),(x,y,z+height),.060,"mahogany",.036,n=7)
    g.pillar(x,y,z+height-.10,.063,.053,.15,"brass",8)
    top=z+height
    for side in (-1,1):
        p=(x+side*.145,y,top-.105)
        end=(x+side*.225,y,top-.025)
        g.stick((x,y,top-.135),p,.056,"brass",.045,n=5)
        g.stick(p,end,.043,"bone",.009,n=5)
        xx=p[0]
        g.pillar(xx,y,top-.41,.013,.049,.235,"dark",7)
        g.pillar(xx,y,top-.26,.050,.043,.092,"felt",7)
        g.pillar(xx,y,top-.175,.034,.029,.052,"brass",7)
    g.front([(x,top+.20),(x+.069,top+.04),(x,top-.03),(x-.069,top+.04)],y-.023,.046,"brass")
    g.front([(x,top+.132),(x+.031,top+.043),(x,top+.006),(x-.031,top+.043)],y-.027,.008,"wine")
    # Swallowtail brocade under the crossbar follows two folds.
    p=[(x-.10,y,top-.18),(x+.008,y-.035,top-.19),(x+.105,y+.008,top-.20),
       (x+.10,y+.008,top-.55),(x+.008,y-.035,top-.48),(x-.10,y,top-.59)]
    for ids in ((0,1,4,5),(1,2,3,4)):
        cloth=[p[i] for i in ids]
        g.rings([cloth,[(a,b+.012,c) for a,b,c in cloth]],"team")


def festival_drum(g,x,y):
    # Vertical drum with a carved waisted shell and alternating diamond rawhide lacing.
    z=.31; r=.245; n=12
    for side in (-1,1):
        g.stick((x+side*.22,y-.20,.085),(x-side*.13,y-.17,.47),.059,"oak")
        g.stick((x+side*.22,y+.20,.085),(x-side*.13,y+.17,.47),.059,"oak")
    shell_start=len(g.verts)
    levels=[(.87,0),(1,.04),(1.04,.11),(.99,.26),(.96,.32)]
    g.rings([[radial(x,y,i*math.tau/n,r*rad,z+hh) for i in range(n)] for rad,hh in levels],"madder")
    g.pillar(x,y,z+.311,r*.97,r*.99,.025,"wool",n)
    for level in (.03,.27):
        ribbon(g,x,y,(r*1.025,z+level),(r*1.025,z+level+.026),"brass",n)
    for i in range(n):
        a=i*math.tau/n
        p=radial(x,y,a,r*1.035,z+.064)
        q=radial(x,y,a+math.pi/n,r*1.035,z+.268)
        g.stick(p,q,.018,"bone",n=4)
        g.stick(q,radial(x,y,a+math.tau/n,r*1.035,z+.064),.018,"bone",n=4)
    for ox,oy in [(-.065,-.05),(.062,.05)]:
        g.stick((x+ox-.13,y+oy-.03,z+.35),(x+ox+.14,y+oy+.04,z+.35),.023,"wood",n=5)
    # Turn the membrane toward the audience; the cradle stays planted on the ground.
    for p in g.verts[shell_start:]:
        dy,dz=p.y-y,p.z-.48
        p.y=y+.68*dy-.7332*dz
        p.z=.48+.7332*dy+.68*dz


def baggage(g,x,y,scale=1):
    h=.24*scale; w=.49*scale; d=.30*scale
    g.bevel_box(x,y,.09,w,d,h,"oak")
    g.bevel_box(x,y,.09+h,w*1.03,d*1.03,.064*scale,"madder")
    for s in (-1,1):
        g.box(x+s*w*.32,y,.096,.033*scale,d*1.055,h+.065*scale,"brass")
    g.bevel_box(x,y-d*.53,.09+h*.45,.077*scale,.023,.073*scale,"iron",bevel=.007)


def build(kind, directory):
    royal=kind=="town_center"
    reset_scene()
    g=Joinery()
    plot(g,4 if royal else 2)
    if royal:
        wool_tent(g,-.26,.36,1.10,True)
        # An entrance carpet, secondary ger, tilted drum and paired standards
        # make a court laid out for an assembly instead of an oversized family dwelling.
        baggage_ger(g,1.12,.69,.53)
        ground_rug(g,-.26,-1.19,.85,.97)
        for s in (-1,1):
            x=-.26+s*.326
            g.pillar(x,-.806,.105,.052,.042,.83,"madder",8)
            for level in (.14,.70,.84):
                g.pillar(x,-.806,level,.055,.055,.035,"brass",8)
            g.stick((x,-.81,.938),(-.26,-.81,1.094),.042,"brass",n=4)
        g.front([(-.60,.924),(.08,.924),(-.26,1.103)],-.803,.047,"madder")
        for x in (-1.49,.74):
            standard(g,x,-1.14,.092,1.46 if x<0 else 1.28)
        festival_drum(g,1.15,-.49)
        baggage(g,-1.41,.13)
        fence(g,(-1.58,.88),(-1.20,1.50),3,.29)
        fence(g,(.14,1.61),(.77,1.63),3,.28)
        add_socket("SOCKET_RALLY",(-.24,-1.65,.12))
        add_socket("SOCKET_FIRE_01",(-.26,.34,1.48))
        add_socket("SOCKET_MUZZLE",(-.30,-.57,1.10))
    else:
        wool_tent(g,-.055,.13,.651)
        ground_rug(g,-.055,-.653,.37,.31)
        baggage(g,.592,-.24,.81)
        for x,y in ((-.68,-.44),(.54,.60),(-.58,.61)):
            dx=x+.055; dy=y-.13
            g.stick((-.055+dx*.76,.13+dy*.76,.64),(x,y,.11),.014,"hide",n=4)
            g.stick((x,y,.084),(x+.012,y,.147),.036,"wood",n=4)
    name=kind+"_steppe_nomad_dark"
    obj=felt_material(g,palette(DYES))
    obj.name=name
    apply_architectural_paint(obj,g.materials)
    export_glb(str(directory/(name+".glb")),export_vertex_color="ACTIVE")


if __name__=="__main__":
    output, only = generator_args()
    output.mkdir(parents=True,exist_ok=True)
    for kind in selected_assets(("town_center","house"), only, key=lambda kind: kind+"_steppe_nomad_dark"):
        build(kind,output)
