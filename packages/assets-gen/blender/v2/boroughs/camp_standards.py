"""Frontier camps: temporary field colours, tied-back curtains and guy ropes.

All local approaches face -Y. The pitched cloth and its occupants share the
game's two-tile allotment with the pegs: no guy runs through the next plot.
"""
from math import sin, tau

from bastion_standards import badge, standard
from siege_fittings import turn


def spans(values):
    return zip(values, values[1:])


def rope(k, a, b, sag=.028, thick=.014, mat='reed'):
    def point(t):
        x, y, z = (u+(v-u)*t for u,v in zip(a,b))
        return x, y, z-sag*4*t*(1.-t)
    for m,n in spans((0.,.33,.67,1.)):
        k.beam(point(m),point(n),thick*(.96 if m==.33 else 1.),thick,mat)


def guy(k, top, x, y, mat='reed'):
    """Peg leans away from its tie; stop the lashing above the soil."""
    a,b,_=top
    u,v=x+.118*(x-a), y+.118*(y-b)
    k.drum((x,y,.001),.049,.039,.047,6,'loam')
    k.beam((x,y,.011),(u,v,.186),.04,.036,'tar')
    tie=(x+.65*(u-x),y+.65*(v-y),.123)
    rope(k,top,tie,.018,.013,mat)
    k.box(tie,(.057,.051,.04),'cut')


def colour(k,style,x,y,h,w=.382,drop=.611,yaw=-.39):
    """Embroidered colours on a free cross-arm, not a floating wall banner."""
    start=len(k.verts)
    k.beam((0.,0.,.014),(0.,0.,h+.071),.048,.047,'oak')
    k.drum((0.,0.,h+.047),.059,.044,.067,7,'gold')
    k.drum((0.,0.,h+.113),.044,0.,.112,7,'cut')
    k.box((0.,0.,h-.005),(w+.027,.06,.051),'tar')
    for s in (-1,1):
        k.beam((s*.013,0.,h-.22),(s*w*.42,0.,h),.027,.035,'cut')
    standard(k,style,(0.,-.094,h),w,drop)
    turn(k,start,x,y,yaw)


def fly(k,style,x,y,z,w,h,*,yaw=-.53,fork=False):
    """A taut embroidered hoist with two lengths of loose cloth downwind."""
    start=len(k.verts)

    def edge(u,v):
        swing=max(0.,(u-.63)/.37)
        notch=.157*max(0.,1.-abs(v*2.-1.)*1.45) if fork else 0.
        tip=u-notch*swing
        bend=swing*sin(tau*(tip-.63)*1.46+.274*v)
        return (w*tip,-.015*tip+.057*bend,
                z-h*(v+.114*tip-.066*bend-.081*swing*(v-.5)))

    keys=(0.,.068,.63,.739,.857,.944,1.)
    for u,v in spans(keys):
        for a,b in spans((0.,.084,.215,.5,.785,.916,1.)):
            dye='team' if u and 0.<a<.916 else 'honey'
            k.sheet([edge(u,a),edge(u,b),edge(v,b),edge(v,a)],dye)

    def motif(points):
        span=min(w*.241,h*.343)
        face=[edge(.346+u*span/w,.50-v*span/h) for u,v in points]
        for s in (-1,1):
            k.panel([(a,b+s*.005,c) for a,b,c in face][::-s],'linen')
    badge(style,motif)
    turn(k,start,x,y,yaw)


def tieback(k,post,inner,bottom,fabric,edge):
    """Half a curtain; at the cord the fabric gathers to its outside jamb."""
    x,y,z=post
    u,v,h=inner
    def pt(t,d):
        gather=max(0.,1.-abs(.623-d)/(.623 if d<.623 else .377))
        width=(1.-.866*gather**.69)*(1.-d*.33)
        r=t*width
        fold=sin(t*23.8+d*.846)*.021*(1.-.84*gather)
        side=abs(u-x)<abs(v-y)
        return (x+(u-x)*r+(.036+fold-.032*d if side else 0.),
                y+(v-y)*r+(.034+fold-.037*d if not side else 0.),
                z+(h-z)*r-(z-bottom)*d+.026*sin(t*9.)*d)
    for a,b in spans((0.,.156,.29,.437,.536,.662,.74,.91,1.)):
        for c,d in spans((0.,.276,.587,.648,.834,1.)):
            t='gold' if c==.587 else edge if a==.91 or c==.834 else fabric
            k.sheet([pt(a,c),pt(a,d),pt(b,d),pt(b,c)],t)
    p=pt(.99,.621)
    k.beam(p,(p[0],p[1]-.029,p[2]-.111),.016,.015,'honey')


def build(k,style):
    if style in ('west_europe','byzantine_med'):
        from camp_pavilions import chapter, infirmary
        (chapter if style=='west_europe' else infirmary)(k)
    elif style in ('steppe_nomad','nordic_viking'):
        from camp_felt import saddle, longship
        (saddle if style=='steppe_nomad' else longship)(k)
    elif style in ('east_asia','meso_sun'):
        from camp_banners import headquarters, feathers
        (headquarters if style=='east_asia' else feathers)(k)
    elif style in ('desert_oasis','ironforge_guild'):
        from camp_caravan import dune, wagon
        (dune if style=='desert_oasis' else wagon)(k)
    else:
        raise ValueError(style)
