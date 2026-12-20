"""An open crescent of stalls matures into a two-storey riding gallery."""
from math import cos, sin, pi
from mathutils import Vector as V
from ford_spur_wood import Z, banner, bow, pier, roof


def oval(a,r,z):
    return V((r[0]*cos(a),r[1]*sin(a)-.5,z))


def interpolate(a,b,u):
    return tuple(x+(y-x)*u for x,y in zip(a,b))


def ribbon(k,a,b,r,s,z,h,key):
    # A sloping or horizontal segment of an apron, upward-facing.
    k.panel([oval(a,r,z),oval(a,s,h),oval(b,s,h),oval(b,r,z)],key)


def curtain(k,a,b,r,z,h,key):
    # Inward-facing: the concave wall behind the bay.
    k.panel([oval(a,r,z),oval(a,r,h),oval(b,r,h),oval(b,r,z)],key)


def circuit(k,high,fence):
    """Keep the centre completely free. Lane marks are concentric panels,
    not decals on top of the ground or extra transparent draw calls."""
    count=32 if high else 26
    for i in range(count):
        a=2*pi*i/count
        b=2*pi*(i+1)/count
        s=0. if high else .022*sin(a*5.)
        t=0. if high else .022*sin(b*5.)
        loop=lambda theta,u,z: oval(theta,(fence[0]*u,fence[1]*u),z)
        ground="sand" if high else "turf"
        # Feather a gently scuffed track into the meadow. Break up the
        # first ring by changing the widths, rather than a uniform disc.
        k.panel([(0.,-.5,.045),loop(a,.54+s,.045),loop(b,.54+t,.045)],ground)
        for low,upper,key in [(.54,.818,ground),(.818,.911,"sand"),(.911,1.009,ground)]:
            k.panel([loop(a,low+s,.045),loop(a,upper+s,.045),loop(b,upper+t,.045),loop(b,low+t,.045)],key)
        p,q=loop(a,1.009+s,.045),loop(b,1.009+t,.045)
        def skirt(theta):
            # The ellipse is longer upstage, under the stalls.
            y=(4.178 if high else 3.403) if sin(theta)>0 else (3.18 if high else 2.438)
            return oval(theta,(4.40 if high else 3.43,y),.045)
        A,B=skirt(a),skirt(b)
        # Pale rolled earth between the rail and stable door. The verge
        # outside the track is a broken strip of turf.
        m=1. if sin(.5*(a+b))>0 else .60
        C,D=p.lerp(A,m),q.lerp(B,m)
        k.panel([p,C,D,q],"sand")
        if m<1.:
            k.panel([C,A,B,D],"turf")
        k.panel([A-Z*.045,B-Z*.045,B,A],"stone")
    # Mounting gate is offset to the left, not on the camera centre line.
    gap=count//2+1
    for i in range(count):
        a=2*pi*i/count
        b=2*pi*(i+1)/count
        end=i in (gap,gap+2)
        if i==gap+1:
            continue
        seat=high and i%4==0
        h=(.365 if high else .337)+.039*sin(a)+.091*end
        x,y,_=oval(a,fence,0)
        if seat or end:
            pier(k,x,y,.042,h,.145,.106,"stone" if high else "oak")
            k.box((x,y,h+.052),(.131,.133,.045),"chalk" if high else "cut")
        else:
            k.beam((x,y,.045),(x+.012*cos(7*a),y,.045+h),.065,.068,"oak")
        if i==gap:
            continue
        for level in (.145,.277):
            z=level+.033*sin(a)
            k.beam(oval(a,fence,z),oval(b,fence,level+.033*sin(b)),
                   .044,.041,"cut" if high else "oak")
    # Mounting blocks next to the open rail, never on the riding line.
    for i in range(3):
        x,y,_=oval(3.844,(fence[0]+.274,fence[1]+.332),0)
        h=.1*(i+1)
        k.box((x-.191*i,y,.045+h*.5),(.192,.31,h),"stone")


