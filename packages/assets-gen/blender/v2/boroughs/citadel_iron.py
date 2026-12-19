"""Ironforge • the Capped Furnace.

Wide splayed batteries carry iron bonnets. A single flue above the riveted
plate roof of the guildhall makes for a very different silhouette from the
narrow chimney stacks of the workshops. Keep both walks and the apron open.
"""
from math import sin, cos, tau
from bastion_battery import Front, battery, teeth, stair
from citadel_crowns import ironwork, way
from keep_stone import courses, loopholes, oblong, roundel


def colours(k,at,w,h,axis=(1.,0.)):
    """A little folded hem and the guild wheel, embroidered flat on its field."""
    x,y,z=at
    f=Front((x-axis[0],y-axis[1]),(x+axis[0],y+axis[1]))
    f.bar(k,0.,-.059,z,w+.094,.152,.051,'cut')
    def point(t,v,d=0.):
        return f(w*t,.019+.079*v+d,z-v*h)
    k.panel([point(-.5,0.),point(-.5,.791),point(0.,.823),
             point(.5,.791),point(.5,0.)],'team')
    for s in (-1,1):
        for a,b,mat in ((.823,.872,'honey'),(.872,.978,'team')):
            k.panel([point(0.,a),point(0.,b),point(s*.5,b-.032),
                     point(s*.5,a-.032)][::s],mat)
    def tooth(i,r):
        a=i*tau/32
        return point(.256*r*cos(a),.438-.256*r*w/h*sin(a),.009)
    k.panel([tooth(i-.5,1. if i%4 in (0,1) else .696) for i in range(32)],'linen')
    k.panel([point(a,.438+b*w/h,.015)
             for a,b in [(-.07,.07),(.07,.07),(.07,-.07),(-.07,-.07)]],'team')


def seam(k,a,b,x,y,width):
    """Fold the plate over the corner. No need for a closed beam inside the roof."""
    u,v=a[0]-x,a[1]-y
    s=width/(u*u+v*v)**.5
    for hand in (-1,1):
        side=hand*s
        def offset(p,m):
            return (p[0]+m*s*u-side*v*(1-m),p[1]+m*s*v+side*u*(1-m),p[2])
        k.panel([offset(a,1),offset(a,0),offset(b,0),offset(b,1)][::hand],'iron')


def bonnet(k, ring, level, r):
    """Eight beaten iron panels. The rim is rolled, the crown vented."""
    courses(k, ring, [(level, r-.037, None), (level+.088, r, 'cut'),
                      (level+r*.897, r*.459, 'coal'),
                      (level+r*.979, r*.503, 'iron'),
                      (level+r*1.119, r*.35, 'shade'),
                      (level+r*1.174, r*.433, 'cut'),
                      (level+r*1.301, r*.048, 'iron')],bottom=True,top=True)
    centre=ring(0.,level)[0]
    for a,b in zip(ring(r-.017,level+.095),ring(r*.436,level+r*.899)):
        seam(k,a,b,*centre[:2],.031)


def bulwark(k, x, y, r, level, south):
    shell=roundel(x,y,8)
    courses(k,shell,[(.021,r,None),(.224,r-.031,'stone'),(.288,r-.04,'iron'),
                     (.798,r-.152,'brick'),(.919,r-.176,'iron'),
                     (level-.578,r-.312,'stone')])
    loopholes(k,shell,r-.312,level-.578,level-.144,1,.121,.247,'brick','sill')
    courses(k,shell,[(level-.144,r-.312,None),(level-.076,r-.226,'quarry'),
                      (level,r-.21,'iron')],top=True)
    bonnet(k,shell,level,r-.127)
    for a,b,c in zip(shell(r-.031,.224),shell(r-.312,level-.578),shell(r-.21,level)):
        seam(k,a,b,x,y,.052)
        seam(k,b,c,x,y,.056)
    if south:
        # The mounting arms project beyond the battered wall below.
        for s in (-1,1):
            k.beam((x+s*.174,y-r+.288,level-.326),
                   (x+s*.174,y-r+.146,level-.175),.061,.077,'iron')
        colours(k,(x,y-r+.139,level-.156),.563,.993)


