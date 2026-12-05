"""Coopered oak casks, a guild chest and its dyed cover for the Aegis freight cart."""
from math import cos, sin, tau

from building_fittings import team_cloth
from mesh import box, mesh, plain, profile_z, tube


def barrel(x,y,z,r,h):
    oak=plain("Honey oak staves",(.34,.161,.063),.83)
    shade=plain("Smoke-darkened oak stave",(.241,.108,.046),.88)
    hoop=plain("Forged barrel hoops",(.13,.14,.13),.56,.55)
    top=plain("End grain of cask head",(.367,.217,.102),.89)
    stations=[(0,.80),(.07,.89),(.29,.986),(.54,1),(.76,.96),(.95,.85),(1,.82)]
    cask=profile_z("Bulged oak cask",[(r*rad,z+h*t) for t,rad in stations],oak,
                   center=(x,y),sides=12,cap=True)
    cask.data.materials.append(shade)
    cask.data.materials.append(top)
    for poly in cask.data.polygons:
        if poly.loop_total==12:
            poly.material_index=2
        elif min(poly.vertices)%12 in (1,5,8):
            poly.material_index=1
        poly.use_smooth=False
    for t0,t1,ra,rb in ((.07,.13,.89,.916),(.472,.522,.999,1),(.88,.94,.895,.855)):
        profile_z("Broad forged cask hoop",[(r*ra+.004,z+h*t0),(r*rb+.004,z+h*t1)],
                  hoop,center=(x,y),sides=12)
    for offset in (-.32,.32):
        reach=r*(.82**2-offset**2)**.5
        box("End-board seam",(x+r*offset,y,z+h+.001),(.004,2*reach,.002),shade,bevel=0)
    profile_z("Oak cask bung",[(r*.12,z+h+.001),(r*.12,z+h+.010)],shade,
              center=(x-r*.30,y+r*.24),sides=8,cap=True)


def cargo():
    iron=plain("Oil-black chest iron",(.091,.098,.10),.57,.52)
    vellum=plain("Woven linen heraldry",(.79,.704,.511),.92)
    grain=plain("Waxed oak merchant chest",(.282,.132,.059),.76)
    shadow=plain("Incised chest joinery",(.103,.057,.035),.92)
    team=team_cloth()
    # Coordinates refer to the baked, centered TASK-250 cart, with a .698-high bed.
    barrel(-.18,.59,.698,.206,.597)
    barrel(.211,.678,.698,.157,.451)
    box("Ironbound tally chest",(0,.076,.847),(.748,.457,.298),grain,bevel=.014)
    box("Overhanging lid",(0,.076,1.010),(.776,.476,.054),grain,bevel=.010)
    for xx in (-.291,.291):
        box("Strap over the chest lid",(xx,.076,1.038),(.047,.466,.006),iron,bevel=0)
        box("Hinge strap on chest front",(xx,-.155,.869),(.048,.008,.224),iron,bevel=0)
    box("Lock plate on chest front",(0,-.158,.935),(.092,.009,.084),iron,bevel=0)
    for h in (.797,.86):
        box("Long plank joint on chest",(0,-.156,h),(.727,.002,.007),shadow,bevel=0)
    # A broad dyed length of wool crosses the lid and falls over the two side rails.
    # The rest of the stake body stays open, revealing the unequal casks and wheels.
    xs=[-.481,-.477,-.391,-.350,.350,.391,.477,.481]
    heights=[.715,.980,1.029,1.048,1.048,1.029,.980,.715]
    yy=[-.132,-.010,.135,.277]
    verts=[]
    for k,(x,z) in enumerate(zip(xs,heights)):
        for j,y in enumerate(yy):
            tip=(-.045,.005,-.018,-.055)[j] if k in (0,7) else 0
            verts.append((x,y,z+tip))
    faces=[(4*i+j,4*(i+1)+j,4*(i+1)+j+1,4*i+j+1) for i in range(7) for j in range(3)]
    cloth=mesh("Wool in the merchant guild colours",verts,faces,team)
    for f in cloth.data.polygons:
        if (abs(f.center.x)>.47 and f.center.x*f.normal.x<0) or (abs(f.center.x)<=.47 and f.normal.z<0):
            f.flip()
    for side in (-1,1):
        x=side*.481
        # Cream chevrons worked into the hem. They leave the banner field unbroken above.
        for ya in (-.115,.062):
            marks=[(x+side*.001,ya,.785),(x+side*.001,ya+.080,.858),
                   (x+side*.001,ya+.157,.785),(x+side*.001,ya+.157,.813),
                   (x+side*.001,ya+.080,.889),(x+side*.001,ya,.813)]
            patch=mesh("Undyed guild chevron",marks,[(0,1,4,5),(1,2,3,4)],vellum)
            for f in patch.data.polygons:
                if f.normal.x*side<0:f.flip()
    for y in (-.107,.252):
        tube("Woven selvage over the folded wool",[(x,y,z+.003) for x,z in zip(xs[1:7],heights[1:7])],
             .004,vellum,sides=4)
