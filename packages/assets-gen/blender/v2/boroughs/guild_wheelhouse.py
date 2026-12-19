"""St. Erle: a two-storey carpenter's loft turns the masons' lifting windlass."""
from math import cos, sin, pi, tau

from bastion_standards import standard
from guild_bench import bench, dividers, pin, slats
from siege_fittings import block, turn


def _gables(k,x,front,back,w,h,rise,slate=False):
    d=back-front
    span=w*.5
    k.box((x,front+d*.5,.171),(w+.073,d+.066,.287),'sill')
    k.box((x,front+d*.5,(h+.266)*.5),(w,d,h-.266),'plaster')
    for y,s in ((front,1),(back,-1)):
        k.extrude([(x-span,y+.082,h-.033),(x+span,y+.082,h-.033),
                   (x,y+.082,h+rise)],(0.,-.164,0.),'plaster')
        k.box((x,y-s*.051,h+.447*rise),(.097,.129,.954*rise),'oak')
        k.box((x,y-s*.04,h),(w+.159,.143,.124),'tar')
        for b in (-1,1):
            u=x+b*(span-.038)
            k.box((u,y,h*.528),(.121,.103,h*.963),'tar')
            k.beam((u,y-s*.056,h-.039),(x,y-s*.071,h+rise),.128,.094,'cut')
            k.beam((u,y-s*.051,h*.651),(x+b*.143,y-s*.051,h-.057),.067,.08,'oak')
    # Weathered courses overhang each other, with the sawn ends exposed at the gable.
    for s in (-1,1):
        x0=x+s*(span+.097)
        k.box((x0,(front+back)/2,h-.073),(.078,d+.338,.106),'tar')
        for j in range(5):
            def p(t,y):
                return x+s*(span+.124)*t,y,h+rise+.048-t*(rise+.163)+.089*(t-j/5)
            a,b=j/5,(j+1)/5+.014
            mat=('slate' if j%3 else 'coal') if slate else ('cut' if j==2 else 'oak')
            u,v=front-.149-.009*(j%2),back+.16-.008*(j%2)
            k.extrude([p(a,u),p(b,u),p(b,v),p(a,v)][::s],(0.,0.,.048),mat)
            for i in range(5):
                t=front+.074+(d-.168)*(i+(j%2)*.37)/5
                k.beam(p(a,t),p(b+.013,t),.018,.076,'slate' if slate else 'cut')
        for v in (front-.154,back+.159):
            k.beam((x,v,h+rise+.091),(x0,v,h-.033),.075,.109,'oak')
    k.box((x,(front+back)*.5,h+rise+.099),(.119,d+.411,.094),
          'iron' if slate else 'tar')


def _joinery(k):
    _gables(k,-.594,-.41,1.164,1.27,1.605,.59)
    _gables(k,.664,.037,1.134,1.039,1.275,.455,True)
    k.box((.093,.654,.752),(.239,.972,1.414),'oak')
    k.box((-.594,-.444,1.083),(1.487,.167,.157),'oak')
    k.box((-.598,-.448,.551),(1.132,.057,.797),'shade')
    for u in (-.79,-.425):
        k.window(u,-.439,1.174,.269,.313,'tar')
        k.arch((u,-.448,1.464),.122,.048,.106,'cut',6,.108)
    k.door(.87,.013,.038,.485,.962)
    k.box((.887,-.109,1.037),(.753,.276,.096),'oak')
    # A shuttered roof lantern vents the meeting loft.
    k.box((-.583,.618,2.254),(.436,.411,.581),'oak')
    for z in (2.329,2.431,2.514):
        k.box((-.583,.619,z),(.493,.491,.057),'tar')
    k.box((-.583,.618,2.544),(.483,.467,.132),'oak')
    k.roof((-.583,.618,2.52),.637,.649,.294,'slate','coal',.268)
    k.drum((-.583,.618,2.799),.064,.036,.132,6,'gold')

    for v in (-.33,.435,1.111):
        k.box((-1.242,v,.871),(.105,.121,1.514),'tar')
        for s in (-1,1):
            k.beam((-1.26,v,.967),(-1.26,v+s*.157,1.543),.078,.093,'oak')
    for z in (.347,1.044,1.501):
        k.box((-1.238,.362,z),(.13,1.694,.114),'oak')
    for v in (-.011,.811):
        k.box((-1.251,v,.663),(.069,.523,.492),'shade')
        for s in (-1,1):
            k.box((-1.285,v+s*.138,.649),(.077,.21,.398),'cut')
            k.box((-1.31,v,.631+s*.124),(.06,.527,.036),'tar')
    start=len(k.verts)
    slats(k,0.,0.,.51,.674,.099,.525)
    turn(k,start,-.597,1.166,pi)
    start=len(k.verts)
    k.window(0.,0.,.436,.517,.556)
    turn(k,start,.686,1.143,pi)
    for s in (-1,1):
        k.beam((1.202,.524,.389),(1.21,.531+s*.491,1.207),.067,.076,'oak')
    k.window(.736,.033,1.117,.258,.225)
    standard(k,'west_europe',(-1.395,.685,1.502),.472,.747,(0.,-1.))
    standard(k,'west_europe',(.289,-.133,1.239),.378,.589)
    dividers(k,-1.29,.032,1.527,.552,-pi/2)


