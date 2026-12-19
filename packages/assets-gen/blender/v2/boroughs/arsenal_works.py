"""The armourer's mark • stores, arms and the double-locked gates of eight arsenals.

The field gun and the gantry belong to the siege shed. A fan of shoulder
arms, sealed powder kegs and a recessed pair of heavy shutters are the
three shared cues here. All three must still read at the match camera.
"""
from math import cos, sin, tau
from bastion_battery import Front


def build(k, style):
    if style in ('west_europe', 'ironforge_guild'):
        from arsenal_casters import ordnance, proof_house
        return (ordnance if style=='west_europe' else proof_house)(k)
    if style in ('steppe_nomad', 'nordic_viking'):
        from arsenal_furs import caravan, shipyard
        return (caravan if style=='steppe_nomad' else shipyard)(k)
    if style in ('east_asia', 'meso_sun'):
        from arsenal_terraces import imperial, obsidian
        return (imperial if style=='east_asia' else obsidian)(k)
    if style in ('desert_oasis', 'byzantine_med'):
        from arsenal_shells import wind_house, straits
        return (wind_house if style=='desert_oasis' else straits)(k)
    raise ValueError(style)


def powder(k, f, z=.037, n=2, rows=2, r=.155):
    """Banded powder stores on raised dunnage. A red wax seal on each head."""
    pitch=2.11*r
    length=pitch*n+.091
    for j in range(rows):
        v=pitch*((rows-1)*.5-j)
        for side in (-1,1):
            f.bar(k,0.,v+r*.62*side,z+.042,length,.092,.089,'tar')
        f.bar(k,0.,v,z+.097,length-.045,pitch-.006,.05,'cut')
        for i in range(n):
            u=pitch*(i-(n-1)*.5)
            h=r*(2.75+.13*((i+j)%2))
            def hoop(t,a):
                return [f(u+r*a*cos(b*tau/8),v-r*a*sin(b*tau/8),z+.121+t*h)
                        for b in range(8)]
            prev=hoop(0.,.826)
            for t,a,mat in [(.086,.887,'oak'),(.182,.949,'iron'),(.487,1.,'oak'),
                            (.804,.947,'cut'),(.913,.904,'iron'),(1.,.806,'oak')]:
                edge=hoop(t,a)
                k.join(prev,edge,mat)
                prev=edge
            k.join(prev,hoop(1.012,.638),'tar')
            k.panel(hoop(1.012,.638),'cut')
            k.panel(hoop(1.022,.361),'madder')


def chocks(k, f, z=.037, r=.171):
    """Three closed tuns lying between wedge blocks. Two heads and one above."""
    for t in (-1,1):
        f.bar(k,0.,t*r*.84,z+.042,r*4.758,.101,.082,'tar')
        for s in (-1,1):
            k.beam(f(s*r*1.451,t*r*.84,z+.052),f(s*r*2.176,t*r*.84,z+.169),
                   .103,.113,'cut')
    for u,h in [(-1.006,1.),(1.006,1.),(0.,2.741)]:
        def ring(t,a):
            return [f(r*(u+a*cos(i*tau/8)),t*r,z+.081+r*(h+a*sin(i*tau/8)))
                    for i in range(8)]
        start=ring(-1.421,.813)
        k.panel(start[::-1],'tar')
        for t,a,m in [(-1.218,.897,'cut'),(-.98,.926,'iron'),(0.,1.,'oak'),
                      (.967,.928,'oak'),(1.221,.89,'iron'),(1.439,.836,'cut'),
                      (1.453,.708,'tar')]:
            rim=ring(t,a)
            k.join(start,rim,m)
            start=rim
        k.panel(start,'cut')
        k.panel(ring(1.465,.318),'madder')
        f.bar(k,u*r,1.472*r,z+.081+h*r,.09,.022,.024,'linen')


