"""Quiet houses of the eight boroughs. +Z up, arrive from the south (-Y)."""
from math import cos, pi, sin, tau

from keep_stone import courses, roundel


def bell(k,x,y,z,r,metal='gold',rim='cut',n=10):
    """Hang by the crown at z. The bow turns back inside the hollow mouth."""
    form=roundel(x,y,n)
    k.panel(form(.53*r,z-1.303*r)[::-1],'shade')
    courses(k,form,[(z-1.303*r,.53*r,None),(z-1.758*r,.885*r,'shade'),
                    (z-1.771*r,r,rim),(z-1.579*r,.959*r,metal),
                    (z-1.252*r,.706*r,metal),(z-.449*r,.574*r,metal),
                    (z-.287*r,.414*r,rim),(z-.231*r,.168*r,metal)],top=True)
    k.drum((x,y,z-.269*r),.154*r,.146*r,.312*r,7,'iron')
    k.drum((x,y,z-1.95*r),.091*r,.085*r,.824*r,6,'tar')
    k.drum((x,y,z-2.034*r),.176*r,.204*r,.279*r,7,'gold')


def light(k,x,y,z,w,h,stone='lime',glass='indigo',face=(0.,-1.),*,bars=1):
    """Upright leaded glass with a stone hood and a barred lower light."""
    a,b=face
    def point(u,t,d):
        return x-u*w*b+a*d,y+u*w*a+b*d,z+t*h
    for radius,d,m in ((.5,.011,stone),(.391,.019,'shade'),(.323,.026,glass)):
        rise=.764+radius*.413
        k.panel([point(-radius,.074-.145*radius,d),point(radius,.074-.145*radius,d)]+
                [point(radius*cos(pi*j/8),.672+(rise-.672)*sin(pi*j/8),d)
                 for j in range(9)],m)
    for j in range(bars):
        u=(j-(bars-1)*.5)*.269
        k.panel([point(u+s*.029,t,.031) for s,t in ((-1,.023),(1,.023),(1,.91),(-1,.91))],'iron')
    k.panel([point(u,v,.033) for u,v in [(-.38,.622),(.38,.622),(.38,.674),(-.38,.674)]],'gold')
    p=point(0.,.012,.018)
    k.box(p,(.113 if a else w*1.15, w*1.15 if a else .114,.051),stone)


def rose(k,x,y,z,r,stone='chalk',glass='indigo',lobes=8):
    """Radial cuts in a small coloured window; alternating warm and cool glass."""
    def at(t,d,h):
        return x+r*d*cos(t),y-h,z+r*d*sin(t)
    k.extrude([at(j*tau/16,1.042,-.031) for j in range(16)],(0.,-.044,0.),'tar')
    for d,t,m in ((1.,.016,stone),(.865,.024,'tar'),(.764,.031,glass)):
        k.panel([at(j*tau/16,d,t) for j in range(16)],m)
    for j in range(lobes):
        a=j*tau/lobes
        k.panel([at(a+t*tau/lobes,d,.037) for t,d in
                 ((0.,.19),(-.253,.526),(.0,.738),(.253,.526))],'amber' if j%2 else 'porcelain')
    k.panel([at(j*tau/10,.163,.04) for j in range(10)],'gold')


def herb(k,x,y,z,r,colour='blossom'):
    """Forked leaves, a few bright seed heads. Root directly in the stone trough."""
    for i in range(9):
        a=i*2.398
        dx,dy=cos(a)*r,sin(a)*r
        d=.723+.294*sin(13.7*i)
        tip=(x+dx*d,y+dy*d,z+r*(.742+.475*sin(2.5*i)))
        ridge=(x+dx*d*.589,y+dy*d*.589,tip[2]+.07*r)
        for s in (-1,1):
            edge=(ridge[0]+dy*s*.218,ridge[1]-dx*s*.218,ridge[2]-.242*r)
            k.sheet([(x,y,z),edge,ridge],'sage' if s==1 else 'leaf')
            k.sheet([edge,tip,ridge],'sage' if s==1 else 'leaf')
        if colour and i in (1,3,6):
            k.drum((tip[0],tip[1],tip[2]-.065*r),.13*r,.072*r,.176*r,5,colour)


def build(k,style):
    if style in ('west_europe','steppe_nomad'):
        from abbey_courts import peal, winter
        (peal if style=='west_europe' else winter)(k)
    elif style in ('east_asia','meso_sun'):
        from abbey_gardens import bronze, jade
        (bronze if style=='east_asia' else jade)(k)
    elif style in ('desert_oasis','byzantine_med'):
        from abbey_fountains import cistern, conches
        (cistern if style=='desert_oasis' else conches)(k)
    elif style in ('nordic_viking','ironforge_guild'):
        from abbey_choirs import stave, carillon
        (stave if style=='nordic_viking' else carillon)(k)
    else:
        raise ValueError(style)