def curtain(k,a,b,h,slots):
    # From outside to in: sloped stone foot, brick gallery, protected walkway.
    # The profile scales round its centre; the front follows a->b.
    f=Front(a,b)
    plan=[f(s*f.length*.5,d,0.)[:2] for s,d in ((-1,.213),(1,.213),(1,-.213),(-1,-.213))]
    cx,cy=f.x,f.y
    start=len(k.verts)
    edges=battery(k,[(x-cx,y-cy) for x,y in plan],
                  [(.029,1.09,None),(.193,1.09,'stone'),(.617,1.,'stone'),
                   (.696,1.,'iron'),(h-.121,1.,'brick'),
                   (h,1.012,'iron')],[0,0,0,0])
    edge=edges[0]
    n=slots*2
    edge.bar(k,0.,-.092,h+.081,edge.length,.189,.164,'brick')
    teeth(k,edge,h+.163,n,'brick',cap='sill',depth=.184,rise=.213)
    for i in range(slots):
        u=f.length*((i+.5)/slots-.5)
        for m,d,r in (('sill',.008,.221),('shade',.021,.153)):
            v=.699+r*.57
            k.panel([edge(u-r,d,.724),edge(u+r,d,.724)] +
                    [edge(u+r*cos(j*tau/8),d,v+r*sin(j*tau/8)) for j in range(5)],m)
    for i in range(1,slots):
        t=f.length*(i/slots-.5)
        edge.bar(k,t,.068,.193,.224,.293,.324,'stone')
        k.beam(edge(t,.106,.348),edge(t,.031,h-.1),.203,.176,'stone')
        edge.bar(k,t,.034,h-.153,.21,.21,.089,'iron')
    for j in range(start,len(k.verts)):
        x,y,z=k.verts[j]
        k.verts[j]=(cx+x,cy+y,z)


def gate(k):
    deck=ironwork(k,0.,-1.887,.049,.539,.782,.331,.179,.731,'brick','stone',raised=.378)
    way(k,0.,-2.478,1.089,1.467,boards=6)
    for s in (-1,1):
        x=s*.854
        k.box((x,-1.55,.779),(.327,.688,1.495),'brick')
        k.beam((x,-1.998,.048),(x,-1.849,1.492),.209,.201,'stone')
        for h in (.23,.873,1.368):
            k.box((x,-1.972+.118*h,h),(.248,.219,.099),'iron')
        k.beam((s*.519,-2.412,.106),(s*.654,-2.007,1.144),.032,.032,'iron')
        k.box((s*.662,-2.006,1.152),(.107,.082,.111),'iron')
    # Gatehouse with a shallow plated roof and a guild wheel in relief.
    k.box((0.,-1.532,deck+.051),(2.309,.936,.12),'iron')
    k.box((0.,-1.534,deck+.148),(2.222,.804,.085),'quarry')
    loft=oblong(0.,-1.527,.973,.319,.107)
    loopholes(k,loft,0.,deck+.183,deck+.581,[4,0,0,0,3,0,0,0],.14,.221,'brick')
    courses(k,loft,[(deck+.581,0.,None),(deck+.652,.079,'iron'),
                     (deck+.693,.091,'cut'),(deck+.721,.114,'iron'),
                     (deck+.968,-.188,'coal')],top=True)
    for j in range(-2,3):
        k.beam((j*.364,-1.974,deck+.733),(j*.291,-1.658,deck+.979),.031,.042,'iron')
    hub=Front((-.52,-2.039),(.52,-2.039))
    h=deck+.129
    def wheel(r,d):
        return [hub(r*cos(i*tau/10),d,h+r*sin(i*tau/10)) for i in range(10)]
    k.join(wheel(.209,-.086),wheel(.221,.014),'iron')
    k.join(wheel(.221,.014),wheel(.162,.036),'cut')
    k.join(wheel(.162,.036),wheel(.069,.061),'iron')
    k.panel(wheel(.069,.061),'gold')
    for i in range(8):
        a=i*tau/8
        k.panel([hub(u*cos(a)-v*sin(a),.059,h+u*sin(a)+v*cos(a)) for u,v in
                 ((.104,-.027),(.184,-.027),(.184,.027),(.104,.027))],'gold')
    # The portcullis winds on a drum suspended behind the arch. Its shaft
    # runs well into the jambs so the central opening is still unobstructed.
    for s in (-1,1):
        k.box((s*.624,-1.153,1.202),(.097,.121,.423),'oak')
        k.beam((s*.624,-1.207,.743),(s*.624,-1.085,1.039),.094,.084,'oak')
        k.box((s*.621,-1.091,1.124),(.164,.172,.218),'iron')
    k.beam((-.742,-1.099,1.124),(.742,-1.099,1.124),.133,.117,'tar',True)


def stack(k,x,y,z):
    """Brick throat and open flue with a toothed double lip. No boiler or pipework."""
    core=roundel(x,y,10)
    courses(k,core,[(z-.184,.619,None),(z+.061,.535,'brick'),
                    (z+.178,.477,'iron'),(z+.226,.441,'cut'),
                    (z+.283,.443,'iron'),(z+.861,.334,'brick'),
                    (z+.924,.356,'iron'),(z+1.024,.394,'brick'),
                    (z+1.069,.426,'iron'),(z+1.104,.425,'cut'),
                    (z+1.161,.422,'iron'),(z+1.162,.289,'sill'),
                    (z+.877,.268,'shade')],top=True)
    for i,(a,b) in enumerate(zip(core(.448,z+.236),core(.359,z+.914))):
        if i%2:
            k.beam(a,b,.058,.058,'iron')


