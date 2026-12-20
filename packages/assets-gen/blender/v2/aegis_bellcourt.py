"""The two-vault council hall, designed for the bridge community at Hearthford.

X runs along the face of the bridge; the processional approach comes from -Y.
The undercroft and tower are open all the way through.
"""
from math import cos, sin, pi, tau

SIDES = (-1, 1)
BED = 1.155
BELL = (.858, -.559)


def vault(k, x, back, front):
    """Barrel vault, haunches, recessed soffit and two rings of cut voussoirs."""
    spring = .367

    def ring(a, r, y):
        return (x + r*cos(a), y, spring + r*sin(a))

    for j in range(12):
        a, b = pi*j/12, pi*(j+1)/12
        p, q = ring(a,.537,back), ring(b,.537,back)
        k.extrude([q,p,(p[0],back,1.074),(q[0],back,1.074)], (0,front-back,0), 'stone')
        for y in (front+.039, back+.068):
            r = .648 + (.033 if j in (5,6) else (.009 if j%3 == 0 else 0))
            k.extrude([ring(a+.005,r,y),ring(b-.005,r,y),
                       ring(b-.005,.503,y),ring(a+.005,.503,y)],(0,-.111,0),
                      'chalk' if j in (2,5,6,9) else 'stone')
    for y in (-.46,.53,1.22):
        for j in range(8):
            a,b = pi*j/8, pi*(j+1)/8
            k.extrude([ring(a,.563,y),ring(b,.563,y),ring(b,.494,y),ring(a,.494,y)],
                      (0,-.096,0),'tar' if y>.9 else 'oak')


def foundation(k):
    # Two real covered passages, split by a common central pier.
    front,back = -1.063,1.615
    for x in (-.688,.688):
        vault(k,x,back,front)
    for x in (-1.324,0,1.324):
        w = .198 if x else .302
        k.box((x,.276,.542),(w,2.678,1.084),'stone')
        for y in (front,back):
            k.box((x,y,.082),(w+.051,.181,.164),'stone')
            k.box((x,y,.262),(w-.012,.144,.188),'stone')
            k.box((x,y,.373),(w+.057,.18,.068),'chalk')
    # The deck bridges the stairheads and both arcades.
    k.box((0,.559,1.094),(3.683,2.326,.122),'stone')
    k.box((0,-.828,1.094),(2.831,.512,.122),'stone')
    for n in range(13):
        k.box(((n-6)*.217,-1.096,1.111),(.213,.148,.079),'stone' if n%4==2 else 'chalk')
    for s in SIDES:
        x=s*1.659
        for n in range(11):
            h=BED*(n+1)/11
            y=-1.899+.124*n
            k.box((x,y,h*.5),(.512,.126,h),'stone')
            k.box((x,y-.048,h-.019),(.515,.065,.044),'chalk')
        for offset in (-.253,.253):
            # Stair cheeks are filled wedges, with long limestone hoods.
            u=x+offset
            cheek=[(u-.051,-1.935,0),(u-.051,-.588,0),(u-.051,-.588,1.261),
                   (u-.051,-1.935,.281)]
            k.extrude(cheek,(.102,0,0),'stone')
            k.beam((u,-1.932,.289),(u,-.6,1.303),.135,.063,'chalk')
            for y,h in ((-1.903,.394),(-.649,1.417)):
                k.box((u,y,h*.5),(.14,.158,h),'stone')
                k.box((u,y,h),(.164,.183,.073),'chalk')
        # Sloping foundation buttresses beneath the long side windows.
        for y in (-.185,.62,1.421):
            k.beam((s*1.8,y,.064),(s*1.666,y,1.145),.267,.21,'stone')
            k.box((s*1.797,y,.109),(.283,.325,.218),'stone')
            k.box((s*1.67,y,1.021),(.232,.296,.083),'chalk')


def bell(k):
    x,y=BELL
    # Recessed mouth, wide lower lip, raised bands, crown and clapper.
    profile=[(.042,3.357),(.296,3.240),(.359,3.129),(.393,3.138),
             (.394,3.176),(.341,3.207),(.316,3.255),(.302,3.275),
             (.303,3.293),(.285,3.304),(.226,3.559),(.225,3.604),
             (.238,3.622),(.231,3.652),(.213,3.667),(.17,3.708),(.045,3.746)]
    def p(n,rz):
        r,z=rz
        a=tau*n/18
        return x+r*cos(a),y+r*sin(a),z
    for j,(a,b) in enumerate(zip(profile,profile[1:])):
        mat='shade' if j<2 else 'cut' if j in (6,10,13) else 'gold'
        for n in range(18):
            k.panel([p(n,a),p(n+1,a),p(n+1,b),p(n,b)],mat)
    k.box((x,y,3.237),(.059,.059,.352),'tar')
    k.beam((x,y,3.01),(x,y,3.119),.109,.11,'gold',True)
    k.box((x,y,3.813),(.108,.112,.205),'tar')
    k.box((x,y,3.774),(.154,.146,.061),'gold')
    k.box((x,y,3.923),(1.266,.174,.151),'oak')


