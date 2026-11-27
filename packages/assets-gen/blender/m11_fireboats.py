"""Dragon-pennon galley and low, barrel-laden log raft from the M11 turnaround sheets."""

from math import cos, pi, sin, tau

from m11_shipyard import Hull, beam, box, mast, pennant, ring, rope, sheet


def ember_bowl(b, y, z, radius):
    # Cast bronze festival brazier with three painted tongues of ceramic flame.
    for i in range(3):
        a=tau*i/3
        beam(b,(radius*.72*cos(a),y+radius*.72*sin(a),z),
             (radius*.38*cos(a),y+radius*.38*sin(a),z+.07),.012,'iron')
    b.loft([(0,y,z+.06,radius*.43,radius*.43),(0,y,z+.09,radius*.79,radius*.79),
            (0,y,z+.14,radius,radius)],'iron',10)
    ring(b,0,y,z+.137,radius,.012,'bronze')
    for i in range(3):
        x=(i-1)*radius*.29
        h=(.074,.13,.089)[i]
        b.loft([(x,y,z+.136,.044,.036),(x-.009,y,z+.164,.035,.028),
                (x+.014,y+.014,z+.14+h*.71,.017,.014),
                (x+.006,y+.023,z+.14+h,.002,.002)],'amber' if i==1 else 'gilt',6)


def dragon(b):
    # Bent figurehead and overlapping cheek scales; the gilt jaws bracket a painted black mouth.
    b.loft([(0,-.908,.295,.082,.086),(0,-.968,.35,.087,.103),
            (0,-1.005,.44,.079,.086),(0,-.994,.54,.058,.070),
            (0,-.957,.63,.053,.068),(0,-.956,.71,.070,.082),
            (0,-.974,.75,.057,.064)],'bronze',10)
    b.loft([(0,-1.023,.660,.047,.094),(0,-1.047,.704,.065,.120),
            (0,-1.047,.751,.069,.124),(0,-1.009,.789,.054,.082),
            (0,-.983,.801,.028,.046)],'gilt',10)
    b.plate([(0,-1.172,.722),(0,-1.121,.697),(0,-1.074,.657),
             (0,-1.151,.674),(0,-1.183,.690)],(.076,0,0),'bronze')
    beam(b,(0,-1.14,.718),(0,-1.17,.719),.031,'tar',.028,8)
    for s in (-1,1):
        b.jewel((s*.058,-1.056,.758),(.017,.023,.018),'amber')
        beam(b,(s*.043,-1.04,.774),(s*.093,-.951,.818),.019,'gilt',.002)
        for i in range(4):
            yy=-.97+.014*i
            zz=.69-i*.067
            b.plate([(s*.047,yy-.04,zz+.045),(s*.049,yy+.022,zz+.045),
                     (s*.070,yy+.092,zz-.041),(s*.052,yy+.017,zz-.02)],(.011,0,0),'gilt')
        beam(b,(s*.038,-.97,.775),(s*.064,-.899,.86),.019,'bronze',.002,6)
    for i in range(4):
        y,z=-.936+i*.010,.759-i*.070
        b.plate([(0,y-.014,z+.037),(0,y+.081,z+.094),
                 (0,y+.046,z+.008),(0,y+.016,z-.025)],(.025,0,0),'gilt')


def dragon_canvas(mesh):
    b=mast(mesh,'Lateen',-.06,.255,1.24,.285)
    def cloth(u,v):
        return ((u-.4)*.30+.14*sin(pi*u)*sin(pi*v),-.68+1.15*u+v*(.17+.175*u),
                .445+.035*u+v*(.60+.31*u))
    for k in range(8):
        for j in range(4):
            sheet(b,[[cloth(u,v/4) for u in (k/8,(k+1)/8)] for v in (j,j+1)],'team')
    beam(b,cloth(-.025,1),cloth(1.045,1),.019,'honey',.012)
    for i in range(8):
        rope(b,cloth(i/8,.034),cloth((i+1)/8,.034),.007,tag='gilt')
    for u in (0,1):
        rope(b,cloth(u,.04),cloth(u,.99),.008,tag='gilt')
    for stay in (-.77,.72):
        rope(mesh.brush('Hull'),(0,-.06,1.26),(.028,stay,.37),.007,sag=.028)
    # A four-petalled cross set into the belly of the canvas.
    for outline in [[(.456,.53),(.49,.77),(.53,.76),(.519,.53),(.494,.43)],
                    [(.476,.55),(.30,.57),(.305,.62),(.492,.605),(.65,.637),(.65,.581)],
                    [(.465,.48),(.518,.48),(.538,.30),(.488,.33)]]:
        pts=[cloth(u,v) for u,v in outline]
        b.plate([(x+.016,y,z) for x,y,z in pts],(.005,0,0),'gilt')


