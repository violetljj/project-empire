"""Castle age palace courts: the turquoise sultanate and the golden tetraconch."""
from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery
from civ6_details import face
from common_utils import export_glb, reset_scene
from gen_courts import tube
from generator_cli import generator_args, selected_assets
from m9c_eco_helpers import finish_building
from pbr_craft import SURFACES, SMOOTH
from royal_masonry import clipped, spun, place

SURFACES.update({'court glaze': (.22,.22,.30,.10,.32), 'gilded copper': (.28,.28,.44,.49,.35)})
SMOOTH.update(('court glaze','gilded copper'))
PAINT = {
    'lime':('ebd7b1','marble'), 'tufa':('cda773','masonry'), 'basalt':('7c6957','granite'),
    'sandwork':('d7ac7d','stone'), 'traves':('f0c890','stone'), 'jasper':('a75942','stone'),
    'tile':('087c80','court glaze'), 'tilelit':('0f8e8f','court glaze'), 'lagoon':('349ea9','court glaze'),
    'lapis':('294c6d','court glaze'), 'copper':('c7984d','gilded copper'), 'goldleaf':('edbd66','gilded copper'),
    'lightgold':('fad58b','gilded copper'), 'agedgold':('bb9156','gilded copper'), 'russet':('a95e47','masonry'),
    'redbrick':('b77657','masonry'), 'chalkband':('dfc4a1','masonry'), 'porphyry':('77525c','marble'),
    'purple':('68385a','cloth'), 'dusky':('4d4145','stone'), 'door':('825237','wood'), 'goldwood':('b07644','wood')
}
OASIS='town_center_desert_oasis_castle'
ROMAN='town_center_byzantine_med_castle'


def facade(g, poly, y, col):
    face(g,[(x,y,z) for x,z in poly],col,(0,-1,0))


def base(g, dark, floor):
    for z,w,h,tag,cut in ((0,3.86,.065,dark,.18),(.057,3.81,.058,'sandwork',.165),
                           (.105,3.75,.072,floor,.15)):
        clipped(g,0,0,z,w,w,h,tag,cut)


def arc_points(r, spring, rise, horseshoe, steps):
    start=-.38 if horseshoe else 0
    return [(r*cos(a),spring+rise*sin(a)) for a in
            (start+(pi-2*start)*j/steps for j in range(steps+1))]


def arch(g,x,y,z,r,spring,rise,band,depth,horseshoe=False,glazed=False):
    """The archivolt and its intrados enclose air; glazing is an optional inset panel."""
    n=12 if r>.31 else (6 if glazed else 8)
    inn=arc_points(r,z+spring,rise,horseshoe,n)
    out=arc_points(r+band,z+spring,rise+band,horseshoe,n)
    for j,(a,b,c,d) in enumerate(zip(inn,inn[1:],out[1:],out)):
        pts=[(x+u,yy,v) for yy in (y,y+depth) for u,v in (a,b,c,d)]
        tag='jasper' if horseshoe and j%2==0 else 'lime'
        g.solid(pts,[(0,1,2,3),(4,7,6,5),(0,4,5,1),(3,2,6,7)],tag)
    for s in (-1,1):
        k=0 if s==1 else -1
        a,b=inn[k],out[k]
        cx=x+(a[0]+b[0])*.5
        height=(a[1]+b[1])*.5-z
        g.box(cx,y+depth/2,z,band,depth,height,'tufa' if horseshoe else 'lime')
        g.box(cx,y+depth/2,z+height-.035,band+.026,depth+.026,.04,'goldleaf' if horseshoe else 'chalkband')
    if glazed:
        pts=[(x+inn[0][0],z)]+[(x+u,v) for u,v in inn]+[(x+inn[-1][0],z)]
        facade(g,pts,y+.016,'glasshoney')
        g.box(x,y+.008,z,.016,.012,spring+rise-.015,'door')
        g.box(x,y+.006,z+.57*spring,r*1.88,.014,.018,'door')


def stripe(g,x,y,z,w,d,h,n):
    g.box(x,y,z,w,d,h,'russet')
    for j in range(n):
        zz=z+(j+.31)*h/n
        clipped(g,x,y,zz,w+.014,d+.014,h/n*.32,'chalkband',.018)


def zellij(g, x, y, z, w, h, n):
    g.box(x,y,z,w,.025,h,'tile')
    for j in range(n):
        xx=x+w*((j+.5)/n-.5)
        r=min(w/n*.44,h*.42)
        facade(g,[(xx-r,z+h*.5),(xx,z+h*.5+r),(xx+r,z+h*.5),(xx,z+h*.5-r)],y-.014,'goldleaf')
        facade(g,[(xx-r*.58,z+h*.5),(xx,z+h*.5+r*.58),(xx+r*.58,z+h*.5),(xx,z+h*.5-r*.58)],y-.015,'lapis')


