"""Cut stone shared by the covered market and the mounted road.

Local +Z is up. The relief faces -Y. Keep the original clear span, including
at the toes of the sloping piers: the cart must still fit under the crown.
"""
from math import cos, pi, sin


def vault(k,x,front,back,r,spring,rise,n,main=False):
    def point(a,y,d=0):
        return x+(r+d)*cos(a),y,spring+(rise+d)*sin(a)

    # A darker, continuous barrel behind a stepped archivolt. The radial
    # joints have a solid bed: no pinholes through to the far side of the road.
    for j in range(n):
        a,b=j*pi/n,(j+1)*pi/n
        p,q=point(a,back),point(b,back)
        k.extrude([q,p,(p[0],back,2.391),(q[0],back,2.391)],
                  (0,front-back,0),'stone')
        key=j==n//2
        if main:
            k.extrude([point(a,back+.137,.161),point(b,back+.137,.161),
                       point(b,back+.137),point(a,back+.137)],(0,-.17,0),'chalk')
        # Wedge shoulders narrow at the crown of the larger, flatter gate.
        # The light outer arris, ochre stone and shadowed return are three
        # distinct bands even from the high strategy camera.
        width=(.267-.08*sin(a)**4 if main else .243)+(.049 if key else 0)
        depth=front-(.328 if main else .245)-(.112 if key else .014*cos(j*4+x))
        gap=.008 if main else .011
        lo,hi=a+gap,b-gap
        body='plaster' if key else ('chalk','lime','chalk','chalk','lime')[(j+int(abs(x)))%5]
        section=[(0,front+.031),(0,depth+.087),(.035,depth+.041),
                 (.061,depth+.042),(.083,depth),(width-.038,depth),
                 (width,depth+.034),(width,front+.031)]
        left=[point(lo,y,d) for d,y in section]
        right=[point(hi,y,d) for d,y in section]
        for i,dye in enumerate(('stone','lime','chalk','stone',body,'plaster','stone')):
            k.panel([left[i],left[i+1],right[i+1],right[i]],dye)
        # The steps are small enough to leave the internal radial cuts
        # buried in a single dark shard, rather than doubling every return.
        for row,order in ((left,-1),(right,1)):
            k.panel([row[i] for i in (0,1,4,5,7)][::order],'stone')
        if main and key:
            # Saddle the keystone across the coping without raising the
            # driving surface. Its drop shadow parts the two arch wings.
            k.box((x,depth+.111,2.54),(.388,.315,.107),'chalk')
            k.box((x,depth+.06,2.483),(.324,.151,.061),'stone')


def buttress(k,x,gate=False,short=False):
    """Deep splayed foot, battered stone courses, projecting springer."""
    end=abs(x)>7.6
    sign=1 if x>0 else -1
    if not short:
        k.box((x,-1.019,1.206),(.331,.772,2.327),'stone')

    def section(h,w,d):
        if short:
            w*=.81
            d=1.25+(d-1.25)*.76
        # Spread away from the carriageway, not into it. At the outer
        # abutments keep the bridge inside the sixteen-tile approaches.
        a,b=x-w,x+w
        if gate or end:
            if (gate and sign>0) or (end and sign<0):
                a=max(a,1.492 if gate else -7.99)
            else:
                b=min(b,-1.492 if gate else 7.99)
        c=min(.074,(b-a)*.17)
        return [(a,-.964,h),(a,-d+c,h),(a+c,-d,h),
                (b-c,-d,h),(b,-d+c,h),(b,-.964,h)]

    # An inset dark core shows through the bed joints. No hidden bottom
    # polygons between courses. The inclined shoulders catch the sun.
    def block(bottom,top,tone,cap=False):
        p,q=section(*bottom),section(*top)
        for i,mat in enumerate(('stone','chalk',tone,'chalk','stone')):
            k.panel([p[i],p[i+1],q[i+1],q[i]],mat)
        if cap:
            k.panel(q,'chalk')
    reach=.09 if gate else 0.
    block((0,.393,2.32+reach),(.214,.393,2.32+reach),'stone')
    block((.214,.393,2.32+reach),(.314,.336,2.242+reach),'lime',True)
    height=1.237 if short else 1.524
    def bank(f,recess=0.):
        return (.314+(height-.314)*f,.322-.114*f-recess,
                2.219+reach-(.546+reach*.51)*f-recess)
    block(bank(0,.021),bank(1,.021),'stone')
    count=4 if short else 5
    for j in range(count):
        lo=(j+.057)/count
        hi=(j+1)/count
        block(bank(lo),bank(hi),('lime','chalk','lime','chalk','chalk')[j],True)

    if not short:
        block((height,.204,1.646),(2.323,.19,1.612),'lime')
        block((2.241,.21,1.637),(2.372,.257,1.732),'chalk',True)
        block((2.372,.265,1.752),(2.472,.265,1.752),'plaster',True)
    block((height-.014,.208,1.692),(height+.066,.267,1.786),'stone')
    block((height+.066,.267,1.786),(height+.172,.267,1.786),'chalk',True)
