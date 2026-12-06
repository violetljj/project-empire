"""Earthen building trades of the Crescent: battered walls, deep doors and shaded courts."""
from math import cos, pi, sin, tau

from building_fittings import banner, foundation
from mesh import beam, mesh, profile_z
from task271_desert_buildings import (
    CEDAR, CLAY, COPPER, EARTH, LIME, LINEN, ROPE, STONE, WOOD, plank, rod,
    sign, striped_shade, vessel, warm_lime,
)
from task263_eco import prism


def yard(fp, surface="terrain_desert_track"):
    return foundation("Compacted courtyard, worn to its grid verge", fp, .065, surface)


def wall(name, x, y, w, d, low, high, mat=EARTH, taper=.04):
    """Sun-dried adobe or dressed stone on a slightly battered footing."""
    verts = []
    for z, t in ((low, 0), (high, taper)):
        for dx, dy in ((-1,-1),(1,-1),(1,1),(-1,1)):
            verts.append((x+dx*(w/2-t), y+dy*(d/2-t), z))
    return mesh(name, verts, [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)], mat)


def cap(x,y,w,d,z,mat=LIME):
    plank("Overhanging lime-edged coping",(x,y,z),(w,d,.067),mat)


def door(x,y,z,w,h,mat=WOOD):
    """A recessed pointed door with an actual return and separate stone voussoirs."""
    shoulder = z+h*.66
    def curve(t):
        u = -1+2*t
        return (u*w*.5, shoulder + (1-abs(u)**1.55)**.70*h*.34)
    profile = [curve(i/8) for i in range(9)]
    prism("Recessed cedar door",[(w*-.5,z),*profile,(w*.5,z)],(x,y),(1,0),.055,mat)
    for (u,a),(v,b) in zip(profile,profile[1:]):
        prism("Pale cut-stone arch",[(u,a),(v,b),(v*1.16,b+.051),(u*1.16,a+.051)],
              (x,y-.039),(1,0),.089,STONE)
    for s in (-1,1):
        plank("Returned door jamb",(x+s*w*.541,y-.037,(z+shoulder)/2),(.083*w,.092,shoulder-z),STONE)
    plank("Shadow seam between leaves",(x,y-.031,z+h*.41),(.015,.014,h*.79),WOOD)
    plank("Bronze latch",(x+w*.086,y-.052,z+h*.42),(w*.14,.028,.029),COPPER)


def hall(x,y,w,d,h,entry=True,low=.068):
    wall("Coursed earthen walls",x,y,w,d,low,h)
    cap(x,y,w+.033,d+.034,h+.019)
    for px in (-.34,.02,.34):
        plank("Protruding dark roof joist",(x+px*w,y-d*.5+.031,h-.092),(.065,.167,.079),WOOD)
    if entry:
        door(x,y-d/2+.009,low,min(w*.47,.67),min(h*.77,1.13))


def vault(x,y,r,base,rise,work,*,sides=20):
    ivory = warm_lime(work)
    profile_z("Polygonal drum and lime cornice",[(r*.86,base),(r*.89,base+.082),(r,base+.115)],
              ivory,center=(x,y),sides=12,cap=True)
    rings=[(r*(.016+.984*cos(pi*i/14)),base+.112+rise*sin(pi*i/14)) for i in range(8)]
    profile_z("Fresh limewashed vault",rings,ivory,center=(x,y),sides=sides,cap=True)
    profile_z("Copper weather cap",[(.033,rings[-1][1]),(.037,rings[-1][1]+.041),(.010,rings[-1][1]+.093)],
              COPPER,center=(x,y),sides=8,cap=True)


def lattice(x,y,z,w,h):
    plank("Deep window reveal",(x,y,z),(w,.030,h),WOOD)
    for i in range(1,5):
        plank("Cedar lattice mullion",(x+w*(i/5-.5),y-.024,z),(.020,.025,h*.94),CEDAR)
    for v in (-.24,.22):
        plank("Lattice transom",(x,y-.025,z+h*v),(w*.98,.024,.022),CEDAR)
    plank("Carved window ledge",(x,y-.033,z-h*.51),(w+.07,.075,.049),STONE)


def shade(x,y,w,d,low,high,bands=5):
    for px in (x-w*.47,x+w*.47):
        for py,height in ((y-d/2,low),(y+d/2,high)):
            rod("Cedar awning post",(px,py,.066),(px,py,height+.026),.027,WOOD,7)
        beam("Side stay of awning",(px,y-d/2,low),(px,y+d/2,high),.040,.045,CEDAR,bevel=0)
    striped_shade(x-w*.5,x+w*.5,y-d*.5,y+d*.5,low,high,bands)


def pennant(work,x,y,z,size=.40,floor=None):
    banner("desert_oasis", work, (x,y,z), size,size*.84, floor=floor)


def steps(x,y,width,depth,top,count=4):
    for i in range(count):
        run=depth*(count-i)/count
        z=.067+(top-.067)*(i+1)/count
        plank("Worn flight of stone steps",(x,y+(depth-run)*.5,(z+.067)*.5),(width,run,z-.067),STONE)


def tower(x,y,w,d,height,mat=EARTH,*,crenels=True,low=.066):
    wall("Battered tower shaft",x,y,w,d,low,height-.31,mat,min(.10,w*.09))
    wall("Projecting defensive crown",x,y,w*.96,d*.96,height-.33,height-.15,STONE,-.020)
    cap(x,y,w+.025,d+.025,height-.134,mat)
    for sx in (-1,1):
        for sy in (-1,1):
            plank("Square-cut merlon" if crenels else "Parapet corner",
                  (x+sx*w*.36,y+sy*d*.36,height-.031),(w*.26,d*.26,.19 if crenels else .12),mat)
    plank("Deep mashrabiya slit",(x,y-d*.45+.001,height*.69),(.089,.044,.29),WOOD)


def drum(name,x,y,r,floor,h,mat=CLAY):
    return profile_z(name,[(r*.88,floor),(r,floor+.05),(r*.97,floor+h-.06),(r*.87,floor+h)],
                     mat,center=(x,y),sides=12,cap=True)


def load(x,y,z,kind="sack",r=.13):
    if kind=="jar":
        vessel(x,y,z,r,r*2.30)
    else:
        profile_z("Tied sack of grain",[(r*.73,z),(r,z+r*.36),(r*.93,z+r*1.03),
                  (r*.35,z+r*1.39),(r*.22,z+r*1.47),(r*.34,z+r*1.57)],"cloth_wool",
                  center=(x,y),sides=9,cap=True)


def windcatch(x,y,w,low,h):
    wall("Windcatcher shaft",x,y,w,w,low,h-.28,EARTH)
    for sx in (-1,1):
        for sy in (-1,1):
            plank("Windcatcher open post",(x+sx*w*.36,y+sy*w*.36,h-.14),(w*.23,w*.23,.30),EARTH)
    plank("Diagonal vent baffle",(x,y,h-.16),(.055,w*.64,.28),WOOD)
    cap(x,y,w+.079,w+.079,h+.027)


def wheel_x(x,y,z,r,mat=WOOD):
    points=[(x,y+r*cos(tau*i/18),z+r*sin(tau*i/18)) for i in range(19)]
    from mesh import tube
    tube("Hooped wooden wheel",points,r*.083,mat,sides=6)
    for i in range(5):
        a=pi*i/5
        rod("Mortised wheel spoke",(x,y-r*cos(a),z-r*sin(a)),(x,y+r*cos(a),z+r*sin(a)),r*.035,CEDAR,5)
    rod("Capped wheel hub",(x-.058,y,z),(x+.058,y,z),r*.13,CEDAR,8)