def arms(k,f,z=.037,n=4,*,pitch=.177,brass='gold',band='iron',scale=1.):
    """Matched black barrels in a forked stand; the slits show daylight between them."""
    w=pitch*n+.067
    for side in (-1,1):
        x=w*.5*side
        f.bar(k,x,0.,z+.363*scale,.073,.093,.747*scale,'tar')
        f.bar(k,x,0.,z+.063,.113,.469,.118,'oak')
        k.beam(f(x,.167,z+.081),f(x,0.,z+.431*scale),.052,.043,'cut')
        f.bar(k,x,0.,z+.671*scale,.098,.109,.068*scale,band)
    f.bar(k,0.,0.,z+.143*scale,w,.318,.086,'oak')
    f.bar(k,0.,-.052,z+.574*scale,w,.097,.109*scale,'cut')
    f.bar(k,0.,.108,z+.543*scale,w,.055,.068*scale,band)
    for i in range(n):
        x=(i-.5*(n-1))*pitch
        lean=.092*x
        def p(u,v,h):
            return f(x+lean*(h-.5)+u*scale,.041+v*scale-(h-.51)*.213*scale,z+h*scale)
        # The flared butt and long dark barrel make a repeated, readable comb.
        k.beam(p(.0,.021,.188),p(.0,0.,.512),.091*scale,.081*scale,'oak')
        k.beam(p(.0,.037,.168),p(.0,.014,.287),.104*scale,.112*scale,'tar')
        k.beam(p(.0,.054,.287),p(.0,.041,.464),.038*scale,.043*scale,'cut')
        def loop(h,r):
            return [p(r*cos(j*tau/7),-r*sin(j*tau/7),h) for j in range(7)]
        base=loop(.449,.064)
        for h,r,mat in [(.611,.063,band),(.675,.063,brass),(.981,.054,band),
                       (1.013,.076,band),(1.073,.076,brass),(1.074,.044,brass),
                       (1.017,.043,'shade')]:
            end=loop(h,r)
            k.join(base,end,mat)
            base=end
        k.panel(base,'shade')


def gate(k,x,y,z,w,h,wood='oak',*,iron='iron',trim='cut',frame='tar'):
    """Two strapped leaves with opposing lock plates. Back plane at y+.02."""
    f=Front((x-w/2,y),(x+w/2,y))
    f.bar(k,0.,.016,z+.497*h,w+.055,.071,h,'shade')
    for s in (-1,1):
        for i in range(4):
            u=w*s*(.077+i*.114)
            f.bar(k,u,.068,z+.464*h,w*.11,.052,.91*h,wood if i!=1 else frame)
        f.bar(k,s*w*.506,.097,z+.503*h,.083,.169,1.012*h,frame)
        f.bar(k,s*w*.043,.103,z+.466*h,.054,.042,.921*h,trim)
        for t in (.184,.771):
            f.bar(k,s*w*.267,.123,z+t*h,.482*w,.046,.061,iron)
            for i in (.099,.411):
                f.bar(k,s*w*i,.153,z+t*h,.035,.026,.034,'gold')
        f.bar(k,s*w*.079,.127,z+.49*h,w*.145,.055,.141,iron)
        f.bar(k,s*w*.064,.165,z+.49*h,w*.051,.036,.048,'gold')
    f.bar(k,0.,.07,z+.969*h,w+.161,.214,.092,trim)
    f.bar(k,0.,.152,z+.027,w+.096,.327,.077,'sill')


def mark(k,x,y,z,scale=1.,field='oxblood'):
    """Relief on the owner's escutcheon: two crossed matchlocks in silhouette."""
    f=Front((x-.5,y),(x+.5,y))
    def pt(u,v,h):
        return f(u*scale,v*scale,z+h*scale)
    def disk(r,v):
        return [pt(r*cos(i*tau/10),v,r*sin(i*tau/10)) for i in range(10)]
    k.join(disk(.259,-.098),disk(.274,.024),'tar')
    k.join(disk(.274,.024),disk(.234,.037),'cut')
    k.panel(disk(.234,.037),field)
    for s in (-1,1):
        def p(t):
            return pt(t*s,.083+.028*s,t*.75)
        for a,b,w,m in [(-.317,-.216,.108,'cut'),(-.223,-.067,.069,'gold'),
                        (-.07,.29,.073,'linen'),(.262,.332,.096,'gold')]:
            k.beam(p(a),p(b),w*scale,.683*w*scale,m)
    k.panel(disk(.066,.152),'gold')


def delivery_tag(k,f,z,w,h):
    """Smaller field colour over the service entrance, for a reverse camera."""
    f.bar(k,0.,0.,z,w+.076,.084,.049,'oak')
    for s in (-1,1):
        def p(u,v):
            return f(w*s*u,.009+(.031+.048*u)*v,z-h*v*(.891+.211*u))
        for a,b,mat in ((0.,.787,'team'),(.787,.856,'honey'),(.856,1.,'team')):
            k.sheet([p(0.,a),p(0.,b),p(.5,b),p(.5,a)],mat)
