"""Protective covers over the fighting galleries of the stone gate."""
from math import sin

from picket_joinery import timber


def hide(k, z):
    """The khanate's field awning: tension down the ridge and a soft lower
    edge held out by the ends of four short joists. Open on all four sides."""
    timber(k,(-.496,0.,z+.038),(.496,0.,z+.038),.676,.084,'tar')
    for x in (-.398,-.166,.166,.398):
        timber(k,(x,-.383,z+.088),(x,.383,z+.088),.088,.07,'oak')
        for s in (-1,1):
            k.beam((x,.282*s,z+.086),(x,.324*s,z+.236),.061,.066,'tar')
    for s in (-1,1):
        timber(k,(-.447,.322*s,z+.237),(.447,.322*s,z+.237),.065,.056,'tar')
        x=.362*s
        k.drum((x,0.,z+.065),.044,.033,.465,7,'oak')
        k.drum((x,0.,z+.489),.048,.047,.057,7,'madder')
        k.drum((x,0.,z+.54),.045,.009,.076,7,'reed')
        for t in (-1,1):
            k.beam((x,0.,z+.387),(.391*s,.301*t,z+.119),.042,.051,'tar')

    def cloth(u,t):
        v=abs(t)
        arc = .035*u*u+.013*v*sin(8.2*u+v)
        return (u*(.375+.084*v),t*(.397-.012*u*u),
                z+.253+.224*(1-v)**1.48+arc)

    for i in range(6):
        a,b=i/3.-1.,(i+1)/3.-1.
        k.beam(cloth(a,0.),cloth(b,0.),.037,.024,'reed')
        for s in (-1,1):
            for v,w in ((0.,.315),(.315,.649),(.649,.781),(.781,1.)):
                tone = 'madder' if v==.649 else 'felt'
                k.sheet([cloth(a,s*v),cloth(a,s*w),cloth(b,s*w),cloth(b,s*v)],tone)
                if i in (0,1,5):
                    k.beam(cloth(a,s*v),cloth(a,s*w),.018,.021,'reed')
            p,q=cloth(a,s),cloth(b,s)
            k.sheet([p,q,(*q[:2],q[2]-.041),(*p[:2],p[2]-.041)],'oxblood')
            k.beam(p,q,.026,.029,'reed')


def hipped(k, z, steel=False):
    """Folded standing seams on copper; rolled tiles on the swept green roof."""
    rise = .17 if steel else .203
    rim = 'copper' if steel else 'jade'
    pitch = 'coal' if steel else 'slate'
    k.roof((0.,0.,z),.94 if steel else .947,.724 if steel else .782,
           rise,pitch,rim,hip=.16 if steel else .121,sweep=0. if steel else .054)
    def point(u,t):
        v=abs(t)
        if steel:
            return (u*(.31+.16*v),.362*t,z+rise*(1.-v)+.004)
        # Match the three pitches of Kit.roof for a continuous tile rib.
        return (u*(.3525+.121*v),.391*t,
                z+rise*(1.-v)*(1.-.37*v)+.054*u*u*(.35+.65*v)+.005)
    if steel:
        for s in (-1,1):
            for j in (-2,-1,0,1,2):
                k.beam(point(j/3.,0.),point(j/3.,s),.016,.028,'iron')
    else:
        for s in (-1,1):
            for i in range(3):
                for j in (-4,-3,-2,-1,0,1,2,3,4):
                    u=j/4.5
                    k.beam(point(u,s*i/3),point(u,s*(i+1)/3),.022,.022,
                           'jade' if abs(j)==4 else 'slate')
            k.beam((s*.292,0.,z+.218),(s*.398,0.,z+.281),.057,.056,'jade')
            k.beam((s*.39,0.,z+.269),(s*.388,0.,z+.316),.044,.049,'gold')
