"""Hand-cut thatch, well furniture and corbelled towers for the two royal landmarks."""

from math import cos, pi, sin, tau

from building_craft import Joinery
from royal_masonry import clipped, crest_banner, lancet, place, roof_panels, spun


# Pigment carries the local paint and contact shadows; this selects the surface relief.
SURFACES = {
    'wood': 'wood oak sap dark', 'cloth': 'oxblood linen',
    'team': 'team', 'thatch': 'straw strawshade wheat rush', 'rope': 'cord',
    'stone': 'dusk ashlar creamstone mossstone lightstone stone slate', 'masonry': 'mortar',
    'shingle': 'slateblue shale lead tile red ember', 'bronze': 'bronze brass',
    'steel': 'iron metal', 'plaster': 'plaster', 'earth': 'grass soil path lichen leaf',
    'amber': 'window glass',
}
PROFILE = {name: surface for surface, names in SURFACES.items() for name in names.split()}


def thatched_hall(g, x, y):
    """The eave billows, the gable ridge sweeps up, and each reed bundle has a cut lip."""
    w, d, z, rise = 1.8, 1.93, 1.24, .82
    fy = y - d / 2
    clipped(g, x,y,.082,w+.07,d+.07,.17,'mossstone',.055)
    g.box(x,y,.23,w-.06,d-.07,1.02,'oak')
    for side in (-1,1):
        xx = x+side*(w/2-.027)
        for row in range(7):
            level = .291+row*.133
            g.stick((xx,fy-.04,level),(xx,fy+d+.04,level+.012*sin(row)),.153,
                    'oak' if row%3 else 'wood',.141,n=8,squash=.91)
        for py in (fy+.05,y,fy+d-.05):
            g.stick((xx+side*.009,py,.24),(xx+side*.04,py,z+.015),.113,'wood',n=6)
    for end in (-1,1):
        yy = y+end*d/2
        g.front([(x-.898,z-.01),(x+.898,z-.01),(x,z+rise+.015)],yy-.022,.045,'sap')
        for i in range(-6,7):
            at = x+i*.128
            height = rise*(1-abs(i*.128)/.90)
            g.box(at,yy+end*.038,z-.006,.118,.023,max(.015,height-.025),
                  ('oak','sap','oak','wood')[i%4])
        for k in (-1,1):
            g.stick((x+k*.81,yy+end*.067,z-.025),(x,yy+end*.067,z+rise-.017),
                    .084,'wood',n=6)
        g.stick((x-.86,yy+end*.06,z+.035),(x+.86,yy+end*.06,z+.035),.112,'wood',n=6)

    for side in (-1,1):
        def plane(t, along, loft):
            # t increases towards the gutter. The ridge turns up slightly at the gable ends.
            zz = z+rise*(1-t)+.068*sin(pi*t)+.095*(1-t)**2*abs(along)**3
            return (x+side*(1.035*t+.017*loft), y+along*1.072, zz+loft)

        core = [plane(0,-1,0),plane(0,1,0),plane(1,1,0),plane(1,-1,0)]
        g.solid(core+[(a,b,c-.09) for a,b,c in core],
                [(0,1,2,3),(0,3,7,4),(2,1,5,6),(3,2,6,7),(4,7,6,5)],'strawshade')
        for row in range(6):
            segments = 18
            cuts = [-1] + [-1+2*(j+(.48 if row%2 else 0))/segments for j in range(segments+1)
                           if 0 < j+(.48 if row%2 else 0) < segments] + [1]
            for col, (a,b) in enumerate(zip(cuts,cuts[1:])):
                h = (row*17+col*23+(side+1)*3)%19
                top, toe = row/6, (row+1)/6+.014*sin(h*1.8)
                mid = (a+b)/2
                roots = [plane(top,a,.061),plane(top,mid,.069),plane(top,b,.061)]
                lip = [plane(toe,a,.049),plane(toe+.023,mid,.084),plane(toe-.006,b,.048)]
                under = [(px,py,pz-.044) for px,py,pz in lip]
                straw = ('straw','wheat','straw','strawshade','straw')[h%5]
                g.solid(roots+lip+under,[(0,1,4,3),(1,2,5,4),(3,4,7,6),(4,5,8,7)],
                        [straw,'wheat' if h%5==0 else straw,'rush','strawshade'])
                # Four or five broken stems break up the outer silhouette of each eave.
                if row==5:
                    for j in range(4):
                        s = a+(b-a)*(j+.5)/4
                        p,q = plane(toe-.035,s-.008,.052),plane(toe-.034,s+.008,.053)
                        r = plane(toe+.050+.018*sin(j+h),s+.009*sin(h),-.007)
                        g.solid([p,q,r],[(0,1,2)],'rush' if j%3==0 else 'wheat')
        for yy in (-.78,-.25,.26,.78):
            track = [plane(t,yy+.004*sin(8*t),.081) for t in (0,.20,.41,.61,.80,.99)]
            for a,b in zip(track, track[1:]):
                g.stick(a,b,.024,'cord',n=5)
    # The ridge cap is dressed straw, secured with crossed hazel spars.
    for i in range(15):
        u=(i-7)/7
        yy = y+u*.996
        high = z+rise+.073+.09*abs(u)**3
        for side in (-1,1):
            g.stick((x-side*.025,yy-.061,high+.046),
                    (x+side*.166,yy+.046,high-.117),.024,'oak',n=5)


