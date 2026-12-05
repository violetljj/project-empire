"""Cloth, pottery and worn harness fittings on the Khanate's felt trade wagon."""
from math import cos, pi, sin, tau

from building_fittings import team_cloth
from mesh import box, mesh, plain, profile_z, tube
from steppe_nomad import FELT, PALE_WOOD, TIMBER


def face_out(obj,side):
    for face in obj.data.polygons:
        if face.normal.x*side<0:face.flip()


def roll(x, y, z, radius, length, wool, binding, cord):
    ends=(y-length/2,y+length/2)
    def ring(yy, r):
        return [(x+r*cos(tau*i/12),yy,z+r*sin(tau*i/12)) for i in range(12)]
    vertices=ring(ends[0],radius)+ring(ends[1],radius)
    faces=[tuple(range(12)),tuple(range(12,24))]
    faces.extend((i,(i+1)%12,(i+1)%12+12,i+12) for i in range(12))
    mesh("Rolled trade wool",vertices,faces,wool)
    for yy in (y-length*.31,y+length*.31):
        mesh("Woven belt round the rug",ring(yy-.021,radius+.003)+ring(yy+.021,radius+.003),
             [(i,(i+1)%12,(i+1)%12+12,12+i) for i in range(12)],binding)
    spiral=[]
    for j in range(13):
        angle=tau*1.43*j/12
        r=radius*(.12+.70*j/12)
        spiral.append((x+r*cos(angle),ends[0]-.004,z+r*sin(angle)))
    tube("Visible spiral of the carpet selvage",spiral,.009,cord,sides=3)


def goods():
    madder=plain("Wool dyed with madder",(.362,.087,.046),.88)
    flax=plain("Warm undyed flax",(.58,.426,.23),.93)
    cord=plain("Dark woven binding",(.15,.079,.043),.88)
    ochre=plain("Iron-rich glazed storage jar",(.41,.190,.063),.54)
    roll(.12,.69,.785,.136,.83,FELT,madder,cord)
    roll(.14,.73,1.018,.110,.78,madder,flax,cord)
    for x,y in ((-.28,.41),(.32,1.28)):
        profile_z("Tied pouch of trade goods",[(.084,.641),(.141,.693),(.164,.778),
                  (.129,.847),(.054,.870),(.041,.898),(.068,.928)],
                  flax,center=(x,y),sides=8,cap=True)
        profile_z("Twine about the gathered mouth",[(.050,.870),(.047,.885)],
                  cord,center=(x,y),sides=8)
    profile_z("Glazed merchant's oil jar",[(.082,.641),(.155,.704),(.177,.813),
              (.154,.886),(.080,.932),(.074,.966),(.085,.973),(.083,.989)],
              ochre,center=(-.29,1.05),sides=10,cap=True)
    box("Lid of the small cash chest",(.20,1.41,.779),(.43,.31,.08),PALE_WOOD,bevel=0)
    box("Larch cash chest",(.20,1.41,.703),(.412,.295,.128),TIMBER,bevel=0)
    for y in (.224,1.571):
        # Follow the eleven actual sewn bow sections of the TASK-250 felt hood.
        verts=[(.570*cos(j*pi/10),yy,1.114+.439*sin(j*pi/10))
               for yy in (y-.024,y+.024) for j in range(11)]
        band=mesh("Dyed binding over the felt canopy end",verts,
                  [(j,j+11,j+12,j+1) for j in range(10)],team_cloth())
        for f in band.data.polygons:
            if f.normal.x*f.center.x+f.normal.z*(f.center.z-1.11)<0:f.flip()
    for side in (-1,1):
        # Each cloth apron is inside the rim of its wheel, suspended from the rail.
        x=side*.529
        corners=[(x,.16,.810),(x,.54,.814),(x,1.10,.812),(x,1.62,.814),
                 (x,1.61,.601),(x,1.10,.573),(x,.54,.602),(x,.17,.621)]
        apron=mesh("Dyed cloth suspended from planked side",corners,
                   [(0,1,6,7),(1,2,5,6),(2,3,4,5)],team_cloth())
        face_out(apron,side)
        for y in (.38,.66,.94,1.22,1.50):
            # Leave a small blue field in each geometric embroidery motif.
            cx=x+side*.0025
            verts=[(cx,y+dy,.711+dz) for dy,dz in
                   ((-.060,0),(0,.066),(.060,0),(0,-.066),(-.035,0),(0,.038),(.035,0),(0,-.038))]
            motif=mesh("Wool lozenge embroidery",verts,
                       [(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],flax)
            face_out(motif,side)
        for y in (.20,.45,.70,.95,1.20,1.45,1.58):
            fringe=mesh("Woven fringe below the rail",[(x,y-.012,.622),(x,y+.012,.622),
                        (x+side*.008,y+.011,.565)],[(0,1,2)],flax)
            face_out(fringe,side)