def banner(k,x,y,h,w):
    k.beam((x-w*.75,y,h),(x+w*.75,y,h),.033,.039,'gold')
    k.beam((x,y,h),(x,y+.229,h+.135),.046,.047,'tar')
    def edge(i,z,fold):
        return x+w*(i/4-.5),y+.022*sin(3.74*i)+fold,z+.036*cos(i*2.91)
    for i in range(4):
        a,b=edge(i,h-.01,0),edge(i+1,h-.01,0)
        z=h-1.038
        v=lambda n:z+.175*(1-abs(n-2)/2)
        d,c=edge(i,v(i),-.049),edge(i+1,v(i+1),-.049)
        e,f=edge(i,v(i)-.064,-.051),edge(i+1,v(i+1)-.064,-.051)
        for points,mat in (([a,d,c,b],'team'),([d,e,f,c],'gold')):
            k.panel(points,mat)
            k.panel(points[::-1],mat)


def tower(k):
    x,y=BELL
    for s in SIDES:
        for t in SIDES:
            a,b=x+s*.491,y+t*.502
            # Raking legs braced hard at the throat below the bell.
            k.box((a,b,1.532),(.229,.244,.768),'stone')
            k.box((a,b,1.253),(.23,.292,.172),'chalk')
            k.box((a,b,1.927),(.247,.283,.141),'chalk')
            throat=(a-s*.04,b-t*.032,3.012)
            k.beam((a,b,1.931),throat,.151,.162,'oak',True)
            k.beam(throat,(a,b,4.137),.163,.159,'oak',True)
            k.beam((a+.093*s,b+.083*t,1.966),throat,.102,.089,'cut')
            k.box(throat,(.204,.203,.079),'tar')
            k.box((a,b,4.028),(.221,.223,.099),'tar')
            for start,end in [
                ((a-s*.035,b,3.47),(a-s*.402,b,4.012)),
                ((a,b-t*.041,3.51),(a,b-t*.362,4.012)),
                ((a,b,2.264),(a-s*.339,b,2.693)),
                ((a,b,2.201),(a,b-t*.327,2.702))]:
                k.beam(start,end,.093,.121,'oak')
            k.box((a,b+t*.116,4.028),(.047,.027,.054),'gold')
        for h in (2.71,4.094):
            k.box((x,y+s*.504,h),(1.29,.142,.131),'oak')
            k.box((x+s*.491,y,h),(.137,1.41,.123),'oak')
        k.box((x,y+s*.557,2.769),(1.287,.073,.033),'gold')
    bell(k)
    banner(k,1.303,-1.241,2.629,.242)
    banner(k,-.676,-1.192,2.617,.246)


def roof(k, center, half, depth, ridge, fall, sag, turn=False, notch=False):
    """Riven slate in eight gently broken courses. The eave is nearly
    level; only the ridge follows the shipwright's camber. A deep cut at
    the right front seats the tower without passing through its bell."""
    def point(u,v,z=0.):
        a,b=half*u,depth*v
        x,y=(-b,a) if turn else (a,b)
        h=ridge+sag*abs(u)**2.4*(1-.78*abs(v))-fall*(1-(1-abs(v))**1.49)
        return center[0]+x,center[1]+y,h+z

    count=8 if notch else 6
    # Keep the tower-facing edge at a fixed deck station.
    us=[-1+2*i/count for i in range(count+1)]
    if notch:
        us[5]=.135
    for i,(u,w) in enumerate(zip(us,us[1:])):
        k.beam(point(u,0),point(w,0),.108,.091,'clay',True)
        k.beam(point(u,0,.041),point(w,0,.041),.093,.026,'gold' if i%4 else 'jade')
        for s in SIDES:
            rows=8 if not turn else 6
            if notch and i>=5 and s<0:
                rows=5
            edge=rows/(6 if turn else 8)*s
            for j in range(rows):
                a,b=edge*j/rows, edge*(j+1)/rows
                near,far=(u,w) if s==1 else (w,u)
                tail=.022 if j%3 else .028
                one,two=point(near,a),point(far,a)
                three,four=point(far,b,tail),point(near,b,tail)
                k.panel([one,two,three,four],'slate')
                k.panel([four,three,point(far,b,-.008),point(near,b,-.008)],'tar')
                k.panel([point(far,a,-.041),point(near,a,-.041),
                         point(near,b,-.041),point(far,b,-.041)],'cut')
                # End-grain fascia on the vertical street gables.
                ends=[]
                if i==0:
                    ends.append(u)
                if i==count-1 or (notch and i==4 and s<0 and j>=5):
                    ends.append(w)
                for stop in ends:
                    k.beam(point(stop,a,-.027),point(stop,b,-.027),.066,.081,'oak')
            k.beam(point(u,edge,-.046),point(w,edge,-.046),.056,.061,'cut')
            if i%2==0 or not notch:
                k.beam(point(u,edge*.677,-.114),point(u,edge,-.086),.059,.061,'oak')


