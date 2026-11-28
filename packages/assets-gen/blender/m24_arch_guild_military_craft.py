"""Common masonry, slate laps and blacksmith joinery from the Ironforge model sheets."""
from math import ceil, cos, pi, sin, tau

from building_craft import Joinery
from royal_masonry import clipped, place, spun


PAINT = {
    'quarry': ('867c70','granite'), 'greystone': ('95897a','stone'),
    'shadestone': ('726d67','granite'), 'split': ('ad9d87','stone'),
    'pave': ('a39280','granite'), 'pavegrey': ('938777','stone'),
    'pavetan': ('afa089','masonry'), 'joint': ('5e574e','masonry'),
    'umber': ('79553c','wood'), 'oaken': ('a87847','wood'), 'heart': ('8a623e','wood'),
    'sawn': ('b98653','wood'), 'char': ('453934','wood'),
    'soot': ('4b4a46','cast_iron'), 'blued': ('555759','steel'),
    'bolthead': ('b3a693','steel'), 'oldbrass': ('b18d50','gilt_bronze'),
    'polished': ('d0ad6c','gilt_bronze'), 'brick': ('a45d47','masonry'),
    'oxbrick': ('94513f','masonry'), 'firebrick': ('b76e53','masonry'),
    'slatecold': ('646775','shingle'), 'slategrey': ('72727a','shingle'),
    'slatedark': ('5e5e64','shingle'), 'copper': ('ae7052','bronze'),
    'copperdark': ('855944','bronze'), 'copperlit': ('be805e','bronze'),
    'shake': ('995e44','shingle'), 'shakefade': ('ad7350','shingle'),
    'shakeold': ('83533e','shingle'), 'pit': ('34312d','granite'),
    'strawcoil': ('c49a58','thatch'), 'oxhide': ('9f5941','leather'),
    'sand': ('aa9275','earth'), 'gilt': ('cda460','gilt_bronze'),
}
STONE = ('greystone','quarry','shadestone','quarry','split')
PAVING = ('pave','pavegrey','pave','pavetan','pavegrey')
BRICK = ('brick','oxbrick','brick','firebrick','brick')
WOOD = ('heart','umber','oaken','heart')
SLATE = ('slatecold','slategrey','slatecold','slatedark')
COPPER = ('copper','copperdark','copper','copperlit')
SHAKES = ('shake','shakefade','shake','shakeold')
FLOOR = .112


def courses(g, x, y, z, width, height, pitch, rows, colors=STONE, depth=.052):
    """Staggered coursing on a front-facing wall, including the half-stones at each end."""
    columns = max(1, round(width / pitch))
    for j in range(rows):
        cuts = [0]+[(i + (.5 if j%2 else 1))/columns for i in range(columns)
                    if i + (.5 if j%2 else 1) < columns]+[1]
        for i,(lo,hi) in enumerate(zip(cuts,cuts[1:])):
            xx = x+width*((lo+hi)/2-.5)
            clipped(g,xx,y-.003*cos(i*3+j),z+j*height/rows,width*(hi-lo)-.008,
                    depth,height/rows-.006,colors[(i*7+j*3)%len(colors)],.012)


def terrace(g, sand=False):
    clipped(g,0,0,.0,2.83,2.83,.099,'joint',.034)
    for k in range(4):
        rim=Joinery()
        courses(rim,0,-1.394,.001,2.82,.107,.22,1,STONE,.059)
        place(g,rim,0,0,yaw=k*pi/2)
    nx,ny=(9,10) if sand else (12,13)
    for row in range(ny):
        cuts=[0]+[(k+(.5 if row%2 else 1))/nx for k in range(nx) if k+(.5 if row%2 else 1)<nx]+[1]
        for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
            xx=(a+b-1)*1.363
            yy=2.72*((row+.5)/ny-.5)
            if sand and abs(xx)<1.18 and yy<-.12:
                continue
            clipped(g,xx,yy,.082,(b-a)*2.726-.006,2.72/ny-.006,.03,
                    PAVING[(i+row*3)%5],.012)
    if sand:
        clipped(g,0,-.72,.087,2.42,1.27,.022,'sand',.05)


def nail(g,x,y,z,r=.018):
    g.stick((x,y+.002,z),(x,y-.013,z),r*2,'bolthead',r*1.78,8)


def beam(g,a,b,w,mat='oaken'):
    g.stick(a,b,w,mat,n=4)


def strap(g,x,y,z,w,h):
    g.bevel_box(x,y,z,w,.028,h,'blued',.005)
    n=max(1,ceil(w/.18))
    for i in range(n):
        nail(g,x+w*((i+.5)/n-.5),y-.016,z+h*.5,min(.017,h*.23))