def carved_gatepost(g,x,y):
    spun(g,x,y,[(.084,.082),(.12,.092),(.19,.069),(.44,.061),(.47,.082),
                (.52,.079),(.57,.057),(.62,.074),(.71,.009)],8,
         ['wood','oak','wood','oak','sap','wood','oak','sap'])


def lamp(g,x,y,z):
    """A broad amber pane behind four iron corners, below a pitched copper hood."""
    g.stick((x,y+.12,z+.17),(x,y,z+.21),.033,'iron')
    g.stick((x,y,z+.21),(x,y,z+.128),.017,'iron',n=5)
    spun(g,x,y,[(z-.096,.035),(z-.076,.072),(z-.054,.067),(z+.062,.078),
                (z+.065,.093),(z+.112,.048),(z+.135,.021)],4,
         ['bronze','iron','glass','iron','bronze','brass'],pi/4)
    for i in range(4):
        a=pi/4+i*pi/2
        g.stick((x+.065*cos(a),y+.065*sin(a),z-.063),
                (x+.075*cos(a),y+.075*sin(a),z+.073),.012,'iron')


def stone_well(g,x,y):
    """Open bonded ring stones surround a visible water surface and suspended bucket."""
    g.pillar(x,y,.09,.209,.209,.069,'dusk',16)
    for row in range(3):
        n = 11
        for i in range(n):
            a = tau*(i+.47*(row%2))/n
            b = a+tau/n
            r = (.251,.239,.264)[row]
            bottom = .091+row*.086
            outline=[(x+rr*cos(t),y+rr*sin(t)) for rr,t in
                     ((r,a+.009),(r,b-.009),(.165,b-.009),(.165,a+.009))]
            g.horizontal(outline,bottom,.080,'creamstone' if row==2 else ('ashlar','stone','mossstone')[i%3])
    for sign in (-1,1):
        g.stick((x+sign*.23,y,.27),(x+sign*.22,y,.98),.068,'wood',n=6)
        g.stick((x+sign*.222,y,.72),(x+sign*.10,y,.92),.046,'oak',n=5)
    roof_panels(g,x,y,.90,.70,.53,.25,'slate')
    g.stick((x-.292,y,.699),(x+.292,y,.699),.055,'oak',n=8)
    g.stick((x+.292,y,.699),(x+.292,y-.095,.636),.026,'iron')
    g.stick((x+.275,y-.095,.636),(x+.353,y-.095,.636),.027,'oak',n=6)
    g.stick((x,y,.702),(x,y,.364),.014,'cord',n=5)
    spun(g,x,y,[(.258,.052),(.269,.063),(.357,.076),(.365,.078)],9,['iron','oak','iron'])


