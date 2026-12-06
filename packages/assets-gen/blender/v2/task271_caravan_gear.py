"""A civilian camel's striped bales, slung panniers, water jar and merchant sign."""
from math import cos, pi, sin, tau

from mathutils import Vector

from unit_mesh import UnitMesh
from villagers.mounted_workwear_tack import solid_parts
from villagers.workwear_parts import surface_tree


DYED = "Shield"  # shared kit builder's dye region; renamed before the rig is joined
IVORY = "hood"


def ring(center, rx, ry, z, n=16):
    """Rounded corners of a tightly bound oblong merchant's bale."""
    def rounded(v):
        return (1 if v >= 0 else -1) * abs(v)**.61
    x, y = center
    return [Vector((x + rx*rounded(cos(tau*i/n)), y + ry*rounded(sin(tau*i/n)), z))
            for i in range(n)]


def pannier(kit, side, y, bind):
    name = "PannierL" if side < 0 else "PannierR"
    x = .342 * side
    bind[name] = (Vector((side*.272, y, .935)), "Withers")
    cargo = kit.brush(name)
    # The hide base cups the load, while alternating wide loom bands and fine
    # selvedges belong to the bale cloth itself, not decals on hard armour.
    bands = [
        (.562, .069, .139, "hide"), (.591, .091, .168, "hide"),
        (.632, .095, .178, "steppe_binding"), (.649, .094, .180, IVORY),
        (.672, .094, .180, DYED), (.746, .092, .179, IVORY),
        (.774, .091, .178, DYED), (.835, .089, .176, IVORY),
        (.856, .086, .172, "steppe_binding"), (.864, .083, .167, "linen"),
        (.887, .069, .151, "linen"),
    ]
    stages = [ring((x,y), rx, ry, z) for z,rx,ry,_ in bands]
    for i in range(len(stages)-1):
        cargo.sections(stages[i:i+2], bands[i][3], (i==0, i==len(stages)-2))
    # Two leather straps are taut over the cloth, and leave the middle open to read.
    for station in (y-.110, y+.110):
        outer = x+.097*side
        bottom = Vector((outer,station,.626))
        top = Vector((x+.087*side,station,.85))
        ridge = Vector((x+.057*side,station,.902))
        inner = Vector((x-.064*side,station,.902))
        for a,b in ((bottom,top),(top,ridge),(ridge,inner)):
            cargo.rod(a,b,.0068,.0068,"belt",6)
        cargo.jewel((outer+.005*side,station,.654),(.009,.013,.010),"fitting")
    # Opposite sides carry different commodities. Short rope bindings follow
    # the roll as one load rather than sliding over its top on each step.
    if side < 0:
        for offset, h, radius, tag in ((-.028,.923,.038,IVORY),(.038,.919,.031,"tunic")):
            center = x+side*offset
            for lo,hi,style in ((-.153,-.080,tag),(-.080,-.069,"belt"),
                                (-.069,.074,tag),(.074,.085,"belt"),(.085,.151,tag)):
                cargo.rod((center,y+lo,h),(center,y+hi,h),radius,radius,style,10)
    else:
        vessel = [(0,.035),(.018,.048),(.073,.067),(.107,.065),(.142,.032),
                  (.162,.021),(.173,.031),(.185,.031)]
        levels = [(x, y-.062, .879+h, r, r) for h,r in vessel]
        cargo.loft(levels, "tunic", 12)
        cargo.loft([(x,y-.062,1.064,.024,.024),(x,y-.062,1.069,.022,.022)], "belt", 12)
        cargo.loft([(x,y+.072,.886,.043,.047),(x,y+.072,.940,.051,.052),
                    (x,y+.072,.968,.029,.033),(x,y+.072,.974,.035,.032)], "linen", 10)
    return name


def harness(kit, body, tree, y, bind):
    fixed = kit.brush("Withers")
    for station in (y-.105, y+.112):
        for side in (-1,1):
            # Each broad saddle sling sits on a real cross section of the hump.
            points=[]
            for i in range(8):
                a=.02+i*.21
                axis=Vector((side*sin(a),0,cos(a)))
                mid=Vector((0,station,.740))
                hit=tree.ray_cast(mid+.7*axis,-axis,1.0)[0]
                if hit is None:
                    raise ValueError(f"No pack sling contact at {station}, {a}")
                points.append(hit+.009*axis)
                if abs(points[-1].x)>.16 and points[-1].z<.945:
                    break
            points.append(Vector((side*.278,station,.898)))
            for start,end in zip(points,points[1:]):
                fixed.rod(start,end,.010,.010,"hide",7)
    for side in (-1,1):
        # The frame is visible above the bale: two bows and a longitudinal
        # rail support the suspension at the four strap stations.
        a=Vector((side*.269,y-.140,.907))
        b=Vector((side*.269,y+.146,.907))
        fixed.rod(a,b,.010,.011,"ash",7)

    head=kit.brush("CamelHead")
    muzzle=bind["Jaw"][0]+Vector((0,-.025,-.005))
    bands=[]
    for dy in (-.009,.009):
        row=[]
        for n in range(16):
            axis=Vector((cos(tau*n/16),0,sin(tau*n/16)))
            p=muzzle+Vector((0,dy,0))
            hit=tree.ray_cast(p+.16*axis,-axis,.36)[0]
            if hit is None:
                raise ValueError("Merchant head collar misses the source muzzle")
            row.append(hit+.003*axis)
        bands.append(row)
    head.sections(bands,"hide",(False,False))
    for i,ear in ((0,"EarR"),(8,"EarL")):
        a,b=bands[1][i],bind[ear][0]
        head.rod(a,b,.005,.006,"hide",6)
        head.jewel(a,(.007,.009,.009),"fitting")


