"""An awning over the caravan arcades, and the closed sluice of the aqueduct watch."""
from math import pi, sin, cos, tau
from desert_oasis_masons import wall
from joinery import BOTH, shift


def awning(k):
    """A single broad catenary with nine individually turned scallops."""
    for x in (-.784,-.265,.265,.784):
        k.rod((x,-.861,.049),(x,-.861,.734),.022,'oak',12,.017)
        k.rod((x,-.861,.695),(x,-.861,.783),.025,'bronze')
        k.beam((x,-.86,.475),(x,-.607,.756),.034,.03,'cut')
        k.drum((x,-.861,.037),.05,.045,.078,8,'sill')
    k.rod((-.818,-.861,.684),(.818,-.861,.684),.026,'oak')
    for i in range(9):
        mat='team' if i%2==0 else 'linen'
        def surface(t,v):
            width=(i+t)/9
            return (1.719*(width-.5),-.535-v*.392,
                    .829-.146*v-.024*sin(pi*v)-.024*sin(width*3*pi)**2+.009*sin(t*pi))
        def hem(t, drop):
            x,y,z=surface(t,1.)
            return x,y-drop*.01,z-drop*(.072+.061*sin(pi*t))
        for j in range(6):
            u=(j/6,(j+1)/6)
            for v0,v1 in [(0,.32),(.32,.64),(.64,.9),(.9,1.)]:
                k.sheet([surface(u[0],v0),surface(u[0],v1),surface(u[1],v1),surface(u[1],v0)],mat)
            for v0,v1 in ((0,.76),(.76,1.)):
                k.sheet([hem(u[0],v0),hem(u[0],v1),hem(u[1],v1),hem(u[1],v0)],mat if v0==0 else 'honey')
        k.cord([surface(0,t/5) for t in range(6)],.004,'gold',4)
    for x in (-.543,.543):
        k.lantern(x,-.807,.684,.274,.058)


def caravan_court(k):
    # Wing walls hold the gallery. The centre door is recessed behind its own arch.
    wall(k,0,.257,1.378,.974,.877,'sand')
    k.door(0,-.243,.062,.36,.566)
    for s in BOTH:
        for u in (.267,.796):
            x=s*u
            k.lathe((x,-.547,.031),(x,-.547,.536),[(0,.079),(.17,.074),(.24,.055),
               (.8,.044),(.88,.072),(.94,.08),(1,.075)],['sill','sand','plaster','gold','lime','sand'],12)
        for y in (-.22,.28,.68):
            k.box((s*.741,y,.316),(.132,.126,.568),'lime')
    for x in (-.529,0,.529):
        k.arch_stones(x,-.544,.499,.208,.063,.161,'lime','fossil',.224)
        k.arch_stones(x,-.629,.502,.201,.023,.027,'honey','gold',.217)
    for s in BOTH:
        start=len(k.verts)
        for x in (.023,.479):
            k.arch_stones(x*s,-.735,.518,.16,.067,.137,'sand','fossil',.191)
            k.arch_stones(x*s,-.816,.516,.15,.024,.018,'turquoise','gold',.178)
        shift(k,start,angle=s*pi*.5)
    k.box((0,.074,.774),(1.684,1.408,.149),'sand')
    k.box((0,.074,.846),(1.765,1.482,.055),'plaster')
    for i in range(4):
        start=len(k.verts)
        length,dist = (1.683,.716) if i%2==0 else (1.388,.838)
        k.box((0,-dist,.886),(length,.081,.072),'fossil')
        for j in range(9):
            x=(j-4)*length/9
            k.box((x,-dist,.951),(.096,.079,.094),'sand')
            k.box((x,-dist,.988),(.067,.077,.038),'plaster')
        shift(k,start,0,.074,i*pi*.5)
    x,y=-.37,.334
    k.drum((x,y,.858),.356,.328,.288,12,'lime')
    k.drum((x,y,1.068),.34,.35,.041,24,'turquoise')
    k.drum((x,y,1.11),.35,.325,.04,24,'gold')
    # Each fluted cap ends in a brass finial. Tilework follows each meridian.
    k.dome((x,y,1.147),.322,.316,36,'peacock',10)
    for i in range(12):
        a=i*pi/6
        points=[(x+.322*cos(j*pi/24)*cos(a),y+.322*cos(j*pi/24)*sin(a),1.151+.315*sin(j*pi/24))
                for j in range(12)]
        k.cord(points,.008,'turquoise' if i%3 else 'gold',6)
        k.beam((x+.317*cos(a),y+.317*sin(a),.884),
               (x+.316*cos(a),y+.316*sin(a),1.11),.021,.023,'fossil')
    k.lathe((x,y,1.446),(x,y,1.648),[(0,.066),(.21,.043),(.32,.025),(.49,.014),(.61,.041),
            (.74,.027),(1,.006)],['bronze','gold','bronze','gold','gold','bronze'],12)
    awning(k)
    k.flag(.026,.853,.835,.29,.404,'peak',angle=pi)
    for i in [-1,1]:
        start=len(k.verts)
        k.door(0,0,.054,.412,.418)
        k.arch_stones(0,-.029,.487,.193,.046,.055,'sand','fossil',.159)
        shift(k,start,i*.372,.752,pi)
    # Rooftop stacks: bolt ends and offset rope tie.
    for i in range(4):
        x=.128+i*.134
        k.rod((x,.152,.942),(x,.531,.942),.065,['reed','madder','team','linen'][i],14)
        k.rod((x,.147,.942),(x,.153,.942),.037,'oak',12)
        k.rod((x,.143,.942),(x,.149,.942),.023,'shade',12)
        k.rod((x,.221,.942),(x,.249,.942),.068,'honey',12)
        k.rod((x,.529,.942),(x,.536,.942),.041,'cut',12)
        k.rod((x,.535,.942),(x,.539,.942),.026,'shade',12)
    for a in range(3):
        k.pot(-.667+.137*a,-.594,.04,.078,.194+.062*sin(a),'unglazed')
        k.sack(.359+a*.146,-.674,.037,.077,.177+.021*a)
    for x,y,mat in ((.493,-.212,'slip'),(.263,-.241,'celadon'),(-.608,-.22,'potsherd')):
        k.pot(x,y,.874,.098,.164,mat)