def tower(g,x,y,h):
    """A battered drum with a projecting corbel gallery and coursed, swept slate cap."""
    z,r,n = .083,.345,14
    spun(g,x,y,[(z,r*1.19),(z+.10,r*1.16),(z+.34,r),(h-.32,r*.935),
                (h-.28,r*.99),(h-.23,r*.98),(h-.11,r*1.15),(h,r*1.16)],n,
         ['mossstone','ashlar','stone','creamstone','ashlar','mortar','creamstone'],pi/n)
    for i in range(n):
        a=tau*i/n
        corbel=Joinery()
        corbel.front([(-.051,0),(.051,0),(.060,.17),(-.060,.17)],-.048,.084,'ashlar')
        place(g,corbel,x+sin(a)*r*.97,y-cos(a)*r*.97,h-.254,a)
    for i in range(4):
        a=i*pi/2
        niche=Joinery()
        niche.front([(-.041,0),(.041,0),(.035,.20),(0,.24),(-.035,.20)],0,.017,'dusk')
        for side in (-1,1):
            niche.front([(side*.039,-.009),(side*.067,-.021),(side*.062,.201),(side*.035,.207)],
                        -.013,.037,'ashlar')
        place(g,niche,x+sin(a)*r*.952,y-cos(a)*r*.952,h*.57,a)
    # Dark underside, overlapping slate courses with a lifted rib and a scalloped toe.
    heights = (0,.13,.31,.53,.77,.94)
    radii = (1.29,1.01,.80,.53,.27,.064)
    for row in range(5):
        r0,r1 = radii[row]*r,radii[row+1]*r
        for i in range(n):
            a=tau*i/n; b=tau*(i+1)/n
            def point(angle,rad,height):
                return x+rad*cos(angle), y+rad*sin(angle), h+height
            toe=heights[row]
            rim=[point(a,r0,toe),point((a+b)/2,r0+.005,toe-.017),point(b,r0,toe)]
            pts=rim+[point(b,r1-.012,heights[row+1]),point(a,r1-.012,heights[row+1])]
            pts.extend((px,py,pz-.029) for px,py,pz in rim)
            shade=('slateblue','lead','slateblue','shale')[(i+row*3)%4]
            g.solid(pts,[(0,1,3,4),(1,2,3),(0,5,6,1),(1,6,7,2)],[shade,shade,'lead','lead'])
    spun(g,x,y,[(h+.89,.029),(h+.94,.041),(h+.963,.067),(h+.995,.077),
                (h+1.034,.055),(h+1.051,.028),(h+1.19,.005)],12,
         ['bronze','brass','brass','brass','brass','bronze'])


def keep_crown(g, x, y):
    # Rows of deep, outward-stepping brackets cast individual shadows under the parapet.
    for side,(length,offset) in enumerate(((1.52,.667),(1.17,.805),(1.52,.667),(1.17,.805))):
        local=Joinery()
        for i in range(7):
            xx=length*(i/6-.5)*.90
            for step in range(3):
                clipped(local,xx,-step*.024,step*.071,.102+.014*step,.094+step*.046,
                        .083,'ashlar' if step<2 else 'creamstone',.012)
        a=side*pi/2
        place(g,local,x+sin(a)*offset,y-cos(a)*offset,2.095,a)
    # A leaded roof rises inside the fighting platform; its parapet remains open.
    clipped(g,x,y,2.51,1.25,.88,.17,'ashlar')
    roof_panels(g,x,y,2.67,1.36,1.03,.60,'slate')
    for sx in (-1,1):
        xx=x+sx*.44
        dormer=Joinery()
        dormer.front([(-.101,0),(.101,0),(.101,.18),(0,.29),(-.101,.18)],0,.20,'ashlar')
        lancet(dormer,0,-.012,.034,.12,.177)
        for sign in (-1,1):
            dormer.stick((sign*.116,-.016,.174),(0,-.016,.304),.035,'lead')
        place(g,dormer,xx,y-.377,2.739)
    for side in (-1,1):
        wy=y+side*.33
        local=Joinery()
        lancet(local,0,0,.0,.254,.63,'creamstone',True)
        place(g,local,x+.806,wy,1.37,pi/2)
    crest_banner(g,x+.51,y-.70,1.45,.27,.83)
