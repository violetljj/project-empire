"""The overslung crank, leaf bellows and wheel race. No steam machinery."""
from math import cos, sin, tau

from furnace_yards_iron import barrel_x, billet, course, felloe


def _race(k):
    # Water remains open below the paddles. Both shore sills carry the
    # timbers of the bearing frames; the outside of the wheel stays readable.
    for side in (-1,1):
        x = .598+side*.277
        for i in range(5):
            course(k,x,-.739+i*.368,.03,.136,.367,.093+.018*cos(2*i+side),
                   ('stone','sill','quarry')[i%3],.011,.024)
    # The fall softens into the wheel pit; a small stream runs away
    # between projecting stones at the south end of the watercourse.
    def row(j):
        y = -.957+.157*j
        return [(.598+(i-2)*.109,
                 y+.018*sin(12*i+j) if j==0 else y,
                 .081-.038*(j==0)+.004*cos(5*i+2*j)) for i in range(5)]
    for j in range(12):
        a,b = row(j),row(j+1)
        for i in range(4):
            k.panel([a[i],a[i+1],b[i+1],b[i]],'pool')
    edge = row(0)
    for a,b in zip(edge,edge[1:]):
        k.panel([(a[0],a[1],.022),(b[0],b[1],.022),b,a],'stone')
    for i in range(7):
        x = .598+(-1)**i*(.197-.011*i)
        billet(k,x,-.893+.088*i,.033,.054,.061,.062,'sill' if i%3 else 'stone',2*i)
    # Weir at the head, a short chine of broken whitewater at the outlet.
    course(k,.598,.908,.058,.457,.076,.131,'sill',.007,.009)
    k.beam((.346,.852,.149),(.859,.852,.149),.081,.091,'oak',True)
    for i in range(4):
        x = .397+.1*i
        k.panel([(x,.768,.078),(x+.103,.768,.078),
                 (x+.103,.913,.192),(x,.913,.195)],'pool')
    for i in range(11):
        x = .592+.138*cos(4.3*i)
        y = -.852+.077*i
        t = .088+.012*sin(i*3.)
        k.panel([(x-.047,y,.078),(x-.011,y-.021,t),(x+.074,y+.011,.078),
                 (x+.016,y+.022,t+.005)],'mist' if i%3==2 else 'pool')


def _wheel(k):
    # Preserve the original shaft centre and .408 paddle circle across states.
    x,y,z,r = .598,.35,.466,.408
    def point(x0,a,r0,lead=0.):
        return x+x0,y+r0*cos(a)-lead*sin(a),z+r0*sin(a)+lead*cos(a)

    for side in (-1,1):
        q = side*.091
        felloe(k,x+q,y,z,.367,.052,.039,'oak','cut')
        for i in range(8):
            a = tau*i/8+.12
            k.beam(point(q,a,.047),point(q,a,.326,.008),.044,.042,'oak')
            if side>0:
                barrel_x(k,x+.113,*point(q,a,.339)[1:],.017,.016,'iron',6)
    for i in range(16):
        a = tau*i/16+.12
        # Water strikes a broad tangentially raked paddle just below the rim.
        blade = [point(-.127,a,s,t) for s,t in
                 ((.343,-.028),(r,-.005),(r,.021),(.343,-.006))]
        k.extrude(blade,(.254,0,0),'oak' if i%4 else 'cut')

    barrel_x(k,x,y,z,.093,.27,'cut')
    barrel_x(k,.564,y,z,.046,.793,'tar')
    for side in (-1,1):
        at = x+.277*side
        for q in (-1,1):
            k.beam((at,y+.208*q,.109),(at,y+.028*q,.459),.062,.066,'oak',True)
        k.beam((at,y-.169,.381),(at,y+.172,.381),.066,.068,'cut')
        barrel_x(k,at,y,z,.078,.116,'iron')
        barrel_x(k,at+side*.056,y,z,.062,.042,'sand',8)
        barrel_x(k,x+side*.127,y,z,.098,.029,'iron')
    barrel_x(k,.947,y,z,.039,.069,'oak',8)

    # The rod connects to the eccentric pin, not the centre of rotation.
    k.beam((.178,y,z),(.178,.299,.616),.074,.064,'iron',True)
    barrel_x(k,.193,.30,.616,.044,.098,'sand')
    k.beam((.226,.3,.616),(.237,-.282,.529),.042,.057,'oak',True)
    barrel_x(k,.237,-.282,.529,.042,.084,'iron')


def _bellows(k):
    # Leather gussets open toward the driving crank. One end remains
    # pinched shut, so the two boards actually meet at the hinge.
    outline = [(-.156,-.051),(.049,-.15),(.209,-.167),(.333,-.117),
               (.383,-.033),(.379,.056),(.323,.121),(.172,.156),
               (.035,.133),(-.149,.049)]
    def leaf(a,t):
        return [(.115+(x-.115)*a,-.413+v*a,.191+t*(.053+.482*(x+.16)))
                for x,v in outline]
    k.extrude(leaf(1.,-.12),(0,0,.047),'oak')
    low = leaf(.91,0.)
    for i in range(8):
        high = leaf(.993 if i%2==0 else .879,(i+1)/8)
        k.join(low,high,'soot' if i%2 else 'tar')
        low = high
    k.extrude(leaf(1.,1.),(0,0,.048),'oak')
    for x in (-.012,.273):
        height = .297+.482*(x+.16)
        k.beam((x,-.564,height),(x,-.267,height),.043,.046,'cut')
        for side in (-1,1):
            y = -.415+.115*side
            k.drum((x,y,height+.017),.016,.011,.018,6,'iron')
    for y in (-.524,-.312):
        k.beam((-.051,y,.138),(.339,y,.112),.062,.107,'tar')
        k.beam((.055,y,.036),(.081,y,.141),.076,.083,'oak')
    k.beam((.236,-.282,.531),(.277,-.307,.471),.037,.051,'iron')
    barrel_x(k,-.139,-.413,.22,.048,.105,'iron')
    k.beam((-.175,-.414,.216),(-.054,-.214,.232),.076,.077,'sand',True)
    k.beam((-.054,-.214,.232),(-.052,-.031,.247),.089,.089,'iron',True)


def drive(k):
    _race(k)
    _wheel(k)
    _bellows(k)
