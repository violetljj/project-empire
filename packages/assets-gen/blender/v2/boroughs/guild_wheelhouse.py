"""St. Erle: a two-storey carpenter's loft turns the masons' lifting windlass."""
from math import cos, sin, pi, tau

from bastion_standards import standard
from guild_bench import bench, dividers, pin, slats
from siege_fittings import block, turn


def _shakes(k, x, front, back, span, h, rise, sign, slate):
    """One dark deck under split shingles. Only the butt and the two
    arrises are exposed: no straight battens sticking up through the lap.
    """
    low, high = front-.157, back+.159
    rows = 6 if slate else 7
    columns = 8 if slate else 9
    run = span+.124

    def point(t, v, lift):
        return x+sign*run*t, v, h+rise+.053-t*(rise+.163)+lift

    deck = [point(t, v, 0.) for t, v in [(0.,low),(1.,low),(1.,high),(0.,high)]]
    k.extrude(deck[::-sign],(0.,0.,-.047),'coal' if slate else 'tar')
    for j in range(rows):
        start = j/rows
        shift = .47*(j%2)
        joints = [low]+[low+(i+shift)*(high-low)/columns for i in range(1,columns)]+[high]
        for i,(u,v) in enumerate(zip(joints, joints[1:])):
            phase = 5.83*i + 4.13*j + sign
            u += .0029
            v -= .0025
            end = (j+1)/rows + .008 + .006*cos(phase*3.38)
            chip = .011 + .005*sin(phase)
            top = .071 + .0034*sin(phase*3.11)
            # A split cedar butt is less even than the two quarries
            # of blue slate. The next course passes under this lip.
            chipped = sin(phase*3.74)
            left = ([(end-chip, u, top-.006), (end, u+.014, top)]
                    if chipped < -.38 else [(end, u, top)])
            right = ([(end+.004*sin(phase), v-.009, top-.002), (end-.007, v, top-.006)]
                     if chipped > .25 else [(end+.006*sin(phase), v, top-.002)])
            shape = [(start, u, .033), *left, *right, (start, v, .033)]
            face = [point(*q) for q in shape]
            shade = ('slate' if (i+3*j)%7 else 'coal') if slate else (
                'cut' if (i*3+j*5)%11==1 else 'oak')
            k.panel(face[::sign], shade)
            # The dark substrate closes the hairline lateral joints.
            # Give depth to the exposed ends, not the hidden bevels.
            for jnt, (p,q) in enumerate(zip(face,face[1:])):
                if (jnt == 0 and i > 0) or (jnt == len(face)-2 and i+1 < columns):
                    continue
                a,b = (q[0],q[1],q[2]-.037), (p[0],p[1],p[2]-.037)
                k.panel([q,p,b,a][::sign], 'coal' if slate else 'tar')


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
        _shakes(k,x,front,back,span,h,rise,s,slate)
        for v in (front-.154,back+.159):
            k.beam((x,v,h+rise+.112),(x0,v,h-.017),.079,.113,'oak',True)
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
    k.drum((-.583,.618,2.799),.068,.059,.034,12,'tar')
    k.drum((-.583,.618,2.831),.058,.04,.048,12,'gold')
    k.dome((-.583,.618,2.879),.042,.052,12,'gold',3)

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
        # Rounded roots and two short flats at the working end of each
        # cog. Stagger the segment joints away from the working faces.
        tooth=[(0.,.722),(0.,.901),(.20,.901),(.26,.944),(.31,1.043),
               (.36,1.071),(.64,1.071),(.69,1.043),(.74,.944),
               (.80,.901),(1.,.901),(1.,.722)]
        profile=[pt(a+(b-a)*u,rad,-.071) for u,rad in tooth]
        # The radial end faces of adjacent segments coincide exactly.
        # Close the inside and outside of the ring, not the contact planes.
        front=[(u,v-.142,w) for u,v,w in profile]
        wood='cut' if i%5 else 'oak'
        k.panel(profile[::-1],wood)
        k.panel(front,wood)
        for j, p in enumerate(profile):
            if j not in (1, len(profile)-1):
                k.panel([profile[j-1],p,front[j],front[j-1]],wood)
        if n>8:
            # Narrow iron strap over the oak rim; heads fall over solid wood.
            terms = ((a,.778),(a,.837),(b,.837),(b,.778))
            k.panel([pt(phi,m,.074) for phi,m in terms],'iron')
            u,v,w=pt(.5*(a+b),.811,.074)
            # Raised heads seated flush on the strap. The shank is buried.
            rim=[(u+.013*cos(t*tau/6),v-.001,w+.013*sin(t*tau/6)) for t in range(6)]
            for j, p in enumerate(rim):
                k.panel([rim[j-1], p, (u,v-.009,w)], 'gold')
    for i in range(4 if n>8 else 2):
        t=phase+i*pi/(4 if n>8 else 2)
        k.beam(pt(t,.797,0.),pt(t,-.797,0.),.087+.008*i,.171*r,'oak')
    sides = 16 if n>8 else 10
    pin(k,x,y,z,r*.254,.225,'tar',sides)
    pin(k,x,y-.109,z,r*.209,.037,'iron',sides)
    pin(k,x,y-.126,z,r*.138,.034,'gold',sides)
    pin(k,x,y-.142,z,r*.083,.024,'oak',8)
    k.beam(pt(phase,.091,.156),pt(phase,-.091,.156),r*.044,.012,'iron',True)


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
        pin(k,u,-.97,1.462,.077,.175,'iron',12)
        pin(k,u,-1.055,1.462,.041,.047,'gold',12)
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
