"""Distinct equipment silhouettes for the horse regiments and frontier riders."""
from math import cos, pi, radians, sin, tau

from mathutils import Matrix, Vector

from task269_core_knight import CARRY
from task269_mangudai import set_dye
from task269_skirmisher import javelin, spear_skin
from task269_skirmisher_livery import chevrons
from unit_mesh import UnitMesh
from villagers.body import transfer_weights
from villagers.cloth_fit import panel_mesh
from villagers.mounted_workwear_tack import helmets, solid_parts
from villagers.steppe_infantry_kit import fitted_sabre
from villagers.textiles import make_atlas
from villagers.workwear_parts import surface_tree


def khanate_saddle_pad(horse, seat, dye, ivory):
    """Short felt beneath the saddle, with a woven chevron rather than a decal."""
    surface=surface_tree(horse)
    rows=[]
    # The stitching shares its edges with the facing so it cannot sink into
    # the cloth during the canter. The larger rear chevron clears the knee.
    stations=((0,.83),(.10,.65),(.20,.45),(.30,.65),(.40,.84),
              (.50,.71),(.60,.57),(.70,.43),(.80,.57),(.90,.71),(1,.84))
    for along,crest in stations:
        row=[]
        widths=(0,.24,crest-.102,crest+.102,.963,1.)
        for across in (*[-w for w in reversed(widths[1:])],*widths):
            y=seat.y-.102+.280*along+.009*abs(across)**2*(2*along-1)
            center=Vector((seat.x,y,seat.z-.145))
            angle=across*(.47*pi+.035*sin(pi*along))
            ray=Vector((sin(angle),0,cos(angle)))
            hit=surface.ray_cast(center+.40*ray,-ray,.55)[0]
            if hit is None:
                raise ValueError(f"Steppe knight pad misses the pony at {along}, {across}")
            ease=.013+.002*sin(3*pi*along)**2*abs(across)
            row.append(hit+ease*ray)
        rows.append(row)
    pad=panel_mesh("Khanate knight · short saddle felt and ivory chevron hem",rows)
    binding,_=make_atlas("Smoked saddle edging",("belt",))
    for mat in (dye,ivory,binding): pad.data.materials.append(mat)
    for face in pad.data.polygons:
        index=face.index%10
        if index in (2,7): face.material_index=1
        elif index in (0,9): face.material_index=2
        center=Vector((seat.x,face.center.y,seat.z-.145))
        if face.normal.dot(face.center-center)<0: face.flip()
    pad.data.update()
    transfer_weights(horse,pad)
    return pad


def source_lance(grip):
    points,faces,uv,mat=spear_skin()
    points=points.copy()
    points[:,:2]*=.79
    points[:,2]*=.72
    # Keep the authored point, socket and palm in place. The spear donor's
    # last 12 cm behind the saddle grip entered the horse at death and idle.
    # Only shorten its rear stock, preserving the end cap and its wood UVs.
    tail=points[:,2]<.248
    points[tail,2]=.248+(points[tail,2]-.248)*.50
    return javelin((points,faces,uv,mat),"Mounted ash and leaf iron",grip,CARRY,"Hand.R",.248)


def helmet(frames,west,heavy):
    kit=UnitMesh("Rider · helm and raised plume")
    if heavy or not west: helmets(kit,frames["Head"],west and heavy)
    head=kit.brush("Head")
    if not heavy:
        # Three narrow, swept vanes, not the large saddle-body of a winged rider.
        apex=frames["Head"] @ Vector((0,.043,1.789 if west else 1.895))
        for side in (-1,0,1):
            root=apex+Vector((.011*side,.006,0))
            vane=[root+Vector(q) for q in ((0,0,0),(.006*side+.005,.032,.049),
                  (.018*side+.006,.100+.018*side,.108-.011*abs(side)),(.014*side,.070,.043))]
            head.plate(vane,(.003,0,0),"fitting" if west else "linen")
    elif not west:
        # Lamellar brow, narrow nose bar and overlapping cheek guards, leaving
        # the steppe rider's felt cap and his face visible below the steel.
        origin=frames["Head"] @ Vector((0,.023,1.696))
        head.loft([(origin.x,origin.y,origin.z-.005,.051,.053),
                   (origin.x,origin.y,origin.z+.009,.050,.052)],"helmet",12,(False,False))
        for side in (-1,1):
            pts=[origin+Vector((side*x,y,z)) for x,y,z in
                 ((.038,-.031,.003),(.050,-.006,.004),(.045,.006,-.064),(.040,-.021,-.052))]
            head.plate(pts,(side*.002,0,0),"mail")
    return kit