def stable(k,high,angles,inner,outer):
    """Framed partitions on radial lines, with boxed-in masonry behind."""
    front=interpolate(inner,outer,.112)
    back=interpolate(inner,outer,.904)
    depth=interpolate(inner,outer,.589)
    sill=1.128 if high else .989
    wall=2.012 if high else 1.078
    for j,a in enumerate(angles):
        for r in (front,back):
            x,y,_=oval(a,r,0.)
            pier(k,x,y,.04,.216,.176,.152,"stone")
            k.box((x,y,.267),(.181,.18,.051),"chalk" if high else "oak")
            k.beam((x,y,.254),(x,y,wall),.099,.115,"oak")
        k.beam(oval(a,front,sill),oval(a,back,sill),.091,.076,"tar")
        k.beam(oval(a,front,.316),oval(a,back,.316),.057,.139,"oak")
        for r in (front,back):
            k.beam(oval(a,r,wall-.046),oval(a,depth,wall+.274),.067,.083,"oak")
        k.beam(oval(a,depth,.197),oval(a,depth,.73),.061,.076,"tar")
        k.beam(oval(a,depth,.612),oval(a,back,.612),.085,.122,"oak")
        # Side braces meet the arch without bisecting the open stall.
        k.beam(oval(a,front,.651),oval(a,depth,sill),.057,.064,"cut")
        if j==0 or j==len(angles)-1:
            k.beam(oval(a,front,.094),oval(a,back,.094),.116,.153,"stone")
            k.beam(oval(a,front,.408),oval(a,back,.805),.062,.076,"cut")
            k.beam(oval(a,front,.794),oval(a,back,.794),.057,.072,"oak")
        if high:
            k.box((*oval(a,front,0)[:2],1.184),(.17,.172,.114),"tar")
            k.beam(oval(a,front,1.893),oval(a,back,1.893),.063,.101,"oak")
    for j,(a,b) in enumerate(zip(angles,angles[1:])):
        # Earth course, wattle infill, openings disappearing into shade.
        for low,top,key in [(.05,.274,"stone"),(.274,sill,"tar")]:
            curtain(k,a,b,back,low,top,key)
            curtain(k,b,a,back,low,top,"stone" if low<.1 else "plaster")
        for z,w,key in ((.248,.082,"oak"),(sill-.061,.061,"tar")):
            k.beam(oval(a,back,z),oval(b,back,z),w,.094,key)
        k.beam(oval(a,front,sill),oval(b,front,sill),.121,.144,"oak")
        bow(k,oval(b,front,sill-.405),oval(a,front,sill-.405),.361,
            .087,.115,steps=7,trim="cut" if high else None)
        mid=(a+b)*.5
        # Troughs, pale straw and boards are visible through the openings.
        if j%3!=1:
            for z,t,key in ((.22,.222,"oak"),(.34,.046,"reed")):
                p=oval(.67*a+.33*b,depth,z)
                q=oval(.33*a+.67*b,depth,z)
                k.beam(p,q,.271,t,key)
        if high:
            gallery(k,a,b,inner,front,back,sill,j)
        elif j%2==0:
            k.beam(oval(a,front,.456),oval(mid,front,.456),.045,.078,"cut")
            x,y,_=oval(mid,front,0)
            k.box((x,y,.257),(.065,.065,.423),"tar")


def gallery(k,a,b,inner,front,back,sill,j):
    # Balcony extends inward, past the structural posts. The open upper
    # tier has a deep sill, a low rail and a slender sequence of balusters.
    apron=interpolate(inner,front,-.78)
    ribbon(k,a,b,apron,back,sill+.055,sill+.055,"oak")
    ribbon(k,b,a,apron,back,sill-.034,sill-.034,"tar")
    curtain(k,a,b,apron,sill-.034,sill+.055,"cut")
    curtain(k,a,b,back,sill+.052,1.967,"oak")
    curtain(k,b,a,back,sill+.052,1.967,"plaster")
    k.beam(oval(a,apron,sill+.313),oval(b,apron,sill+.313),.048,.04,"cut")
    for t in (.03,.209,.378,.554,.72,.887):
        v=oval(a,apron,sill+.046).lerp(oval(b,apron,sill+.046),t)
        k.beam(v,v+.269*Z,.029,.035,"oak")
    bow(k,oval(b,front,1.568),oval(a,front,1.568),.39,.067,.092,steps=8,trim="cut")
    k.beam(oval(a,front,1.974),oval(b,front,1.974),.121,.102,"oak")
    if j in (1,3,6,8):
        angle=.88*a+.12*b
        x,y,_=oval(angle,interpolate(inner,front,-1.1),0)
        banner(k,x,y,1.464,.24,.734,angle-pi*.5)


