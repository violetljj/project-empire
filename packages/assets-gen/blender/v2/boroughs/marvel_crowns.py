"""Two seven-tile wonders: the processional hall and the great hammer works."""
from bastion_battery import Front
from bastion_standards import badge


def ensign(k,style,at,w,h,axis=(1.,0.)):
    """A heavy hanging on the exposed galleries. Leave a wide flat crest field."""
    x,y,z=at
    f=Front((x-axis[0],y-axis[1]),(x+axis[0],y+axis[1]))
    f.bar(k,0.,-.027,z,w+.17,.139,.068,'cut')
    for s in (-1,1):
        f.bar(k,s*w*.34,-.056,z,.091,.267,.118,'tar')
    def point(t,v,d=0.):
        fold=max(0.,abs(t)-.3125)*.29
        return f(w*t,.027+.079*v+fold+d,z-v*h)
    for a,b in ((-.5,-.3125),(-.3125,.3125),(.3125,.5)):
        for p,q,m in ((0.,.804,'team'),(.804,.854,'honey'),(.854,.927,'team')):
            k.sheet([point(a,p),point(a,q),point(b,q),point(b,p)],m)
    for s in (-1,1):
        k.sheet([point(.5*s,.927),point(0.,1.047),point(0.,.927)],'team')
    def motif(pts):
        k.panel([point(.284*u,.419-.284*v*w/h,.011) for u,v in pts],'linen')
    badge(style,motif)


def build(k,style):
    if style=='nordic_viking':
        from marvel_north import saga
        saga(k)
    elif style=='ironforge_guild':
        from marvel_hammer import forge
        forge(k)
    else:
        raise ValueError(style)
