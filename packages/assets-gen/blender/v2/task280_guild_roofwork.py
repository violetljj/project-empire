"""Roofers' ironwork for the late-medieval guild: weathering, vents, bells and hoists."""

from math import cos, sin, tau
import bpy
from mathutils import Matrix

from mesh import beam, box, mesh, plain, profile_z
from task280_iron_materials import guild_surface

# Eleven of the thirty-three buildings that actually have a roof. The eight
# open lots / defences and the open-throated furnace are not roofs to repaint.
RUST = {"arsenal", "blacksmith", "dock", "guild_armory", "house_v3", "lumber_camp", "siege_workshop"}
COPPER = {"guild_hall", "market", "town_center_castle", "university"}


def covering(site, standard):
    if site.role in RUST:
        return guild_surface("rust_sheet", site.work)
    if site.role in COPPER:
        return guild_surface("verdigris", site.work)
    return standard


def hip_cap(name, x, y, z, width, depth, rise, surface):
    # Short ridge with four pitched faces; not a flat slab sitting over a vent.
    points = [(x+sx*width/2,y+sy*depth/2,z) for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
    points.extend(((x-width*.22,y,z+rise),(x+width*.22,y,z+rise)))
    return mesh(name, points, [(0,3,2,1),(0,1,5,4),(1,2,5),(2,3,4,5),(3,0,4)], surface)


def roof_light(a, x, y, z, width, depth, h, *, glazed=False):
    """Raised clerestory or cross-draught louvre, seated astride the ridge."""
    skin = plain("Leaded, unlit grey-green crown glass",(.32,.42,.43),.34,.17) if glazed else a.dark
    box("Flashed curb seated in the pitched roof",(x,y,z-depth*.20),
        (width*.98,depth*.98,depth*.58),a.iron,bevel=0)
    box("Leaded clerestory lights" if glazed else "Recessed continuous ridge vent",
        (x,y,z+h*.32),(width,depth,h*.96),skin,bevel=0)
    for sx in (-1,1):
        for sy in (-1,1):
            box("Corner mullion of roof lantern", (x+sx*width*.48,y+sy*depth*.47,z+h*.37),
                (max(.021,width*.064),max(.022,depth*.08),h*.93),a.iron,bevel=0)
    if glazed:
        box("Lead saddle bars across glazing",(x,y,z+h*.40),(width*1.019,depth*1.025,h*.065),
            a.iron,bevel=0)
        box("Mullion dividing the front and back lights",(x,y,z+h*.35),(width*.053,depth*1.035,h*.90),
            a.iron,bevel=0)
    else:
        for level in (.29,.58):
            box("Projecting weather louvre", (x,y,z+h*level),(width*1.075,depth*1.12,h*.10),a.wood,bevel=0)
    hip_cap("Folded hipped cap of roof light",x,y,z+h*.81,width*1.23,depth*1.43,h*.53,
            covering(a,a.sheet))


def market_pavilion(a,x,y,z,r):
    """Octagonal guild exchange, raised above the low trading aisles."""
    center=(x,y)
    profile_z("Timber drum seated on the arcade",[(r*.66,z-.14),(r*.69,z+.09),(r*.76,z+.14)],
              a.wood,center=center,sides=8,cap=True)
    for i in range(8):
        xx=x+r*.50*cos(tau*i/8)
        yy=y+r*.50*sin(tau*i/8)
        box("Post of open upper exchange",(xx,yy,z+.79),(.090,.090,1.37),a.oak,bevel=.004)
    glass=plain("Leaded, unlit grey-green crown glass",(.32,.42,.43),.34,.17)
    profile_z("High octagonal band of clerestory lights",[(r*.53,z+1.40),(r*.65,z+1.63)],
              glass,center=center,sides=8,cap=True)
    for level,lip in ((1.40,.55),(1.62,.67)):
        profile_z("Lead rail edging market clerestory",[(r*lip,z+level-.029),(r*lip,z+level+.025)],
                  a.iron,center=center,sides=8)
    profile_z("Wide overhanging pointed copper market canopy",[(r*1.38,z+1.62),
              (r*1.39,z+1.70),(r*.91,z+1.83),(r*.36,z+2.16),(.026,z+2.51)],
              covering(a,a.sheet),center=center,sides=8,cap=True)
    profile_z("Copper bead at the roof peak",[(.021,z+2.46),(.061,z+2.54),(.014,z+2.65)],
              a.brass,center=center,sides=8,cap=True)


def bell_frame(a,x,y,z,r):
    # Open below the bell; its flared mouth is in front of the rear frame.
    for sign in (-1,1):
        beam("Braced bell cheek",(x+sign*r*1.3,y,z-r*.36),(x+sign*r,y,z+r*2.64),
             r*.27,r*.38,a.wood,bevel=0)
    box("Bell yoke", (x,y,z+r*2.48),(r*2.5,r*.43,r*.41),a.iron,bevel=0)
    profile_z("Hanging cast bell",[(r,z+.23*r),(r*1.12,z+.37*r),(r*.75,z+.74*r),
              (r*.57,z+1.61*r),(r*.36,z+1.83*r),(r*.21,z+2.30*r)],
              a.brass,center=(x,y),sides=8,cap=True)
    hip_cap("Rain cap of bell cote",x,y,z+r*2.64,r*3.02,r*2.02,r*.71,covering(a,a.slate))


def pulley(a,x,y,z,r):
    """Two wood cheeks with an exposed iron sheave; positive Z points up."""
    n=10
    verts=[(x+r*cos(i*tau/n),y+half*r,z+r*sin(i*tau/n))
           for half in (-.24,.24) for i in range(n)]
    faces=[tuple(range(n)),tuple(range(n,2*n))]
    faces += [(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
    mesh("Iron sheave over the lifting yard",verts,faces,a.iron)
    for sign in (-1,1):
        beam("Oak cheek of the tackle",(x,y+sign*.32*r,z-r*1.25),(x,y+sign*.32*r,z+r*1.25),
             r*.52,r*.16,a.wood,bevel=0)


def loft_hoist(a,x,y,z,r):
    for sign in (-1,1):
        beam("Open loading dormer cheek", (x+sign*r*1.24,y,z-r*.57),(x+sign*r,y,z+r*1.63),
             r*.27,r*.30,a.wood,bevel=0)
    beam("Loading jib",(x,y+r,z+r*1.90),(x,y-r*2.25,z+r*1.63),r*.35,r*.36,a.oak,bevel=0)
    pulley(a,x,y-r*1.83,z+r*1.27,r*.65)
    hip_cap("Overhanging dormer roof",x,y,z+r*1.69,r*3.1,r*2.12,r*.65,covering(a,a.slate))


def cistern(a,x,y,z,r):
    # House the wheel's priming water in an upright oak tank on the roof saddle.
    profile_z("Raised coopered water cistern",[(r*.80,z-r*.24),(r,z+r*.10),
              (r*1.06,z+r*1.27),(r*1.09,z+r*1.37)],a.oak,center=(x,y),sides=10,cap=True)
    for level in (.29,1.15):
        profile_z("Hot-hooped collar of water tank",[(r*1.06,z+r*level),(r*1.08,z+r*(level+.15))],
                  a.iron,center=(x,y),sides=10)


def flue(a,x,y,z,r,height):
    # A real annular opening with a deep soot-black bore, not an orange cylinder.
    profile_z("Riveted round exhaust pipe",[(r*1.26,z-.021),(r,z+.053),(r,z+height*.80),
              (r*1.16,z+height*.85),(r*1.16,z+height)],a.iron,center=(x,y),sides=8)
    profile_z("Blackened inside of open stack",[(r*1.16,z+height),(r*.77,z+height+.001),
              (r*.72,z+height-.073),(0,z+height-.094)],a.soot,center=(x,y),sides=8)


def ridge(a,x,y,z,length,span,axis="x"):
    """Give only the primary covered wing its dedicated, readable silhouette."""
    if getattr(a,"primary_ridge_done",False):
        return
    a.primary_ridge_done=True
    before=set(bpy.context.scene.objects) if axis=="y" else ()
    role=a.role
    width=min(.82,length*.58)
    depth=min(.37,span*.44)
    if role in {"guild_hall","university"}:
        roof_light(a,x,y,z-.044,width,depth,.31,glazed=True)
    elif role in {"town_center_dark","town_center_feudal","town_center_castle","monastery","barracks"}:
        bell_frame(a,x,y,z-.032,min(.155,span*.15))
    elif role in {"guild_armory","arsenal","steam_foundry"}:
        roof_light(a,x,y,z-.035,width,depth,.26)
    elif role=="mill":
        cistern(a,x,y,z,min(.215,span*.27))
    elif role in {"granary","iron_rail_depot","lumber_camp"}:
        loft_hoist(a,x,y,z,min(.17,span*.21))
    elif role in {"house","house_tier1","house_tier3","house_v2","house_v3","stable","farm","treasury_vault"}:
        roof_light(a,x,y,z-.045,width* (.82 if role=="farm" else 1),depth,.18 if role.startswith("house") else .21)
    elif role in {"archery_range","castle","wonder"}:
        vane(a,x,y,z,min(.21,span*.21))
    if axis=="y":
        pivot=Matrix.Translation((x,y,0))
        rotation=pivot @ Matrix.Rotation(tau/4,4,"Z") @ pivot.inverted()
        for part in set(bpy.context.scene.objects)-before:
            part.data.transform(rotation)


def vane(a,x,y,z,r):
    profile_z("Pin of the wind pennant",[(r*.15,z-.02),(r*.13,z+r*1.90)],
              a.iron,center=(x,y),sides=6,cap=True)
    # A rigid cut-iron swallowtail on its axle; never a team-dyed banner.
    poly=[(0,.88),(1.81,.74),(1.31,1.19),(1.8,1.60),(0,1.67)]
    vertices=[(x+r*xx,y+dy*r,z+zz*r) for dy in (-.075,.075) for xx,zz in poly]
    faces=[tuple(range(5)),tuple(range(5,10))]
    faces += [(i,(i+1)%5,(i+1)%5+5,i+5) for i in range(5)]
    mesh("Freely swinging wrought iron vane",vertices,faces,a.iron)