def alarm(k,x,y):
    """A bronze warning bell between four posts at the stair-head."""
    shell=oblong(x,y,.273,.273,.099)
    courses(k,shell,[(.019,.116,None),(.374,.109,'stone'),(1.271,.036,'stone'),
                     (1.326,.044,'iron'),(1.416,.028,'cut'),
                     (2.163,.008,'brick'),(2.292,0.,'stone')])
    loopholes(k,shell,0.,2.292,3.387,[1,0,0,0,0,0,1,0],.112,.342,'brick')
    courses(k,shell,[(3.387,0.,None),(3.526,.073,'stone'),(3.623,.091,'iron'),
                     (3.663,.081,'cut'),(3.742,.068,'tar')],top=True)
    for s in (-1,1):
        for t in (-1,1):
            at=(x+s*.259,y+t*.259,3.71)
            k.beam(at,(at[0],at[1],4.312),.073,.073,'tar')
            k.beam((at[0],at[1],4.014),(x+s*.102,at[1],4.216),.048,.043,'oak')
    k.box((x,y,4.242),(.696,.692,.092),'oak')
    k.roof((x,y,4.286),.817,.818,.263,'coal','iron',hip=.386)
    k.drum((x,y,4.556),.07,.011,.102,7,'cut')
    bell=roundel(x,y,7)
    courses(k,bell,[(3.863,.04,None),(3.771,.191,'iron'),(3.788,.205,'gold'),
                    (3.827,.157,'cut'),(3.864,.127,'gold'),(4.021,.104,'cut'),
                    (4.079,.02,'gold')])
    k.drum((x,y,3.768),.047,.035,.139,7,'iron')
    k.beam((x,y,4.061),(x,y,4.238),.047,.054,'iron')


def guildhall(k):
    x,y=.121,.663
    shell=oblong(x,y,1.108,1.008,.363)
    courses(k,shell,[(.023,.184,None),(.208,.173,'stone'),(.331,.133,'quarry'),
                     (1.033,0.,'stone'),(1.172,0.,'iron')])
    loopholes(k,shell,0.,1.172,2.083,[3,0,2,0,3,0,2,0],.164,.387,'brick')
    courses(k,shell,[(2.083,0.,None),(2.114,.067,'iron'),(2.182,.071,'cut'),
                     (2.264,.135,'iron'),(2.344,.135,'brick'),
                     (2.681,-.098,'coal'),(2.704,-.14,'iron')],top=True)
    for a,b in zip(shell(.135,2.318),shell(-.098,2.708)):
        seam(k,a,b,x,y,.055)
    for a,b in zip(shell(.157,.197),shell(.001,2.136)):
        seam(k,a,b,x,y,.094)
    front=y-1.008
    k.door(x,front-.132,.238,.743,.817)
    stair(k,Front((x-.4,front-.132),(x+.4,front-.132)),.037,0.,.574,0.,.781,.193,
          4,'stone','iron')
    top=oblong(x,y,.944,.848,.257)
    loopholes(k,top,0.,2.691,3.483,[4,1,3,1,4,1,3,1],.147,.387,'brick','sill')
    courses(k,top,[(3.483,0.,None),(3.554,.048,'stone'),(3.599,.069,'iron'),
                   (3.646,.129,'cut'),(3.716,.164,'iron'),
                   (4.167,-.197,'coal'),(4.196,-.194,'iron')],top=True)
    for a,b in zip(top(.166,3.721),top(-.192,4.199)):
        seam(k,a,b,x,y,.051)
    # The standing seams continue over the broad faces only.
    for j in (-1,0,1):
        for s in (-1,1):
            k.beam((x+j*.424,y+s*1.012,3.722),(x+j*.261,y+s*.662,4.196),.038,.05,'iron')
            k.beam((x+s*1.108,y+j*.382,3.722),(x+s*.759,y+j*.217,4.198),.038,.05,'iron')
    stack(k,x+.093,y+.062,4.194)
    alarm(k,-.955,-.343)
    colours(k,(x,y-.972,3.492),.659,.991)
    colours(k,(x-1.067,y,3.491),.564,.977,(0.,-1.))
    colours(k,(x+.998,y,3.498),.55,.954,(0.,1.))
    colours(k,(x,y+.961,3.489),.666,.961,(-1.,0.))


def wall_stair(k):
    """Go up along the lower curtain, then turn left onto its walkway."""
    start=Front((-1.81,-.551),(-1.106,-.551))
    stair(k,start,.033,0.,.182,-.988,.386,1.254,7,'oak','tar')
    k.box((-1.521,.617,1.249),(.516,.377,.066),'cut')
    for x in (-1.321,-1.658):
        k.beam((x,.734,.036),(x,.734,1.234),.074,.094,'oak')
        k.beam((x,.734,.784),(x,.483,1.223),.08,.08,'tar')


def iron(k):
    curtain(k,(-1.929,1.537),(-1.929,-1.527),1.292,4)
    curtain(k,(1.917,-1.527),(1.917,1.537),1.441,4)
    curtain(k,(1.611,1.909),(-1.622,1.909),1.565,5)
    for s in (-1,1):
        bulwark(k,s*1.562,-1.556,.849,2.096,True)
        bulwark(k,s*1.683,1.613,.801,2.473,False)
    gate(k)
    guildhall(k)
    wall_stair(k)