def post(g,x,y,z,w,h):
    g.bevel_box(x,y,z,w,w,h,'oaken',.009)
    clipped(g,x,y,z,w*1.19,w*1.19,.123,'greystone',.018)
    clipped(g,x,y,z+.122,w*1.12,w*1.12,.043,'soot',.008)
    clipped(g,x,y,z+h-.077,w*1.08,w*1.08,.055,'blued',.006)
    for level in (z+.144,z+h-.050):
        nail(g,x,y-w*.55,level,.016)


def boards(g,x,y,z,w,h,count):
    for i in range(count):
        dx=w*((i+.5)/count-.5)
        g.bevel_box(x+dx,y,z,w/count-.004,.054,h-.004*sin(i*6),'heart' if i%4 else 'umber',.006)


def banner(g,x,y,top,w,h):
    beam(g,(x-w*.69,y,top+.018),(x+w*.69,y,top+.018),.031,'oldbrass')
    # The lappets fold down opposite sides of the central crease.
    for side in (-1,1):
        lip=[(x,y-.012,top),(x+side*w/2,y,top-.004),
             (x+side*w*.48,y-.015,top-h),(x,y-.043,top-h*.77)]
        g.rings([lip,[(u,v+.013,z) for u,v,z in lip]],'team')
        band=[(x+side*w*.43,y-.004,top-.01),(x+side*w*.47,y-.004,top-.01),
              (x+side*w*.45,y-.02,top-h*.94),(x+side*w*.414,y-.024,top-h*.91)]
        g.rings([band,[(u,v+.006,z) for u,v,z in band]],'oldbrass')
    for t in (-.34,0,.34):
        g.bevel_box(x+w*t,y,top-.018,.027,.048,.062,'oldbrass',.004)


def roof_slope(g,x0,x1,y0,y1,z0,z1,colors,rows,cols):
    """One solid roof bed with individually clipped, overlapping scale courses."""
    g.front([(x0,z0-.052),(x1,z1-.052),(x1,z1),(x0,z0)],y0,y1-y0,'char')
    for row in range(rows):
        t=row/rows; u=(row+1)/rows
        cuts=[0]+[(k+(.5 if row%2 else 1))/cols for k in range(cols)
                  if k+(.5 if row%2 else 1)<cols]+[1]
        for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
            low=y0+(y1-y0)*a+.002; high=y0+(y1-y0)*b-.002
            edge=.005+.004*(.5+.5*cos(i*5+row))
            def pt(at,yy,thick):
                return (x0+(x1-x0)*at,yy,z0+(z1-z0)*at+thick)
            poly=[(t-.005,low+.004),(t-.009,low+edge),
                  (t-.009,high-edge),(t-.003,high-.003),(u,high),(u,low)]
            loops=[[pt(q,v,d+(.018*(u-q)/(u-t) if d>0 else 0)) for q,v in poly]
                   for d in (.001,.010)]
            g.rings(loops,colors[(row*7+i*11+i//3)%len(colors)])
    for y in (y0-.006,y1+.006):
        beam(g,(x0,y,z0),(x1,y,z1),.057,'sawn')
    beam(g,(x0,y0,z0-.028),(x0,y1,z0-.028),.057,'heart')


def gable(g,x,y,w,d,eave,rise,colors,rows=7,cols=11):
    for side in (-1,1):
        roof_slope(g,x+side*w/2,x,y-d/2,y+d/2,eave,eave+rise,colors,rows,cols)
    n=max(3,round(d/.24))
    for i in range(n):
        lo=y+d*(i/n-.5); hi=lo+d/n-.006
        g.stick((x,lo,eave+rise+.012),(x,hi,eave+rise+.012),.069,
                colors[(i+2)%len(colors)],n=8)


def band_arc(g,x,y,z,r,width,lo,hi,tag,depth=.025,count=16):
    for i in range(count):
        a=lo+(hi-lo)*i/count; b=lo+(hi-lo)*(i+1)/count
        pts=[(x+rr*cos(t),z+rr*sin(t)) for t,rr in
             ((a,r),(b,r),(b,r-width),(a,r-width))]
        g.front(pts,y,depth,tag)


def smokestack(g,x,y,bottom,top,r):
    spun(g,x,y,[(bottom,r),(bottom+.043,r*1.08),(bottom+.077,r*.95),
                (top-.105,r*.94),(top-.094,r*1.06),(top-.068,r*1.04),
                (top-.015,r*.80),(top,r*.44),(top-.009,r*.35)],
         20,['soot','blued','soot','blued','blued','soot','blued','pit'])
    for i in range(10):
        a=i*tau/10
        p=(x+.952*r*cos(a),y+.952*r*sin(a),top-.14)
        q=(x+1.015*r*cos(a),y+1.015*r*sin(a),top-.14)
        g.stick(p,q,r*.18,'bolthead',n=7)