def entry_spandrels(g):
    # Face the solid corners above the arch with turquoise tile; the air passage
    # follows the actual curved intrados below the applied stone voussoirs.
    for side in (-1,1):
        lower=[(.765,.948)]+[(.666*cos(j*pi/16),.958+.611*sin(j*pi/16))
                              for j in range(9)]
        for (x1,z1),(x2,z2) in zip(lower,lower[1:]):
            facade(g,[(side*x1,z1),(side*x2,z2),(side*x2,1.574),(side*x1,1.574)],
                   -1.434,'tile')
        for cx,cz,r in ((.543,1.473,.059),(.684,1.294,.040),(.714,1.494,.027)):
            for radius,tag in ((r,'goldleaf'),(.63*r,'lapis')):
                poly=[(side*cx+radius*(1 if j%2==0 else .68)*cos(j*pi/8),
                       cz+radius*(1 if j%2==0 else .68)*sin(j*pi/8)) for j in range(16)]
                facade(g,poly,-1.436-(.002 if tag=='lapis' else 0),tag)


def drape(g,x,y,top,w,h,curtain=False,sgn=1):
    """Silk stripes curve around the tieback. Visible reverse carries the same livery."""
    rows=[]
    for t,sh in ((0,0),(.22,.13),(.48,.48),(.70,.80),(.76,.82),(1,.65)):
        cx=x+sgn*w*sh*.56 if curtain else x
        width=w*(1-.76*sh) if curtain else w
        row=[]
        for i in range(9):
            u=i/8
            hem=.07*h*(1-abs(2*u-1)) if not curtain else 0
            row.append((cx+width*(u-.5),y+.025*cos(u*4*pi+t*.65)-.027*sin(pi*t),
                        top-h*t+hem*t**4))
        rows.append(row)
    for j,(a,b) in enumerate(zip(rows,rows[1:])):
        for k in range(8):
            tint='goldleaf' if curtain and j==3 else 'team'
            face(g,[a[k],a[k+1],b[k+1],b[k]],tint,(0,-1,0))
            face(g,[a[k],a[k+1],b[k+1],b[k]],tint,(0,1,0))
    g.stick(rows[0][0],rows[0][-1],.023,'goldleaf',n=6)


def flag(g,x,y,z,sz):
    g.stick((x,y,z),(x,y,z+sz),.023,'goldleaf',n=6)
    spun(g,x,y,[(z+sz-.015,.032),(z+sz+.019,.041),(z+sz+.074,.003)],8,['copper','goldleaf'])
    for i in range(8):
        def f(j,v):
            t=j/8
            h=sz*(.25-.075*t)
            return (x+sz*.50*t,y+.082*sin(t*tau-.20)*t,z+sz-.03-v*h-.04*t+.04*t*sin(5*t))
        p=[f(i,0),f(i+1,0),f(i+1,1),f(i,1)]
        for normal in ((0,1,0),(0,-1,0)):
            face(g,p,'team',normal)