def _gear(k,x,y,z,r,n,phase):
    def pt(a,t,v):
        return x+r*t*cos(a),y-v,z+r*t*sin(a)
    for i in range(n):
        a=phase+tau*i/n
        b=phase+tau*(i+1)/n
        ra,rb=a+(b-a)*.245,a+(b-a)*.739
        profile=[pt(a,.721,-.071),pt(a,.9,-.071),pt(ra,.9,-.071),pt(ra,1.072,-.071),
                 pt(rb,1.072,-.071),pt(rb,.9,-.071),pt(b,.9,-.071),pt(b,.721,-.071)]
        k.extrude(profile,(0.,-.142,0.),'cut' if i%5 else 'oak')
    for i in range(4 if n>8 else 2):
        t=phase+i*pi/(4 if n>8 else 2)
        k.beam(pt(t,.797,0.),pt(t,-.797,0.),.087+.008*i,.171*r,'oak')
    pin(k,x,y,z,r*.231,.211,'tar',10)
    pin(k,x,y-.083,z,r*.143,.123,'gold')


def _lift(k):
    for u in (-1.232,-.18,1.205):
        k.box((u,-.888,.163),(.183,.208,.269),'quarry')
        k.box((u,-.879,.884),(.121,.142,1.287),'tar')
        k.beam((u,-.888,.773),(u,-.305,1.262),.079,.092,'cut')
        k.beam((u,-.894,1.121),(u+.222*(-1 if u>0 else 1),-.894,1.471),.089,.093,'oak')
    k.box((-.008,-.879,1.438),(2.758,.171,.152),'oak')
    for u in (-1.232,-.18,1.205):
        k.box((u,-.882,1.452),(.074,.193,.173),'iron')
    k.box((-.698,-.892,.726),(1.118,.14,.124),'tar')
    for u,r in ((-.693,.078),(-.046,.055)):
        pin(k,u,-.867,.724,r,.742,'tar')
        pin(k,u,-.717,.724,.132,.206,'reed',10)
    _gear(k,-.693,-1.127,.725,.491,15,-pi/15)
    _gear(k,-.046,-1.115,.725,.163,5,pi)
    for u in (-.081,.526):
        pin(k,u,-.97,1.462,.073,.175,'iron')
        pin(k,u,-1.055,1.462,.041,.047,'gold')
    for s in (-1,1):
        k.beam((-.05+s*.105,-.801,.728),(-.05+s*.091,-1.002,1.447),.027,.026,'reed')
        k.beam((-.05,-1.003+s*.032,1.482),(.544,-1.006+s*.032,1.487),.028,.028,'reed')
        k.beam((.534,-.988+s*.061,1.493),(.534,-.849+s*.054,1.121),.029,.026,'reed')
        k.beam((.534+s*.22,-.852,.809),(.534,-.847,1.086),.043,.044,'cut')
    block(k,.534,-.85,1.116,.079)
    k.box((.534,-.847,.787),(.461,.353,.238),'quarry')
    k.box((.534,-.85,.68),(.527,.22,.042),'oak')
    for s in (-1,1):
        k.box((.534+s*.236,-.85,.756),(.034,.143,.126),'iron')


def stone_lift(k):
    _joinery(k)
    _lift(k)
    bench(k,.562,-.831,.875,.439,.486)
    for i in range(3):
        k.box((.632+i*.241,-1.202,.121),(.217,.254,.189),'chalk' if i%2 else 'quarry')
    k.box((.826,-1.199,.294),(.362,.215,.169),'lime')
