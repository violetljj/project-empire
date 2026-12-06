"""Lacquered gauze hat, stitched tax register and rank streamers of the Xuanyao court."""
from math import cos, sin, tau
from mathutils import Vector

from villagers.aegis_infantry_gear import palm
from villagers.workwear_parts import surface_tree


def fabric_face(brush, points, faces, tag):
    """Preserve the facing of cloth or embroidery on an open curved surface."""
    mesh = brush.mesh
    offset = len(mesh.vertices)
    mesh.vertices.extend(points)
    mesh.groups.setdefault(brush.bone, []).extend(range(offset, offset+len(points)))
    for face in faces:
        mesh.faces.append(tuple(offset+i for i in face))
        mesh.face_materials.append(tag)


def gauze_hat(kit):
    head = kit.brush("Head",height=.055)
    # A black gauze cap gathered around two raised lobes, under a low foot.
    head.loft(((0,.025,1.656,.115,.131),(0,.026,1.679,.118,.135),
               (0,.032,1.707,.117,.137),(0,.040,1.752,.107,.129),
               (0,.051,1.788,.094,.107),(0,.055,1.807,.074,.085),
               (0,.055,1.811,.050,.068)), "silk_ink", 24, (False,True))
    head.loft(((0,.025,1.674,.120,.137),(0,.025,1.681,.121,.137),
               (0,.029,1.697,.120,.135)), "silk_shade", 24, (False,False))
    for sign in (-1,1):
        # The short lateral wings are lens-shaped, not the brim of a helmet.
        centers = ((.084,.082,1.706,.018,.017),(.141,.096,1.716,.029,.018),
                   (.209,.115,1.729,.024,.014),(.272,.140,1.742,.018,.011),
                   (.298,.155,1.748,.006,.006))
        loops=[]
        for x,y,z,d,h in centers:
            loops.append([(sign*x,y+d*cos(tau*i/8),z+sign*h*sin(tau*i/8)) for i in range(8)])
        head.sections(loops,"silk_ink")
        for a,b in zip(centers,centers[1:]):
            head.rod((sign*a[0],a[1]+.003,a[2]+a[4]),(sign*b[0],b[1]+.003,b[2]+b[4]),
                     .0035,.0028,"silk_shade",5,(False,False))
        head.rod((sign*.015,-.078,1.787),(sign*.085,-.021,1.771),.005,.006,"silk_shade",6)
    head.jewel((0,-.110,1.694),(.014,.008,.015),"fitting")


def register(kit):
    """Two covers, a folded paper block, silk stitch stations and handwritten ledger rules."""
    hand = kit.brush("Hand.L")
    grip = palm("L")
    up = Vector((0,.55,.835)).normalized()
    side = Vector((1,0,0))
    face = side.cross(up)
    center = grip-.059*side+.076*up+.008*face
    def point(x,y,z):
        return center+x*side+y*up+z*face
    def leaf(x0,x1,y0,y1,h,thick,tag):
        hand.plate([point(x0,y0,h),point(x1,y0,h),point(x1,y1,h),point(x0,y1,h)],
                   tuple(face*thick),tag)
    leaf(-.176,.062,-.080,.087,-.011,.009,"ledger")
    # A paper block with a separate printed face rather than sub-millimetre
    # sheets and strokes competing for depth. The narrow bound spine is visible.
    front=[point(x,y,.012) for x,y in ((-.172,-.076),(.059,-.076),(.059,.084),(-.172,.084))]
    layers=[p-face*.018 for p in front]+front
    hand.solid(layers,[(3,2,1,0),*[(i,(i+1)%4,4+(i+1)%4,4+i) for i in range(4)]],"paper")
    leaf(-.177,-.146,-.081,.088,.016,.007,"ledger")
    for y in (-.057,-.004,.053):
        hand.rod(point(-.174,y,.022),point(-.146,y+.002,.022),.0038,.0038,"cloud",5)
    return front


def printed_leaf(front, rig):
    import numpy as np
    from units_surface import atlas_surface
    from villagers.body import shell
    from villagers.textiles import assign_atlas, maps
    sheet, normal, orm=maps("paper",192)
    rgb=sheet[:,:,:3]
    # Vertical tax columns, three short horizontal ink entries, vermilion chop.
    # Draw directly into the rice-paper pigment, leaving the normal and fibre intact.
    for x in (45,94,142):
        rgb[28:163,x:x+2]*=.52
    for x,y in ((57,138),(57,119),(106,138),(106,105),(154,126)):
        rgb[y:y+4,x:x+14]*=.20
        rgb[y-7:y+4,x+5:x+8]*=.25
    rgb[34:51,150:168]*=np.array((.52,.23,.18))
    mat=atlas_surface("Brush entries on a bound tax register",[sheet,normal,orm],metal=False)
    obj=shell("Tax register · printed mulberry paper",front,[(0,1,2,3)],bone="Hand.L")
    obj.data.materials.append(mat)
    assign_atlas(obj,["page"],[((0,0),(1,0),(1,1),(0,1))],None,{"page":(0,0,1)})
    obj.parent=rig
    return obj


def streamers(garment):
    # Paired narrow pennons hang from the belt, physically sewn to a vented front panel.
    tree=surface_tree(garment)
    for sign in (-1,1):
        rows=[]
        for i,z in enumerate((1.011,.974,.910,.830,.741,.681)):
            t=i/5
            mid=sign*(.114+.024*t)
            for j in (-1,0,1):
                x=mid+j*(.028+.003*t)
                h=z+(.017*abs(j) if i==5 else .0)
                p=tree.ray_cast(Vector((x,-.50,h)),Vector((0,1,0)),1.0)[0]
                rows.append(Vector((x,p.y-.012,h)))
        yield rows


def hip_gear(kit):
    belt=kit.brush("Spine")
    q=Vector((-.177,-.059,.985))
    # A rounded wood seal case, with cord coil and a short silk tassel.
    belt.loft(((q.x,q.y,q.z-.091,.037,.028),(q.x,q.y,q.z-.085,.049,.036),
               (q.x,q.y,q.z-.018,.050,.037),(q.x,q.y,q.z-.008,.043,.032)),
              "seal_ink",12)
    belt.loft(((q.x,q.y,q.z-.028,.051,.038),(q.x,q.y,q.z-.020,.052,.038)),
              "fitting",12,(False,False))
    belt.rod(q+Vector((-.016,0,.031)),q+Vector((-.026,-.006,-.020)),.006,.005,"ochre_silk",6)