def saddle_bags(kit,saddle,width,style):
    gear=kit.brush("Withers")
    for side in (-1,1):
        center=saddle+Vector((side*(width+.021),.134,-.060))
        if style=="nomad_horse_archer":
            # A long rolled felt bedroll, rope-bound across the croup.
            if side<0: continue
            a=saddle+Vector((-.118,.191,.004));b=a+Vector((.236,0,0))
            gear.rod(a,b,.039,.039,"felt",10)
            for t in (.16,.84):
                gear.rod(a.lerp(b,t-.025),a.lerp(b,t+.025),.041,.041,"belt",8,(False,False))
        else:
            x,y,z=center
            gear.loft([(x,y,z-.050,.026,.046),(x,y,z-.037,.035,.055),
                       (x,y,z+.019,.035,.053),(x,y,z+.027,.029,.048)],"hide",6)
            gear.loft([(x,y,z+.009,.037,.055),(x,y,z+.024,.038,.055),
                       (x,y,z+.029,.033,.050)],"belt",6,(False,True))


def steppe_buckler(grip,dye,ivory,scratch):
    kit=UnitMesh("Khanate · small convex saddle shield")
    sh=kit.brush("Hand.L")
    normal=Vector((.67,-.73,.075)).normalized()
    horizontal=Vector((0,0,1)).cross(normal).normalized()
    up=normal.cross(horizontal)
    c=grip+.031*normal+.012*up
    def p(x,z,d):return c+x*horizontal+z*up+d*normal
    rings=[[p(r*cos(t),r*sin(t),height) for t in (tau*j/14 for j in range(14))]
           for r,height in ((.083,0),(.086,.008),(.080,.012),(.036,.025),(.020,.027))]
    sh.sections(rings[:3],"fitting",(True,False))
    sh.sections(rings[2:],"Shield",(False,False))
    sh.sections([rings[-1],[p(.014*cos(t),.014*sin(t),.040) for t in (tau*j/14 for j in range(14))]],"steel",(False,True))
    pieces=solid_parts(kit,False,scratch)
    canvas=next(part for part in pieces if part.name.endswith(" · Shield"))
    set_dye(canvas,dye,canvas.data.polygons)
    # Embroider the upper half above the boss.
    def mark(x,z):
        a=.045*x;b=.043+.023*z
        radius=(a*a+b*b)**.5
        return p(a,b,.029-.23*max(0,radius-.037))
    pieces.append(chevrons("Bowmen's round shield · pale chevrons",mark,ivory,bone="Hand.L"))
    return pieces


def carbine(kit,palms,bind):
    right,left=palms["R"],palms["L"]
    axis=(left-right).normalized()
    vert=Vector((0,0,1))
    across=axis.cross(vert).normalized()
    vert=across.cross(axis)
    mid=(right+left)*.5
    bind["CarbineProp"]=(mid,"Chest")
    prop=kit.brush("CarbineProp")
    # A solid game prop: the broad walnut silhouette, black metal and two
    # bands are readable even when the moving rider is only a few pixels tall.
    distances=(-.091,-.029,.009,.118,.165)
    profile=((.019,.011),(.013,.010),(.016,.012),(.013,.010),(.009,.008))
    rings=[]
    for d,(h,w) in zip(distances,profile):
        origin=right+d*axis+vert*(min(0,d)*.22-.004)
        rings.append([origin+across*(a*w)+vert*(b*h) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))])
    prop.sections(rings,"hide")
    start=right+axis*.012+vert*.013;end=start+axis*.302
    prop.rod(start,end,.011,.008,"helmet",8)
    for d in (.07,.15):
        origin=right+axis*d+vert*.011
        prop.rod(origin,origin+.010*axis,.013,.013,"fitting",8,(False,False))


def sabre(palm_location):
    blade=fitted_sabre(Vector())
    blade.data.transform(Matrix.Translation(palm_location) @ Matrix.Rotation(radians(-19),4,"X")
                         @ Matrix.Rotation(radians(-9),4,"Y") @ Matrix.Scale(.58,4))
    return blade
