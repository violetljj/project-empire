"""Seven-head abbey illuminator, with a layered cowl, travelling missal and gilt crozier."""
import sys
from math import cos, pi, sin, tau
from pathlib import Path

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_elite_infantry import perform
from gen_wave2_figures import adult_figure, export_adult, finish_adult
from generator_cli import generator_args, selected_assets
from hero_figures import OPEN, drape
from m15_humanoid_craft import bead, piping


def coat(m):
    chest=m.brush('Chest')
    rows=[(.071,.144,.100,.011),(.091,.142,.098,.011),(.17,.136,.090,.010),
          (.26,.123,.081,.009),(.36,.109,.073,.008),(.466,.095,.066,.006),
          (.533,.082,.056,.002),(.585,.084,.058,.003),(.663,.099,.065,.006),
          (.746,.112,.069,.005),(.779,.109,.060,.003),(.810,.064,.046,.002)]
    def point(row,a):
        z,w,d,fold=row
        pleat=fold*(cos(11*a+3*z)+.35*cos(6*a-z))
        return Vector(((w+pleat)*sin(a),.006-(d+pleat)*cos(a),z+.005*cos(4*a)*max(0,1-z/.40)))
    angles=[j*tau/40 for j in range(40)]
    chest.sections([[point(row,a) for a in angles] for row in rows],'habit',OPEN)
    for s in (-1,1):
        def panel(z,w,d):
            return [(s*x,-d+.004*(x/.065)**2,z) for x in (w-.017,w,w+.017)]
        stripe=[panel(z,w,d) for z,w,d in
                ((.776,.049,.066),(.726,.070,.059),(.640,.052,.063),(.541,.043,.058),
                 (.44,.048,.070),(.315,.050,.086),(.191,.054,.099),(.142,.055,.107))]
        drape(chest,stripe,'team')
        for j in (0,-1):
            piping(chest,[r[j] for r in stripe],.0018,'gold',5)
        for z,x,y in ((.689,.062,-.062),(.438,.047,-.071),(.272,.051,-.092),(.186,.054,-.102)):
            x*=s
            piping(chest,[(x,y-.001,z-.014),(x,y-.002,z+.014)],.0023,'gold',6)
            piping(chest,[(x-.010,y-.001,z+.003),(x+.010,y-.001,z+.003)],.0021,'gold',6)
        for j in range(7):
            x=s*(.039+.005*j)
            chest.rod((x,-.106,.14),(x,-.108,.121+.002*(j%3)),.0018,.0013,'gold',5)
    # Double twisted cincture, with a loose rope end and knotted tassel.
    for strand in (0,pi):
        line=[]
        for j in range(93):
            a=tau*j/92
            ripple=.0025*cos(14*a+strand)
            line.append(((.088+ripple)*sin(a),.006-(.065+ripple)*cos(a),.541+.0025*sin(14*a+strand)-.006*cos(a)))
        piping(chest,line,.003,'cord',6)
    for s in (-1,1):
        path=[(s*.006,-.067,.537),(s*.012,-.074,.514),(s*.009,-.078,.491),
              (s*.011,-.083,.451),(s*.009,-.085,.395+.013*s)]
        piping(chest,path,.0034,'cord',6)
        bead(chest,path[-1],(.005,.005,.008),'cord',8)
    # A closed book, recessed page block, metal bosses and a flexible belt strap.
    center=Vector((.100,-.028,.448))
    def rect(x,y,z,w,h,tag,th):
        chest.plate([center+Vector((x,y+u,z+v)) for u,v in ((-w,-h),(w,-h),(w,h),(-w,h))],(th,0,0),tag)
    rect(.010,0,0,.037,.045,'linen',.013)
    for x in (0,.020): rect(x,0,0,.040,.048,'darkleather',.005)
    for v in (-1,1):
        for u in (-1,1):
            bead(chest,center+Vector((.024,u*.031,v*.037)),(.002,.003,.003),'brass',8)
    piping(chest,[(.083,-.023,.548),(.101,-.024,.523),(.111,-.027,.493)],.005,'leather',6)