def fluted_shell(g,x,y,z,profile,sec,body,light,ribs,half=False):
    """Revolved meridian with subtle raised fluting and alternating seam highlights."""
    span=pi if half else tau
    n=sec+1 if half else sec
    rows=[]
    for h,r in profile:
        row=[]
        for j in range(n):
            a=pi+span*j/sec
            rr=r*(1+.010*sin(pi*j/(sec/ribs))**2)
            row.append((x+rr*cos(a),y+rr*sin(a),z+h))
        rows.append(row)
    for i,(r1,r2) in enumerate(zip(rows,rows[1:])):
        for j in range(sec):
            k=(j+1)%n
            mid=pi+span*(j+.5)/sec
            normal=(cos(mid),sin(mid),(profile[i][1]-profile[i+1][1])/
                    (profile[i+1][0]-profile[i][0]))
            face(g,[r1[j],r1[k],r2[k],r2[j]],light if (j//2)%6==3 else body,normal)
    for j in range(ribs+int(half)):
        a=pi+span*j/ribs
        seam=[]
        for h,r in profile:
            angle=min(.080,(.012 if not half else .010)/r)
            seam.append([(x+rr*cos(a+off),y+rr*sin(a+off),z+h+lift)
                         for off,rr,lift in ((-angle,r+.002,.002),(0,r+.009,.006),
                                             (angle,r+.002,.002))])
        for low,high in zip(seam,seam[1:]):
            for k in (0,1):
                face(g,[low[k],low[k+1],high[k+1],high[k]],'goldleaf',(cos(a),sin(a),.45))


def dome_profile(r,h):
    return [(h*sin(t*pi/2),max(.004,r*cos(t*pi/2))) for t in (0,.14,.29,.43,.57,.70,.82,.91,1)]


def round_windows(g,x,y,base_z,r,n,height,half=False):
    # The drum is polygonal. Seat the windows on the chord, not the invisible tangent circle.
    span=pi if half else tau
    for i in range(n):
        a=pi+span*(i+.5)/n
        rr=r*cos(span/(2*n))
        part=Joinery()
        width=r*sin(span/(2*n))*.72
        arch(part,0,-.020,0,width,height*.61,height*.30,.018,.024,glazed=True)
        place(g,part,x+rr*cos(a),y+rr*sin(a),base_z,a+pi/2)


def steps(g,x,y,z,w,count,run,rise,tag):
    for i in range(count):
        clipped(g,x,y+(i+.5)*run,z,w,run+.015,rise*(i+1),tag,.019)


def tower(g,x,y):
    rings=[(.18,.214),(.32,.222),(.37,.180),(.95,.177),(1.01,.191),(1.05,.163),
           (1.96,.135),(2.0,.159),(2.03,.129),(2.48,.120),(2.52,.150),
           (2.575,.177),(2.61,.211),(2.68,.211),(2.691,.116),(2.86,.113),
           (2.92,.138),(3.18,.018),(3.215,.01)]
    cols=['basalt','lime','tufa','lime','goldleaf','sandwork','goldleaf','lime','tufa','goldleaf',
          'lime','sandwork','lime','goldleaf','dusky','traves','tile','goldleaf']
    spun(g,x,y,rings,12,cols,pi/12)
    for j in range(8):
        a=tau*j/8
        p=Joinery()
        arch(p,0,0,0,.031,.12,.04,.012,.014,glazed=True)
        place(g,p,x+.123*cos(a),y+.123*sin(a),2.20,a+pi/2)
        for k in range(2):
            aa=a+k*pi/8
            g.pillar(x+.182*cos(aa),y+.182*sin(aa),2.675,.029,.025,.063,'traves',6)
    spun(g,x,y,[(3.175,.014),(3.204,.033),(3.245,.023),(3.30,.003)],8,['goldleaf']*3)


def oasis(g):
    from m18_w2_courts_landmarks_domed_oasis import build
    build(g)


def apse():
    g=Joinery()
    rad=.625
    def half(z, r):
        return [(r*cos(pi+pi*j/12),r*sin(pi+pi*j/12),z) for j in range(13)]
    g.rings([half(.177,rad),half(1.26,rad)],'russet')
    for z in (.29,.48,.67,.86,1.05,1.23):
        g.rings([half(z,rad+.008), half(z+.057,rad+.008)],'chalkband')
    g.rings([half(1.278,rad+.023),half(1.331,rad+.053)],'lime')
    for i in range(6):
        a=pi+(i+.5)*pi/6
        panel=Joinery()
        arch(panel,0,-.010,0,.111,.30,.123,.029,.032,glazed=True)
        place(g,panel,(rad+.010)*cos(a),(rad+.010)*sin(a),.76,a+pi/2)
    fluted_shell(g,0,0,1.327,dome_profile(.656,.502),24,'agedgold','copper',8,True)
    return g


def byzantium(g):
    from m18_w2_courts_landmarks_domed_roman import build
    build(g)


RECIPES={OASIS:oasis,ROMAN:byzantium}


def build(asset_id, directory):
    reset_scene()
    g=Joinery()
    RECIPES[asset_id](g)
    from m18_w2_courts_landmarks_domed import PAINT as finishes
    model=finish_building(g,asset_id,PAINT | finishes)
    model.data.calc_loop_triangles()
    tris=len(model.data.loop_triangles)
    print(f'[domed courts] {asset_id}: {tris:,} triangles', flush=True)
    low,high=(38000,54000) if asset_id == OASIS else (40000,56000)
    if not low <= tris <= high:
        raise ValueError(f'{asset_id} has {tris} triangles, expected {low}..{high}')
    directory.mkdir(parents=True, exist_ok=True)
    export_glb(str(directory/(asset_id+'.glb')),export_yup=True,export_tangents=True,export_vertex_color='ACTIVE')


if __name__=='__main__':
    out,only=generator_args(default_directory=Path(__file__).resolve().parents[2]/'client/public/assets/models/buildings')
    for asset in selected_assets(tuple(RECIPES),only,key=str):
        build(asset,out)