def cistern_gate(k):
    # Short reservoir, not a gate command. Bronze bars close all lower openings.
    k.stone_step(0,0,.023,1.792,1.548,.092,'stone')
    k.box((0,0,.381),(1.556,.918,.536),'shade')
    k.box((0,0,.643),(1.624,1.36,.179),'brick')
    k.box((0,0,.752),(1.796,1.482,.082),'chalk')
    k.box((0,0,.792),(1.708,1.392,.028),'pool')
    for s in BOTH:
        start=len(k.verts)
        for i,x in enumerate([-.79,-.263,.263,.79]):
            k.box((x,-.58,.326),(.118,.217,.467),'stone')
            for z,h,mat in [(.144,.096,'sill'),(.241,.033,'brick'),(.445,.056,'fossil')]:
                k.box((x,-.58,z),(.157,.244,h),mat)
        for x in [-.525,0,.525]:
            k.arch_stones(x,-.609,.446,.196,.067,.199,'brick','chalk',.193)
            k.arch_stones(x,-.709,.446,.194,.016,.032,'lime','bronze',.186)
            for i in range(-3,4):
                mid=x+.048*i
                height=.444+.193*(1-(.048*i/.196)**2)**.5
                k.rod((mid,-.544,.103),(mid,-.544,height+.008),.011,'bronze',8)
            for z in (.218,.357):
                k.box((x,-.559,z),(.393,.034,.028),'iron')
            k.box((x,-.62,.142),(.421,.341,.048),'pool')
            for d in BOTH:
                k.box((x+d*.194,-.707,.148),(.032,.173,.081),'fossil')
            k.box((x,-.795,.137),(.396,.017,.064),'brick')
        for x in (-.712,.712):
            k.box((x,-.689,.707),(.361,.052,.057),'fossil')
        for z,mat in [(.781,'brick'),(.829,'chalk'),(.858,'brick')]:
            k.box((0,-.663,z),(1.737,.122,.045),mat)
        shift(k,start,angle=0 if s<0 else pi)
        # The side channel terminates in a bronze wheel with a visible spindle.
        start=len(k.verts)
        for u in (-.303,.303):
            k.arch_stones(u,-.812,.424,.228,.071,.118,'brick','lime',.212)
            for j in BOTH:
                k.box((u+j*.251,-.818,.29),(.091,.11,.356),'stone')
            k.loop(u,-.873,.36,.141,.141,.018,'bronze')
            for i in range(6):
                a=tau*i/6
                k.rod((u,-.872,.36),(u+.143*cos(a),-.873,.36+.143*sin(a)),.011,'oak',6)
            k.rod((u,-.915,.36),(u,-.759,.36),.028,'iron',10)
        k.box((0,-.821,.825),(1.167,.088,.094),'brick')
        for y in (-.57,.57):
            k.box((y,-.824,.828),(.176,.116,.107),'quarry')
        shift(k,start,angle=s*pi/2)
    # Offset sentry house sits on a solid raft; sluice surrounds it on three sides.
    x,y=-.408,.102
    k.box((x,y,.822),(.76,.708,.104),'stone')
    k.box((x,y,1.065),(.648,.578,.442),'porphyry')
    k.box((x,y,1.292),(.693,.643,.056),'chalk')
    for i in range(4):
        depth = .29 if not i%2 else .323
        start=len(k.verts)
        for j in (-.179,0,.179):
            k.box((j,-depth,1.038),(.109,.038,.212),'shade')
            k.arch_stones(j,-depth-.019,1.129,.054,.027,.043,'brick','fossil',.072,9)
            k.box((j,-depth-.016,.929),(.147,.047,.033),'quarry')
            for s in BOTH:
                k.box((j+s*.069,-depth-.017,1.026),(.023,.04,.192),'chalk')
        shift(k,start,x,y,i*pi/2)
    k.roof((x,y,1.331),.807,.745,.26,'terra','brick',hip=.289)
    for s in BOTH:
        # Curved imbrices over the seams, shortened to follow each hip.
        for i in range(-6,7):
            distance=.057*i
            t=max(0,(abs(distance)-.109)/.289)
            k.rod((x+distance,y+.371*s,1.337),
                  (x+distance,y+.371*t*s,1.596-.259*t),.016,'terra',9,.013)
        for i in range(1,6):
            v=i/6
            w=.112+.289*v
            k.rod((x-w,y+s*.371*v,1.6-.26*v),(x+w,y+s*.371*v,1.6-.26*v),.009,'brick',7)
    k.drum((x,y,1.604),.085,.057,.055,12,'bronze')
    k.dome((x,y,1.659),.051,.081,12,'gold',6)
    for s in BOTH:
        k.flag(.427,s*.766,.849,.257,.38,mark='peak',angle=0 if s<0 else pi)
    k.box((.258,.262,.823),(.519,.088,.069),'stone')
    for j in range(5):
        k.box((.247+.083*j,.27,.856),(.049,.074,.03),'chalk')
