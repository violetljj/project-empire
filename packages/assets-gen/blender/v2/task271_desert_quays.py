"""Open berths, wharves and the gatehouse that guards the Crescent shore."""
from mesh import beam, mesh, profile_z, tube
from task271_desert_buildings import portal
from task271_desert_kit import (
    CEDAR, ROPE, STONE, WOOD, cap, hall, load, pennant, plank, rod, shade, tower, vault,
)


def quay(name,outline,h):
    n=len(outline)
    verts=[(x,y,z) for z in (0,h) for x,y in outline]
    faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    faces.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
    mesh(name,verts,faces,STONE)


def mooring(x,y,z):
    profile_z("Dark carven mooring bollard",[(.041,z),(.055,z+.025),(.040,z+.13),(.068,z+.16),(.068,z+.19)],
              WOOD,center=(x,y),sides=7,cap=True)


def landing(x,start,end,width,height):
    count=13
    stride=(end-start)/count
    for i in range(count):
        front=start+i*stride+(0 if i==0 else .003)
        back=start+(i+1)*stride-(0 if i==count-1 else .003)
        plank("Separate landing plank",(x,(back+front)*.5,height),(width,back-front,.061),CEDAR)
    for s in (-1,1):
        px=x+s*(width*.50-.07)
        plank("Longitudinal pier stringer",(px,(start+end)*.50,height-.074),(.081,end-start,.117),WOOD)
        for u in (.065,.48,.932):
            py=start+(end-start)*u
            rod("Round marine pile",(px,py,0),(px,py,height+.078),.057,WOOD,7)
    mooring(x+width*.29,start+.18,height+.032)


def dock(fp,work):
    w,d=fp[0]/2,fp[1]/2
    quay("Masonry edge of the merchant quay",
         [(-w,.24),(-.91,.105),(.46,.28),(w,.24),(w,d-.15),(w-.12,d),(-w+.10,d),(-w,d-.11)],.218)
    landing(-.69,-d,.26,.69,.237)
    landing(.86,-.95,.33,.42,.233)
    hall(-.39,.91,1.16,.68,1.01,low=.219)
    shade(.76,.83,.84,.62,.96,1.14)
    for i in range(3):
        load(.61+i*.177,.58,.224,"jar" if i==1 else "sack",.112)
    for x in (-1.04,-.45):
        rod("Cargo boom tripod",(x,.04,.275),(-.75,-.03,1.44),.045,WOOD)
    beam("Angular cargo crane jib",(-.75,-.03,1.42),(-.18,-.42,1.55),.062,.067,CEDAR,bevel=0)
    rod("Cargo hoist pennant line",(-.18,-.42,.57),(-.18,-.42,1.55),.010,ROPE,5)
    mooring(-1.22,.43,.22)


def harbor_fort(fp,work):
    w,d=fp[0]/2,fp[1]/2
    # Three genuinely separate quay pieces leave a water passage under the arch.
    quay("Rear port landing",[(-w,.64),(w,.64),(w,d-.06),(w-.09,d),(-w+.08,d),(-w,d-.09)],.23)
    for s in (-1,1):
        outline=[(s*.38,-d+.07),(s*.48,-d),(s*.91,-d),(s*w,-d+.18),(s*w,.73),(s*.38,.73)]
        quay("Pier at the harbor gate",outline,.25)
        tower(s*.66,-.13,.53,1.05,1.64,mat=STONE,low=.248)
        mooring(s*.66,-.82,.25)
    portal("Vault over the navigable harbor channel",(0,.07),(1,0),.75,.25,.92,.45,1.60,.33)
    cap(0,.07,.97,.42,1.63,STONE)
    hall(0,.73,1.04,.45,1.24,entry=False,low=.23)
    vault(-.15,.74,.19,1.27,.15,work,sides=14)
    # Lowered end chains are visible at the piers but do not close off the open channel.
    for s in (-1,1):
        tube("Hanging harbor chain",[(s*.43,-.47,1.25),(s*.39,-.48,.91),(s*.45,-.48,.68)],
             .015,"metal_iron",sides=6)
    pennant(work,.12,-.138,1.69,.27)