def cowl(m):
    chest=m.brush('Chest'); head=m.brush('Head')
    angles=[i*tau/48 for i in range(48)]
    chest.sections([[((w+.004*cos(9*a))*sin(a),.010-(d+.004*cos(9*a))*cos(a),
                      z+.010*cos(4*a)-.016*max(0,-cos(a))) for a in angles]
                    for z,w,d in ((.727,.153,.105),(.739,.154,.105),(.759,.138,.101),
                                  (.781,.122,.090),(.798,.094,.074),(.821,.078,.064),(.842,.063,.052))],'russet',OPEN)
    for s in (-1,1):
        # Wide bell sleeves conceal the gauntlet cut of the base mesh.
        b=m.brush('Fore.'+sides[s])
        elbow=m.bones['Fore.'+sides[s]][0]
        palm=GRIPS[sides[s]]
        axis=(palm-elbow).normalized()
        u=axis.cross(Vector((0,1,0))).normalized();v=axis.cross(u)
        circle=[j*tau/20 for j in range(20)]
        b.sections([[elbow.lerp(palm,t)+(w+.002*cos(6*a))*(u*cos(a)+v*sin(a)) for a in circle]
                    for t,w in ((-.05,.034),(.09,.038),(.32,.044),(.54,.046),(.79,.049),(.88,.049))],'habit',OPEN)
    # Elliptical rim is open to the face. Its shadow deepens at the temples.
    contour=[(-.030,.840),(-.047,.848),(-.059,.879),(-.062,.911),(-.057,.937),
             (-.042,.960),(-.018,.976),(0,.980),(.018,.976),(.042,.960),(.057,.937),
             (.062,.911),(.059,.879),(.047,.848),(.03,.840),(0,.833)]
    rim=[(x,-.066-.017*(z-.84)/.14,z) for x,z in contour]
    head.sections([[(x*.94,y+.004,.909+(z-.909)*.955) for x,y,z in rim],rim],'darkleather',OPEN)
    loops=[rim]
    for y,scale_x,scale_z,mid in ((-.051,1.16,1.10,.910),(-.024,1.19,1.12,.909),(.015,1.16,1.10,.905),
                                  (.056,1.02,.94,.902),(.081,.78,.74,.899),(.103,.38,.45,.890),
                                  (.115,.08,.12,.860)):
        loops.append([(x*scale_x,y+.002*cos(z*60),mid+(z-.91)*scale_z) for x,z in contour])
    head.sections(loops,'russet',(False,True))
    piping(head,[*rim,rim[0]],.0024,'habit',6)
    for j in range(9):
        x=(j-4)/4; y=-.063+.023*x*x
        head.loft([(x*.023,y+.007,.824+.020*abs(x),.002,.002),
                   (x*.029,y-.004,.844+.014*abs(x),.008,.009),(x*.040,y,.867+.012*x*x,.010,.009)],
                  'salt' if j%3 else 'beard',7)


def crozier(m):
    b=m.brush('Hand.R')
    grip=GRIPS['R']; x,y,_=grip
    def at(z): return Vector((x,y,z))
    b.rod(at(.036),at(.927),.008,.009,'brass',12)
    for z in (.045,.496,.559,.887,.913,.933):
        bead(b,at(z),(.012,.012,.008),'gold',9)
    # A tapered volute folds back on itself around the suspended blue reliquary.
    center=at(.979)+Vector((.035,0,0))
    path=[]
    for j in range(48):
        t=j/47
        a=pi+tau*t*1.04
        radius=.043*(1-.63*t)
        path.append(center+Vector((radius*cos(a),0,radius*sin(a))))
    piping(b,[at(.924),at(.947),path[0],*path[1:]],.0054,'gold',9)
    bead(b,center+Vector((.001,0,0)),(.009,.007,.012),'enamel',10)
    for sign in (-1,1):
        piping(b,[center+Vector((xoff*sign,0,z)) for xoff,z in ((0,-.025),(.014,-.010),(.010,.001),(0,.009))],.002,'gold',6)


sides={-1:'R',1:'L'}
GRIPS={'R':Vector((-.153,-.101,.534)), 'L':Vector((.157,-.040,.435))}


def build():
    dyes={'habit':('cloth',(.23,.126,.066)),'russet':('cloth',(.30,.090,.042)),
          'cord':('rope',(.67,.50,.28)),'enamel':('glazed_tile',(.021,.109,.206))}
    mesh,profiles=adult_figure('monk',GRIPS,dyes,'habit','habit','leather')
    coat(mesh); cowl(mesh); crozier(mesh)
    rig=finish_adult(mesh,profiles,GRIPS)
    perform(rig,'monk')
    return rig


if __name__=='__main__':
    destination,only=generator_args()
    for name in selected_assets(('monk',),only,key=str):
        build()
        export_adult(destination,name)