def hall(k):
    # Tall nave over the undercroft. A short warm band catches sun through
    # the slit under the high ridge, rather than a third full storey.
    k.box((0,1.029,1.921),(3.294,1.174,1.542),'plaster')
    for h in (1.244,2.539,2.703):
        k.box((0,1.031,h),(3.409,1.238,.092),'oak')
    for x in (-1.626,-.814,.014,.822,1.623):
        for y in (.423,1.641):
            k.box((x,y,1.91),(.103,.108,1.556),'oak')
    for y in (.408,1.642):
        for j in range(4):
            x=(j-1.5)*.816
            k.box((x,y,1.929),(.434,.067,.699),'shade')
            k.box((x,y,1.748),(.438,.079,.044),'cut')
            for i in (-1,0,1):
                k.box((x+i*.12,y,1.928),(.026,.078,.714),'cut')
            for s in SIDES:
                k.box((x,y,1.929+s*.363),(.519,.154,.059),'stone')
    for s in SIDES:
        x=1.648*s
        k.box((x,1.1,1.956),(.115,.468,.625),'shade')
        for n in (-1,0,1):
            k.box((x,1.1+n*.15,1.956),(.143,.043,.637),'cut')
        k.box((x,1.1,1.952),(.155,.482,.038),'cut')
        for t in SIDES:
            k.box((x,1.1,1.952+t*.33),(.191,.557,.069),'stone')
            k.beam((x,.802+t*.751,2.64),(x,.802,3.534),.109,.119,'oak')
        k.box((x,.802,3.151),(.091,.11,.922),'oak')
    for x in (-1.626,-.814,.014,.822,1.623):
        k.box((x,.802,3.203),(.106,.094,1.201),'oak')
        for side in SIDES:
            k.beam((x,.802,3.156),(x,.802+side*.51,2.702),.081,.091,'cut')
    roof(k,(-.019,.802),1.936,1.059,3.698,1.018,.204,notch=True)
    # A secondary roof shields the portico and frames the near arcade.
    roof(k,(-.844,-.39),1.063,.915,3.132,.469,.146)
    roof(k,BELL,.691,.827,4.864,.723,.218,turn=True)


def gallery(k):
    # The three bays have different rhythms but share spring lines.
    for x in (-1.686,-.657):
        k.box((x,-.93,1.894),(.138,.148,1.567),'oak')
        k.box((x,-.93,1.391),(.213,.208,.486),'stone')
        k.box((x,-.93,1.644),(.241,.236,.081),'chalk')
        k.box((x,-.93,2.565),(.25,.232,.109),'tar')
    k.box((-.71,-.93,2.596),(2.34,.176,.131),'oak')
    k.box((-.78,-1.019,2.623),(2.129,.033,.033),'cut')
    for x in (-1.16,-.137):
        for s in SIDES:
            k.beam((x+s*.486,-.927,2.056),(x+s*.329,-.927,2.373),.119,.099,'oak')
            k.beam((x+s*.329,-.927,2.373),(x+s*.091,-.927,2.572),.119,.098,'cut')
    for x in (-1.671,-.663,.147):
        k.box((x,-.29,2.641),(.108,1.79,.117),'oak')
        k.box((x,-.395,2.904),(.093,.102,.503),'oak')
    for x in (-1.658,1.663):
        k.beam((x,-.86,2.021),(x,-.421,2.555),.112,.119,'oak')
        k.beam((x,.381,2.107),(x,-.021,2.545),.113,.109,'oak')
    # Stone parapet, regularly pierced. The gaps open onto real shadow.
    k.box((-.014,-1.04,1.214),(2.881,.144,.128),'stone')
    k.box((-.014,-1.04,1.484),(2.891,.166,.068),'chalk')
    for n in range(14):
        x=(n-6.5)*.216
        k.box((x,-1.04,1.36),(.081,.117,.22),'stone')
        k.box((x,-1.04,1.442),(.13,.142,.047),'chalk')
    for x in (-1.709,1.713):
        k.box((x,.097,1.193),(.147,.994,.089),'stone')
        k.box((x,.097,1.482),(.156,.994,.062),'chalk')
        for i in range(5):
            k.box((x,-.329+i*.213,1.344),(.119,.098,.284),'stone')


def build(k):
    foundation(k)
    hall(k)
    gallery(k)
    tower(k)
    guild_cloth(k)


def guild_cloth(k):
    # A hand of dyed cloth and a narrow clean bolt over the parapet.
    # Pair each run with its return; it can be viewed from the arcade.
    for x,mat in ((-.228,'linen'),(-.018,'madder')):
        def profile(i):
            u=x+.049*i
            v=-1.152+.014*cos(i*3.57)
            z=1.142+.016*sin(i*2.53+x*6.)
            return [(u,-.938,1.533),(u,v,1.536),(u,v-.021,z+.078),(u,v-.024,z)]
        for i in range(4):
            a,b=profile(i),profile(i+1)
            for j in range(3):
                patch=[a[j],a[j+1],b[j+1],b[j]]
                dye=mat if j<2 else ('indigo' if mat=='linen' else 'gold')
                k.panel(patch,dye)
                k.panel(patch[::-1],dye)