def covering(k,high,angles,inner,outer):
    # III breaks the crescent into individual sheds. IV joins the ridges
    # into a broad, upswept gallery with a continuous inward-facing eave.
    groups=[(0,3),(3,7),(7,10)] if high else [(0,2),(2,5),(5,7)]
    for idx,(lo,hi) in enumerate(groups):
        mid=idx==1
        height=(2.523 if high else 1.572)+(.085 if mid else 0.)
        bowing=(.125 if high else .15)
        def tile(t,v):
            u=(t-angles[lo])/(angles[hi]-angles[lo])
            curl=(abs(2*u-1)**2.8)*bowing
            drop=(.439 if high else .461)*(1.35*abs(v)-.35*v*v)
            return oval(t,interpolate(inner,outer,.5+.5*v),height-drop+curl)
        # At an outside corner extend the verge beyond the end post.
        start=angles[lo]-(.033 if lo==0 else 0.)
        end=angles[hi]+(.033 if hi==len(angles)-1 else 0.)
        steps=2*(hi-lo)
        us=[start+(end-start)*i/steps for i in range(steps+1)]
        vs=[-1.,-.633,-.30,0.,.34,.69,1.]
        roof(k,tile,us,vs,.079,trim="cut")
        for u,v in zip(us,us[1:]):
            # Short rafter tails, deliberately staggered between bays.
            a=.73*u+.27*v
            k.beam(tile(a,-.66)-Z*.102,tile(a,-1.)-Z*.096,.047,.068,"cut")
        for a in angles[lo:hi+1]:
            for side in (-1,1):
                k.beam(tile(a,side*.927)-Z*.091,tile(a,0)-Z*.119,.071,.073,"oak")
                pos=oval(a,interpolate(inner,outer,.12 if side<0 else .88),1.948 if high else .977)
                k.beam(pos,tile(a,side*.76)-Z*.079,.092,.084,"oak")
            k.beam(oval(a,interpolate(inner,outer,.5),height-.482),
                   tile(a,0.)-Z*.081,.068,.088,"oak")
        for i in (lo,hi):
            t=angles[i]
            k.beam(tile(t,-.93)-Z*.06,tile(t,.93)-Z*.06,.083,.092,"oak")
            if i in (0,len(angles)-1):
                for v in (-.82,.82):
                    k.beam(tile(t,v)-Z*.125,tile(t,0.)-Z*.094,.067,.075,"cut")


def stairs(k,theta,inner,outer):
    """In the larger yard, steps sweep down from the end of the gallery.
    Set radially so that spectators can reach it without crossing the track."""
    start=interpolate(inner,outer,.135)
    end=interpolate(inner,outer,.772)
    run=.577
    h=(1.183-.045)/9
    for j in range(9):
        a=theta-j*run/9
        b=theta-(j+1)*run/9
        z=1.183-j*h
        ribbon(k,b,a,start,end,z,z,"cut")
        k.panel([oval(b,start,z-h),oval(b,end,z-h),oval(b,end,z),oval(b,start,z)],"oak")
        for r in (start,end):
            k.beam(oval(a,r,z-.052),oval(b,r,max(.137,z-h-.052)),.073,.168,"oak")
            if j%3==0:
                post=oval(a,r,z-.053)
                k.beam(post,post+.335*Z,.055,.058,"oak")
                k.beam(oval(a,r,z+.269),oval(a-run/3,r,z+.269-3*h),.061,.045,"cut")
    for j in (3,6):
        for r in (start,end):
            x,y,_=oval(theta-j*run/9,r,0)
            pier(k,x,y,.045,1.128-h*j,.149,.134)


def end_bay(k,theta,inner,outer,high):
    """A smaller hay bay sweeps around one end, leaving the gate clear."""
    sign=1 if high else -1
    stop=theta+sign*(.374 if high else .46)
    front=interpolate(inner,outer,.122)
    back=interpolate(inner,outer,.81)
    height=1.194 if high else .893
    for r in (front,back):
        x,y,_=oval(stop,r,0.)
        pier(k,x,y,.046,.231,.154,.137)
        k.beam((x,y,.251),(x,y,height),.098,.098,"oak")
        k.beam(oval(theta,r,height),oval(stop,r,height),.107,.104,"tar")
        k.beam(oval(stop,r,height-.311),oval(stop*.46+theta*.54,r,height),
               .067,.069,"cut")
    k.beam(oval(stop,front,height),oval(stop,back,height),.089,.088,"oak")
    def tile(a,v):
        r=interpolate(inner,outer,.46+.48*v)
        return oval(a,r,height+.334-.355*abs(v)+.083*((a-theta)/(stop-theta))**2)
    roof(k,tile,[theta,.62*theta+.38*stop,.25*theta+.75*stop,stop+.036*sign],
         [-1.,-.52,0.,.52,1.],.062)
    for i in range(3):
        t=.4*theta+.6*stop
        x,y,_=oval(t,interpolate(inner,outer,.244+.222*i),0)
        h=.256+.12*(i==1)
        k.box((x,y,.046+h*.5),(.214,.243,h),"reed")
        k.box((x,y,.083+h*.46),(.226,.258,.028),"oak")
    if not high:
        x,y,_=oval(stop,front,0)
        banner(k,x,y-.066,height+.021,.175,.395,stop)


def yard(k,high):
    if high:
        ring=(2.747,2.105)
        inner,outer=(3.162,2.644),(4.417,4.119)
        count=10
    else:
        ring=(2.144,1.638)
        inner,outer=(2.516,2.089),(3.429,3.389)
        count=7
    circuit(k,high,ring)
    angles=[-.116+(pi+.232)*j/count for j in range(count+1)]
    stable(k,high,angles,inner,outer)
    covering(k,high,angles,inner,outer)
    if high:
        stairs(k,angles[0],inner,outer)
    end_bay(k,angles[-1] if high else angles[0],inner,outer,high)