def sign(kit, bind):
    base=Vector((-.045,.545,.920))
    top=Vector((-.052,.597,1.550))
    width=Vector((.70,.714,0))
    normal=Vector((.714,-.70,0))
    fixed=kit.brush("Withers")
    fixed.rod(base,top,.012,.009,"ash",9)
    socket=top+Vector((0,0,-.028))
    center=socket+.066*normal
    fixed.rod(socket,center,.010,.009,"ash",8)
    fixed.rod(center-.133*width,center+.133*width,.009,.009,"ash",8)
    for s in (-1,1):
        tie=center+.103*s*width
        fixed.rod(tie,tie+.014*normal+Vector((0,0,-.013)),.004,.004,"hide",6)
    for side in (-1,1):
        fixed.rod((side*.269,.425,.907),base+Vector((0,.010,.11)),.007,.006,"hide",6)
    fixed.jewel(top,(.016,.016,.021),"fitting")
    # A hanging square shop sign, not a military spear/triangular pennant.
    # Keep the sign in front of the spar; its top remains almost pinned when it sways.
    center+=.014*normal
    bind["MerchantSign"]=(center,"Withers")
    flag=kit.brush("MerchantSign")
    def cloth(u,v,depth=0):
        wave=.006*sin(pi*(u+1))*(.2+.8*v)
        notch=.022*max(0,1-abs(u)*2.1) if v==1 else 0
        return center+.124*u*width+(wave+depth)*normal+Vector((0,0,-.009-.262*v+notch))
    for side in (-1,1):
        for i in range(6):
            u0,u1=(i-3)/3,(i-2)/3
            for va,vb,tag in ((0,.08,"steppe_binding"),(.08,.85,DYED),(.85,.91,IVORY),(.91,1,DYED)):
                quad=[cloth(u,v,.004*side) for u,v in ((u0,va),(u1,va),(u1,vb),(u0,vb))]
                face=(0,1,2,3) if (quad[1]-quad[0]).cross(quad[2]-quad[0]).dot(normal)*side>0 else (3,2,1,0)
                start=len(kit.vertices)
                kit.vertices.extend(quad)
                kit.groups.setdefault("MerchantSign",[]).extend(range(start,start+4))
                kit.faces.append(tuple(start+j for j in face));kit.face_materials.append(tag)
        # Ivory crescent opens upwards, matching the approved oasis seal.
        # Both boundaries meet only at the horns, with a small lozenge below.
        def patch(coords):
            pts=[cloth(u,v,.0065*side) for u,v in coords]
            if (pts[1]-pts[0]).cross(pts[2]-pts[0]).dot(normal)*side<0:
                pts.reverse()
            k=len(kit.vertices)
            kit.vertices.extend(pts); kit.groups["MerchantSign"].extend(range(k,k+len(pts)))
            kit.faces.append(tuple(range(k,k+len(pts))));kit.face_materials.append(IVORY)
        for i in range(12):
            a,b=pi*i/12,pi*(i+1)/12
            c=lambda angle,h:(-.57*cos(angle),.28+h*sin(angle))
            poly=[c(a,.31),c(b,.31)]
            if i<11:poly.append(c(b,.165))
            if i>0:poly.append(c(a,.165))
            patch(poly)
        patch([(0,.63),(.118,.69),(0,.75),(-.118,.69)])


def packing(body,bind,dye,scratch):
    kit=UnitMesh("Oasis pack train")
    tree=surface_tree(body)
    for side in (-1,1):
        pannier(kit,side,.247,bind)
    harness(kit,body,tree,.247,bind)
    sign(kit,bind)
    parts=solid_parts(kit,False,scratch)
    for obj in parts:
        if obj.name.endswith(" · Shield"):
            obj.name="Oasis dyed merchant textiles"
            obj.data.materials[0]=dye
    return parts
