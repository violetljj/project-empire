"""Split boulders and chisel-cut oath grooves for the northern memorial."""
from math import cos, sin
from typing import NamedTuple


class Stone(NamedTuple):
    x: float
    y: float
    yaw: float
    width: float
    depth: float
    height: float
    lean: float
    crown: tuple
    tone: str

    def point(self, u, v, inset=0.):
        """u,v run across the face and up it; inset is an actual cut in metres."""
        across=self.width*(u+self.lean*v)
        out=self.depth*(.46-.163*v)-inset
        c,s=cos(self.yaw),sin(self.yaw)
        return (self.x+c*across+s*out,self.y+s*across-c*out,.022+self.height*v)


def channel(k, stone, pattern):
    """A knot, a broken wave or the boughs of an ash. Each horizontal
    course follows both lips and the bottom of each cut. There is no
    background face, writing decal or rectangular plaque behind the grooves."""
    def p(u, v, depth=0.):
        return stone.point(u*(.327-.064*v),.147+.635*v+.024*u,depth)

    border=[(-1,0),(0,0),(1,0),(1,.247),(1,.52),(1,.753),
            (1,1),(0,1),(-1,1),(-1,.713),(-1,.549),(-1,.224)]
    if pattern==0:
        track=[(0.,.713),(.097,.674),(.252,.24),(.447,.229),
               (.59,.725),(.737,.219),(.837,.229),(1.,.664)]
    elif pattern==1:
        track=[(0.,.013),(.167,.514),(.467,-.551),(.636,.466),(.825,-.424),(1.,.067)]
    else:
        track=[(0.,.414),(.121,.41),(.292,.81),(.454,.394),
               (.689,.8),(.806,.389),(.965,.388),(1.,.388)]
    radius=(.186,.244,.149)[pattern]
    cut=min(stone.depth*.122,stone.width*.055)
    prev=None
    for i,(v,offset) in enumerate(track):
        depth=cut if 0<i<len(track)-1 else 0.
        lines=((-offset,offset),(offset,),(-offset,0.,offset))[pattern]
        row=[p(-1,v)]
        faces=[]
        for u in lines:
            for x,h,mat in ((-1.,0.,stone.tone),(-.54,depth,'iron'),
                            (.58,depth,'madder' if pattern!=2 else 'copper'),(1.,0.,'sill')):
                row.append(p(u+x*radius,v,h))
                faces.append(mat)
        row.append(p(1,v))
        faces.append(stone.tone)
        if prev:
            for j,mat in enumerate(faces):
                k.panel([prev[j],prev[j+1],row[j+1],row[j]],mat)
        prev=row
    return [p(*a) for a in border]


def ribbon(k, stone):
    """A votive cloth pinned into the return, out of sight of the cut
    face. The mourning colour should not disappear behind the chief stone."""
    def cloth(u,v):
        return stone.point(.137*u-.044*v+.032*v*v,.661-.316*v-.071*v**4*abs(u),
                           stone.depth*(1.035+.023*sin(5.4*u+v*2.)+.097*v*v))
    for j in range(6):
        a,b=j/3.-1.,(j+1)/3.-1.
        for lo,hi,mat in ((0.,.31,'team'),(.31,.635,'team'),(.635,.763,'team'),
                          (.763,.806,'linen'),(.806,1.,'team')):
            k.sheet([cloth(a,lo),cloth(a,hi),cloth(b,hi),cloth(b,lo)],mat)
    def p(u,d):
        return stone.point(u,.654,stone.depth*d)
    k.beam(p(-.191,1.034),p(.191,1.034),.038,.039,'iron',bevel=True)
    for u in (-.143,.143):
        k.beam(p(u,.824),p(u,1.111),.021,.025,'gold',bevel=True)


def stele(k, stone, i, pattern=None):
    """Rock broke along three different planes. Keep the sunward face
    flat under the chisel but lose whole corners from the dark return."""
    right,peak,left=stone.crown
    trace=[(-.456,0.),(.068,-.009),(.419,0.),(.50,.187),
           (.469,.487),(.464,.733),(.351,right),(.085,peak),
           (-.274,left),(-.409,.806),(-.471,.541),(-.505,.248)]
    key=i*2.71
    def face(level, width, height, rough):
        points=[]
        for j,(u,v) in enumerate(trace):
            tide=sin(5.95*i+2.34*j)
            a=u*width+rough*.064*tide
            b=v*height+(rough*.036*cos(2.*key+j*3.55) if j>2 else 0.)
            d=(level+.076*rough*sin(3.28*j+key))*stone.depth
            points.append(stone.point(a,b,d))
        return points
    back=face(.929,.84,.855,1.)
    middle=face(.615,1.073,.963,1.)
    crest=face(.217,1.031,1.,.92)
    flat=face(0.,.901,.936,0.)
    k.panel(back[::-1],'sill')
    if i==0:
        ribbon(k,stone)
    k.join(back,middle,'sill' if i%2 else stone.tone)
    k.join(middle,crest,stone.tone)
    for j,p in enumerate(flat):
        stone_colour='sill' if (i+j)%7==2 else stone.tone
        if (i,j) in ((1,8),(3,7),(4,6),(4,7)):
            stone_colour='leaf'
        k.panel([crest[j-1],crest[j],p,flat[j-1]],stone_colour)
    if pattern is None:
        k.panel(flat,stone.tone)
    else:
        k.join(flat,channel(k,stone,pattern),stone.tone)


def ivy(k, stone, side, end, count):
    """One climbing stem, with leaves unfolding from opposing nodes.
    Its base is buried in the spoil and its ends bend back to the stone."""
    def pt(u,v,d):
        return stone.point(u,v,-d)
    last=pt(.371*side,0.,-.016)
    for j in range(count):
        t=(j+1)/count
        v=end*t
        u=side*(.313+.054*sin(8.53*t+side)+.023*cos(21.*t))
        node=pt(u,v,.012)
        k.beam(last,node,.012,.014,'leaf')
        last=node
        a=side if j%2 else -side
        size=(.058+.034*cos(t*4.91)**2)*(1.-.35*t)
        du,dv=size/stone.width,size/stone.height
        inner=pt(u+a*du*.34,v+.165*dv,.038)
        outer=pt(u+a*du*.83,v-.362*dv,.054)
        left=pt(u+a*du*.566,v+.472*dv,.026)
        right=pt(u+a*du*.139,v-.311*dv,.021)
        k.sheet([node,left,outer,inner],'sage' if j%3!=1 else 'leaf')
        k.sheet([node,inner,outer,right],'leaf')


def fern(k, x, y, span):
    """Cut, folded fronds in the cracks, not spherical hedge clumps."""
    for i in range(8):
        angle=2.399*i+5.*x
        c,s=cos(angle),sin(angle)
        scale=span*(.65+.31*sin(i*4.137+x))
        def p(u,v,h):
            return (x+scale*(u*c-v*s),y+scale*(u*s+v*c),.034+h*span)
        root=p(0.,0.,0.)
        mid=p(.361,0.,.635)
        tip=p(.998,0.,.282+.34*sin(i*2.37))
        for side in (-1,1):
            leaf=p(.376,.145*side,.494)
            k.sheet([root,mid,leaf],'leaf')
            k.sheet([leaf,mid,tip],'sage' if i%3==2 else 'leaf')