def fire_ship(mesh):
    b=mesh.brush('Hull')
    hull=Hull(b,.277,.284,stern=.34,plated=True)
    dragon(b)
    dragon_canvas(mesh)
    for side in (-1,1):
        for i in range(12):
            y=-.82+i*.146
            x=side*hull.width(y)
            level=hull.sheer(y)
            b.jewel((x,y,level-.095),(.012,.018,.018),'gilt')
            if i%2==0:
                beam(b,(x,y,level-.02),(x,y,level+.073),.013,'bronze')
        for front,rear in ((-.61,-.26),(.22,.58)):
            pts=[]
            for k in range(7):
                t=k/6; y=front*(1-t)+rear*t
                pts.append((side*(hull.width(y)+.014),y,hull.sheer(y)+.034-.045*sin(pi*t)))
            sheet(b,[pts,[(x,y,z-.026-.027*sin(k*pi/6)) for k,(x,y,z) in enumerate(pts)]],'wine')
        joint='Oars port' if side<0 else 'Oars starboard'
        mesh.bone(joint,(side*.22,.04,.24),'Hull')
        oars=mesh.brush(joint)
        for i in range(6):
            y=-.56+i*.183
            beam(oars,(side*.201,y,.243),(side*.438,y+.095,.082),.010,'teak',.009)
            oars.plate([(side*.409,y+.064,.105),(side*.445,y+.128,.096),
                        (side*.516,y+.181,.016),(side*.509,y+.121,.014)],(0,.014,.008),'honey')
        for y in (.53,.83):
            beam(b,(side*.137,y,.314),(side*.137,y,.622),.016,'bronze')
        beam(b,(side*.152,.48,.62),(side*.152,.89,.62),.017,'gilt')
    for j in range(4):
        y=.48+j*.10
        for k in range(6):
            sheet(b,[[(-.17+u*.34/6,yy,.632+.052*sin(pi*u/6)) for u in (k,k+1)]
                     for yy in (y-.01,y+.092)],'wine')
    beam(b,(0,.69,.67),(0,.69,.84),.015,'gilt',.009)
    pennant(b,.69,.84,.223)
    ember_bowl(b,-.63,hull.floor(-.63),.095)


def cask(b,x,y,z,r,length):
    """Horizontal coopered barrel; bands and the inset oak ends catch light at both ends."""
    def section(t,s):
        return [(x+r*s*cos(a*tau/10),y+(t-.5)*length,z+r*s*sin(a*tau/10)) for a in range(10)]
    b.sections([section(t,s) for t,s in ((0,.81),(.14,.94),(.48,1),(.83,.95),(1,.81))],'strake')
    for t in (.13,.84):
        b.sections([section(t-.025,.952),section(t+.025,.961)],'iron',(False,False))
    for end in (0,1):
        rings=[section(end-.011 if not end else 1.011,.73),section(end,.75)]
        b.sections(rings,'teak')


def forked_standard(mesh):
    b=mast(mesh,'Standard',-.28,.185,.987,.35,.024)
    def pt(t,v):
        y=-.278+t*.589
        x=.068*sin(t*pi*2-.5)*t+.08*t
        return (x,y,.968-.054*t-.230*v)
    cols=[0,.22,.45,.69,1]
    for a,c in zip(cols[:-2],cols[1:-1]):
        sheet(b,[[pt(t,v) for t in (a,c)] for v in (0,1)],'team')
    for v,tail in ((0,.05),(1,.93)):
        b.plate([pt(.69,v),pt(1,tail),pt(.69,.53)],(.006,0,0),'team')
    for v in (.035,.95):
        for a,c in zip(cols,cols[1:]):
            rope(b,pt(a,v),pt(c,v),.006,tag='gilt')
    flame=[(.24,.79),(.17,.63),(.17,.49),(.24,.63),(.24,.28),
           (.32,.43),(.33,.20),(.43,.50),(.40,.68),(.35,.78)]
    pts=[pt(t,v) for t,v in flame]
    b.plate([(x+.013,y,z) for x,y,z in pts],(.008,0,0),'gilt')


def demolition_raft(mesh):
    b=mesh.brush('Hull')
    # End grain of six long timbers forms a recognisable round-bottomed silhouette.
    for i in range(6):
        x=(i-2.5)*.142
        length=1.86+.033*(i*7%5)
        beam(b,(x,-length/2,.075),(x,length/2,.075),.081,'wale' if i%2 else 'strake',.077,10)
        for sy in (-1,1):
            y=sy*(length/2+.006)
            beam(b,(x,y-sy*.008,.075),(x,y,.075),.063,'teak',.063,10)
            beam(b,(x,y,.075),(x,y+sy*.006,.075),.023,'honey',.022,8)
    for i in range(10):
        y=-.83+i*.179
        box(b,0,y,.164,.77,.160,.045,'teak' if i%3 else 'deck')
    for y in (-.78,-.27,.31,.77):
        for s in (-1,1):
            for k in (-1,0,1):
                yy=y+k*.014
                for a,c in [((s*.379,yy,.18),(s*.427,yy,.12)),
                            ((s*.427,yy,.12),(s*.422,yy,.048)),
                            ((s*.422,yy,.048),(s*.376,yy,.018))]:
                    beam(b,a,c,.009,'rope',sides=4)
    for x,y,r,l in ((-.145,-.036,.117,.42),(.135,.016,.128,.44),
                    (-.145,.42,.144,.40),(.153,.47,.138,.43),
                    (.001,.438,.117,.33)):
        z=.18+r+(.204 if abs(x)<.01 else 0)
        cask(b,x,y,z,r,l)
    for y in (.015,.42,.53):
        peak=.643 if y>.25 else .472
        for s in (-1,1):
            rope(b,(s*.38,y,.183),(s*.11,y+.019,peak-.02),.011,tag='rope')
        rope(b,(-.11,y+.019,peak-.02),(.11,y+.019,peak-.02),.011,tag='rope')
    forked_standard(mesh)
    ember_bowl(b,-.69,.195,.10)
