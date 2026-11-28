"""Harbour miniatures and ship dispatch. The command-line directory is the models root."""
from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from mathutils import Vector
from building_craft import Joinery
from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from m9c_eco_helpers import finish_building
from m18_w2_frontier_wildlife_harbor_craft import HARBOR_PAINT
from m18_w2_frontier_wildlife_harbor_dock import dock
from m18_w2_frontier_wildlife_harbor_fort import harbor_fort


PAINT = {
    'tide': ('696e62', 'granite'), 'weed': ('75785d', 'stone'),
    'salt': ('c7b89e', 'stone'), 'sandstone': ('c1a17e', 'stone'),
    'ocher': ('b59672', 'stone'), 'pearl': ('e4cfaa', 'stone'),
    'seaash': ('ab9c89', 'stone'), 'ironwood': ('534837', 'bark'),
    'tar': ('493c36', 'wood'), 'lumber': ('b58857', 'wood'),
    'drift': ('c29b6e', 'wood'), 'washed': ('967756', 'wood'),
    'copper': ('9e7149', 'bronze'), 'reed': ('cfb684', 'rope'),
    'oldnet': ('977c58', 'rope'), 'brine': ('42696c', 'shingle'),
    'seaslate': ('627c80', 'shingle'), 'wave': ('4f737c', 'shingle'),
}


# The M18 hulls use -Y forward, with the waterline keel at z=0.
from m11_shipyard import Hull, OPEN, beam, box, keg, mast, ring, rope, sheet
from m11_ships import shields, stern_gallery, stern_lamp


class ShipMould(Hull):
    """Retain the classic station offsets used by fittings on all ten M11 ships."""
    def __init__(self, brush, halfbeam, depth, stern):
        self.b, self.halfbeam, self.depth, self.stern = brush, halfbeam, depth, stern


def carvel_hull(mesh, halfbeam, depth, stern=.18, open_boat=False, dark=False):
    """A full hull loft with caulked plank lips, scarfs, frames and deck seams."""
    b = mesh.brush('Hull')
    mould = ShipMould(b,halfbeam,depth,stern)
    def point(y, t, side, inset=0):
        # Full bilges narrow steeply into the keel and roll in slightly at the sheer.
        w = mould.width(y) * (.09+.94*sin(pi*t*.545)**.68)
        rocker = .074*abs(y)**2.45
        return Vector((side*max(.002,w-inset),y,rocker+(mould.sheer(y)-rocker)*t))
    levels = 9
    stations=[-1+i/16 for i in range(33)]
    for side in (-1,1):
        # A continuous tarred skin seals the seams of the individual strakes.
        backing=[[point(y,k/levels,side,.008) for y in stations] for k in range(levels+1)]
        sheet(b,backing if side<0 else backing[::-1],'keel')
        for row in range(levels):
            lo,hi = row/levels,(row+1)/levels
            breaks = sorted({-1,1,*[v for j in range(5) if -1<(v:=-.99+j*.46+.12*(row%3))<1]})
            for j,(a,c) in enumerate(zip(breaks,breaks[1:])):
                start,end=a+.0006,c-.0006
                n=max(1,round((c-a)*16))
                col=('wale','keel','strake','teak')[(row+j*3)%4]
                if dark: col=('tar','keel','slate','wale')[(row+j*3)%4]
                if row==levels-1: col='honey'
                # The chine is stepped along each plank, not painted on a slab.
                loops=[]
                for i in range(n+1):
                    y=start+(end-start)*i/n
                    loops.append([point(y,lo+.002,side,.001),point(y,lo+.009,side,-.005),
                                  point(y,hi-.003,side,-.003),point(y,hi,side,.006)])
                b.sections(loops,col)
        for row,rad,tag in ((.56,.009,'keel'),(.84,.012,'honey'),(.985,.014,'wale')):
            points=[point(-1+i/12,row,side,-.009) for i in range(25)]
            for a,c in zip(points,points[1:]): b.rod(a,c,rad,rad,tag,6,OPEN)
        for k in range(23):
            y=-.94+.0854*k
            pts=[point(y,t,side,.008) for t in ((.32,.48,.66,.82,.99) if open_boat else (.74,.86,.99))]
            for a,c in zip(pts,pts[1:]): b.rod(a,c,.013,.013,'keel',6,OPEN)
            for level in (.51,.78,.927):
                x,yy,z=point(y,level,side,-.004)
                b.jewel((x,yy,z),(.005,.006,.006),'bronze' if not dark else 'iron')
    for y in (-1,1):
        outline=[point(y,i/9,-1) for i in range(10)]+[point(y,i/9,1) for i in range(9,-1,-1)]
        b.plate(outline,(0,.014,0),'wale')
        beam(b,(0,y*.981,.070),(0,y*1.02,mould.sheer(y)+.042),.029,'teak',.021,9)
    sheet(b,[[point(y,0,side) for side in (1,-1)] for y in stations],'keel')
    sheet(b,[[(-mould.width(y)*.952,y,mould.floor(y,open_boat)-.004),
              (mould.width(y)*.952,y,mould.floor(y,open_boat)-.004)] for y in stations],'keel')
    # Spiled deck boards meet the sides of the curved hull without overhang.
    across=12 if halfbeam>.29 else 9
    for k in range(across):
        x0=-.949+1.898*k/across; x1=x0+1.898/across-.008
        for a,c in ((-1,-.28+.13*(k%4)),(-.28+.13*(k%4),1)):
            def deck(y,u):
                return (u*mould.width(y),y,mould.floor(y,open_boat)+.014*(1-u*u))
            ys=[a+.001+(c-a-.002)*i/9 for i in range(10)]
            sheet(b,[[deck(y,x0),deck(y,x1)] for y in ys],('deck','teak','honey')[(k%5)//2])
    return mould


def standing_rigging(mesh,y,top,beam_width,deck_z,spread=.13):
    """Shrouds on turned deadeyes, translucent open ratlines and belaying tackle."""
    b=mesh.brush('Hull')
    for side in (-1,1):
        at=Vector((side*.013,y,top))
        foot=side*beam_width
        for dy in (-spread,0,spread):
            lo=Vector((foot,y+dy,deck_z+.04))
            b.rod(at,lo,.0045,.0065,'line',6,OPEN)
            b.rod((foot-.009,y+dy,deck_z+.032),(foot+.009,y+dy,deck_z+.032),.019,.019,'keel',10)
            for dy2 in (-.010,0,.010):
                b.rod((foot,y+dy+dy2,deck_z+.030),(foot,y+dy+dy2,deck_z-.009),
                      .0028,.0028,'rope',5,OPEN)
        for j in range(1,12):
            t=j/13
            a=Vector((foot,y-spread,deck_z+.04)).lerp(at,t)
            c=Vector((foot,y+spread,deck_z+.04)).lerp(at,t)
            b.rod(a,c,.003,.003,'rope',5,OPEN)


def canvas(mesh, name, y, foot, top, width, height, style, topsail=False):
    b=mast(mesh,name,y,foot,top,min(.33,width*.40),.028 if width<.8 else .035)
    def p(u,v,upper=False):
        # Gores, belly and scalloped edges all deform with the original sail bone.
        ripple=sin(12*pi*u)*.014*sin(pi*v)
        if style in ('square','standard'):
            span=width*(.55 if upper else 1)*(.88+.12*v)
            x=(u-.5)*span
            z=(top+.04+height*.47*v if upper else top-height*(1-v))
            z+=.045*(2*u-1)**2*(1-v)-.019*sin(u*pi*7)**2*(1-v)
            return Vector((x,y+.26*x-(.105 if upper else .16)*sin(pi*u)*sin(pi*v)-ripple,z))
        # One edge is hoisted up the mast. The foot sweeps aft.
        reach=width*(1-.979*v)
        return Vector((.24*u*reach+.035*sin(pi*u)*sin(pi*v)+ripple,
                       y+u*reach,foot+.10+height*v+.075*u*(1-v)-.031*sin(pi*u)*(1-v)))
    for high in ((False,True) if topsail else (False,)):
        for k in range(16):
            for j in range(8):
                if style=='square':
                    tag='team' if (3<=j<=4 if name=='Great square' else 6<=k<=8) else 'cream'
                elif style=='galley': tag='team' if 4<=k<=11 else 'cream'
                elif style=='fire': tag='wine' if k//3%2==0 else 'team'
                elif style=='raft': tag='team' if k<6 and j>=3 else 'canvas_ocher'
                else: tag='team' if j==0 else 'cream'
                sheet(b,[[p(u/16,v/8,high) for u in (k,k+1)] for v in (j,j+1)],tag)
        # Taped hems, vertical felled canvas seams, reef-point tails and gaskets.
        for k in range(0,17,2):
            pts=[p(k/16,v/6,high) for v in range(7)]
            for a,c in zip(pts,pts[1:]): b.rod(a,c,.0028,.0028,'rope',5,OPEN)
        for v in (0,1):
            pts=[p(k/16,v,high) for k in range(17)]
            for a,c in zip(pts,pts[1:]): b.rod(a,c,.005,.005,'rope',5,OPEN)
        for k in range(1,12):
            a=p(k/12,.42,high); b.rod(a,a+Vector((.007,-.007,-.028)),.003,.0018,'line',5)
        if style=='square': a,c=p(-.055,1,high),p(1.055,1,high)
        else: a,c=p(0,1),p(1,0)
        beam(b,a,c,.015 if high else .019,'honey',.010 if high else .014,10)
        if name=='Great square':
            diamond=[p(u,v) for u,v in ((.5,.41),(.564,.52),(.5,.626),(.436,.52))]
            b.plate([q+Vector((0,-.012,0)) for q in diamond],(0,.004,0),'cream')
    peak=top+(.54*height if topsail else .04)
    beam(b,(0,y,top-.02),(0,y,peak+.06),.012,'honey',.007,8)
    for k in range(5):
        def flag(t,d): return (.042*sin(t*tau),y+.23*t,peak+.056-.043*t-d*(1-.79*t)*.084)
        sheet(b,[[flag(t/5,d) for t in (k,k+1)] for d in (0,1)],'team')
    return b


def rope_coil(b,x,y,z,r,turns=5):
    points=[]
    for i in range(turns*22+1):
        t=i/22; a=t*tau; rad=r*(1-.72*t/turns)
        points.append((x+rad*cos(a),y+.78*rad*sin(a),z+.002*t))
    for a,c in zip(points,points[1:]): b.rod(a,c,.004,.004,'rope',5,OPEN)


def cask_staves(b,x,y,z,r,h):
    for k in range(16):
        a,c=k*tau/16+.004,(k+1)*tau/16-.004
        levels=[(z+h*t,r*s) for t,s in ((0,.78),(.14,.91),(.38,1),(.62,1),(.86,.91),(1,.78))]
        rows=[[(x+rad*cos(t),y+rad*sin(t),zz) for t in (a,(a+c)/2,c)] for zz,rad in levels]
        sheet(b,rows,('wale','strake','teak','honey')[(k*7)%4])
    for t,s in ((.12,.90),(.27,.97),(.72,.97),(.88,.90)):
        ring(b,x,y,z+h*t,r*s,.006,'iron',24)
    b.loft([(x,y,z+h-.006,.79*r,.79*r),(x,y,z+h,.775*r,.775*r)],'teak',24)
    for k in (-1,0,1):
        yy=k*r*.31; xx=(max(0,(r*.74)**2-yy**2))**.5
        b.rod((x-xx,y+yy,z+h+.001),(x+xx,y+yy,z+h+.001),.002,.002,'keel',5,OPEN)


def dressing(mesh,h,y,qty=1):
    b=mesh.brush('Hull'); z=h.floor(y)
    for side in (-1,1):
        x=side*h.width(y)*.72
        for j in range(qty):
            yy=y+j*.11
            box(b,x,yy,z+.021,.034,.047,.050,'teak')
            b.rod((x-.037,yy,z+.052),(x+.037,yy,z+.052),.012,.012,'honey',8)
    rope_coil(b,h.width(y)*.34,y,z+.019,.070)


def fishing_fittings(mesh,h):
    b=mesh.brush('Hull')
    for y in (-.69,-.22,.30,.67):
        box(b,0,y,h.sheer(y)-.077,h.width(y)*1.80,.085,.028,'honey')
    for i,(x,y) in enumerate(((-.10,-.43),(.105,-.46))):
        z=h.floor(y,True)
        keg(b,x,y,z,.086,.128,True)
        for j in range(5):
            yy=y+(j-2)*.018
            b.loft([(x,yy,z+.118,.042,.011),(x,yy,z+.135,.051,.010),(x,yy,z+.142,.031,.007)],'silver',10)
            b.plate([(x+.037,yy,z+.132),(x+.067,yy-.009,z+.145),(x+.068,yy+.009,z+.146)],(0,0,.005),'silver')
    a=Vector((.03,.54,.36)); c=Vector((.35,1.02,.70))
    beam(b,a,c,.022,'honey',.013,9)
    def net(u,v):
        return (.09+.26*u+.045*sin(pi*v),.66+.36*u-.034*v,.39+.31*u-v*(.023+.25*sin(pi*u)))
    for j in range(8):
        for k in range(12):
            for s in (0,1):
                a,c=net((k+s)/12,j/8),net((k+1-s)/12,(j+1)/8)
                b.rod(a,c,.0028,.0028,'line',4,OPEN)
    for k in range(9):
        x,y,z=net(k/8,0); b.jewel((x,y,z),(.014,.019,.011),'honey')
    rope_coil(b,-.106,.45,h.floor(.45,True)+.02,.082)


def sweeps(mesh,h,count,reach):
    for s in (-1,1):
        name='Oars port' if s<0 else 'Oars starboard'
        mesh.bone(name,(s*.20,0,.225),'Hull'); b=mesh.brush(name)
        for i in range(count):
            y=-.72+i*1.36/(count-1)
            a=(s*(h.width(y)-.04),y,h.sheer(y)-.005); c=(s*reach,y+.14,.039)
            end=Vector(a).lerp(Vector(c),.83)
            b.rod(a,end,.011,.009,'honey',8)
            b.plate([end+Vector((0,-.012,.002)),(c[0],c[1]-.022,.02),
                     (c[0]+s*.025,c[1]+.009,.018),end+Vector((0,.012,.012))],(0,0,.009),'teak')
            b.rod((a[0],y-.018,a[2]-.016),(a[0],y-.018,a[2]+.028),.008,.006,'bronze',7)


def floating_timber(mesh):
    b=mesh.brush('Hull')
    for k in range(7):
        x=(k-3)*.118; L=.91+.034*(k*5%4)
        loops=[[(x+r*cos(t*tau/18),y,.075+r*sin(t*tau/18)) for t in range(18)]
               for y,r in ((-L,.054),(-L+.018,.067),(-.72,.070),(.21,.069),(L-.02,.064),(L,.057))]
        b.sections(loops,'wale' if k%3 else 'barkwood')
        for s in (-1,1):
            for gy in range(2):
                r=.025+.015*gy
                for j in range(18):
                    a=j*tau/18;c=(j+1)*tau/18
                    b.rod((x+r*cos(a),s*(L+.001),.075+r*sin(a)),(x+r*cos(c),s*(L+.001),.075+r*sin(c)),
                          .002,.002,'keel',4,OPEN)
    for k in range(14):
        y=-.83+k*.126; box(b,0,y,.162,.78,.119,.033,'deck' if k%3 else 'honey')
    for y in (-.76,.72):
        box(b,0,y,.205,.88,.089,.062,'teak')
        for s in (-1,1):
            for j in range(6):
                yy=y+(j-2.5)*.013
                pts=[(s*x,yy,z) for x,z in ((.30,.240),(.429,.240),(.458,.193),(.457,.075),(.406,.011),(.342,.008))]
                for a,c in zip(pts,pts[1:]): b.rod(a,c,.007,.007,'rope',7,OPEN)
    for s in (-1,1):
        for j in range(4):
            cask_staves(b,s*.191,-.46+.316*j,.181,.113,.237)
    canvas(mesh,'Standard',-.66,.18,1.02,1.25,.715,'raft')
    standing_rigging(mesh,-.66,.91,.36,.202,.11)
    rope_coil(b,-.13,-.79,.237,.066)


def gilded_prow(b,y,z,size):
    """A gilt lion bust with a carved brow, a tiered mane and swept cheek scrolls."""
    def pt(x,yy,zz): return (x*size,y+yy*size,z+zz*size)
    for yy,zz,rx,ry,rz in ((0,0,.088,.11,.108),(-.036,.084,.10,.116,.087),(-.134,.060,.066,.082,.040)):
        b.loft([(*pt(0,yy,zz+t*rz),rx*s*size,ry*s*size) for t,s in ((-.94,.48),(-.54,.86),(0,1),(.69,.80),(1,.31))],'gilt',16)
    for s in (-1,1):
        b.jewel(pt(s*.079,-.111,.102),(.009*size,.014*size,.008*size),'tar')
        beam(b,pt(s*.052,-.121,.115),pt(s*.096,-.073,.125),.013*size,'gilt',.009*size,8)
        for j in range(7):
            a=j*pi/9-.6
            start=pt(s*.082,.02+.066*cos(a),.065+.092*sin(a))
            mid=pt(s*.098,.03+.108*cos(a),.035+.127*sin(a))
            end=pt(s*.072,.03+.147*cos(a),.021+.137*sin(a))
            b.rod(start,mid,.024*size,.022*size,'bronze' if j%3==0 else 'gilt',9,OPEN)
            b.rod(mid,end,.022*size,.002*size,'gilt',9)
        ribbon=[pt(s*x,yy,zz) for x,yy,zz in ((.02,-.25,-.081),(.066,-.14,-.061),(.097,-.02,-.027),(.105,.07,-.034),(.099,.14,-.043),(.08,.20,-.018))]
        for a,c in zip(ribbon,ribbon[1:]): b.rod(a,c,.011*size,.009*size,'gilt',8)
    b.plate([pt(0,-.238,-.08),pt(0,-.16,-.008),pt(0,-.075,.007),pt(0,.070,-.022),pt(0,.15,-.076),
             pt(0,-.06,-.093)],(.10*size,0,0),'bronze')


def grating(b,y,z,width,length):
    box(b,0,y,z,width+.018,length+.018,.024,'keel')
    for k in range(11):
        box(b,width*(k/10-.5),y,z+.030,.010,length,.010,'teak')
    for k in range(8):
        box(b,0,y+length*(k/7-.5),z+.034,width,.012,.009,'honey')


def build_ship(asset_id,outdir):
    from common_utils import make_pbr_material
    from m11_ships import fit_footprint, sail_motion, SHIP_FOOTPRINTS
    from m11_shipyard import paint, PAINT as pigments
    from pbr_craft import finish_pbr
    from unit_mesh import UnitMesh
    reset_scene()
    mesh=UnitMesh(asset_id); mesh.bone('Hull',(0,0,.11)); paint(mesh)
    mesh.palette['canvas_ocher']=make_pbr_material('Saffron canvas',(.49,.32,.12,1))
    mesh.palette['barkwood']=make_pbr_material('Raft bark',(.20,.13,.074,1))
    b=mesh.brush('Hull')
    if asset_id=='demolition_raft':
        floating_timber(mesh)
    else:
        w,depth,stern={'fishing_boat':(.34,.29,.09),'transport_ship':(.38,.35,.57),'war_galley':(.255,.275,.38),
                       'fire_ship':(.277,.284,.34),'cannon_galleon':(.32,.48,.76)}[asset_id]
        h=carvel_hull(mesh,w,depth,stern,asset_id=='fishing_boat',asset_id=='fire_ship')
        if asset_id=='fishing_boat':
            canvas(mesh,'Lateen',-.32,.21,1.24,.99,.915,'fishing'); fishing_fittings(mesh,h)
            standing_rigging(mesh,-.32,1.12,w*.86,.29,.09)
        elif asset_id=='transport_ship':
            stern_gallery(b,h,.48,.99,.60,.23)
            shields(b,h,[-.70,-.39,-.03,.32,.64],.065,True)
            grating(b,.18,h.floor(.18)+.012,.20,.25)
            canvas(mesh,'Great square',-.13,.32,1.49,1.02,.70,'square')
            standing_rigging(mesh,-.13,1.43,w,.36); dressing(mesh,h,.18)
            for s in (-1,1): cask_staves(b,s*.15,-.52,h.floor(-.52),.091,.183)
            for y in (-.04,.15): box(b,.19,y,.36,.15,.16,.12,'teak')
        elif asset_id in ('war_galley','fire_ship'):
            fire=asset_id=='fire_ship'
            canvas(mesh,'Lateen',-.29,.26,1.28,1.12,.91,'fire' if fire else 'galley')
            if fire: canvas(mesh,'Aft lateen',.53,.29,.92,.36,.49,'fire')
            standing_rigging(mesh,-.29,1.19,w,.30,.11); sweeps(mesh,h,11 if fire else 15,.56)
            if fire: gilded_prow(b,-.975,.424,.90)
            else:
                b.loft([(0,-.96,.25,.053,.07),(0,-1.0,.41,.046,.062),(0,-1.02,.51,.032,.044),
                        (0,-1.06,.54,.044,.071),(0,-1.09,.57,.039,.066)],'gilt',16)
                b.plate([(0,-1.05,.582),(0,-1.14,.573),(0,-1.219,.522),(0,-1.23,.482),(0,-1.146,.523)],(.058,0,0),'gilt')
                shields(b,h,[-.76+i*.14 for i in range(12)],.055)
            for k in range(10):
                y=-.64+k*.133
                box(b,0,y,h.sheer(y)-.020,h.width(y)*1.65,.029,.024,'teak')
            for s in (-1,1):
                for y in (.54,.79): beam(b,(s*.145,y,.29),(s*.145,y,.54),.014,'honey',sides=8)
            sheet(b,[[(u*.165,y,.54+.052*(1-u*u)) for u in (-1,-.5,0,.5,1)] for y in (.48,.67,.88)],'wine')
            dressing(mesh,h,.22)
        else:
            for y,z in ((.42,.65),(.61,.82),(.73,.97)): stern_gallery(b,h,y,.99,z,.19,True)
            for k in (-1,0,1): stern_lamp(b,k*.178,1.003,1.079,.94+(.14 if k==0 else 0))
            beam(b,(0,-.73,.46),(0,-1.37,.77),.034,'honey',.012,12)
            gilded_prow(b,-1.069,.573,.66)
            grating(b,-.30,h.floor(-.30)+.009,.22,.26)
            grating(b,.215,h.floor(.215)+.009,.23,.165)
            for k in range(8):
                def jib(u,v):
                    return (.047*u+.037*sin(pi*u)*sin(pi*v),-1.35+.78*u-.11*u*v,
                            .764+.69*u-.024*sin(pi*u)-v*u*.77)
                sheet(mesh.brush('Fore course'),[[jib(u/8,v) for u in (k,k+1)] for v in (0,.5,1)],'cream')
            for s in (-1,1):
                for level in (.40,.72):
                    rail=[(s*(h.width(y)*(.83 if level<.5 else 1.01)),y,.055*abs(y)**2+h.sheer(y)*level) for y in (-.99,-.87,-.70,-.48,-.25,0,.25,.48,.70,.87,.99)]
                    for a,c in zip(rail,rail[1:]): b.rod(a,c,.009,.009,'gilt',7,OPEN)
                for k in range(6):
                    y=.49+.083*k
                    beam(b,(s*(h.width(y)*.99),y,.53),(s*(h.width(y)*1.03),y,.634),.012,'gilt',.009,7)
                for k in range(7):
                    y=-.69+.20*k; x=s*(h.width(y)+.007); z=h.sheer(y)-.08
                    box(b,x,y,z,.032,.116,.088,'tar'); box(b,x+s*.023,y,z+.049,.055,.133,.015,'wine')
                    beam(b,(x,y,z),(x+s*.068,y,z+.005),.035,'bronze',.027,12)
                    beam(b,(x+s*.068,y,z+.005),(x+s*.071,y,z+.005),.018,'tar',sides=12)
            for name,y,f,top,width,ht,extra in (('Fore course',-.57,.43,1.23,.84,.44,True),
               ('Main course',-.012,.43,1.54,1.03,.63,True),('Mizzen',.55,.67,1.45,.57,.38,False)):
                canvas(mesh,name,y,f,top,width,ht,'square',extra); standing_rigging(mesh,y,top,w*.92,h.sheer(y),.14)
            for a,c in (((0,-1.35,.76),(0,-.57,1.46)),((0,-.57,1.48),(0,-.012,1.87)),((0,-.012,1.87),(0,.55,1.48))):
                rope(b,a,c,.006,.023)
    scale=fit_footprint(mesh,*SHIP_FOOTPRINTS[asset_id]); rig=mesh.assemble()
    profiles={k:v[1] for k,v in pigments.items()}
    profiles.update(team='team',canvas_ocher='cloth',barkwood='bark',gilt='gilt_bronze',iron='cast_iron')
    from m15_humanoid_craft import team_surface
    model=next(o for o in rig.children if o.type=='MESH')
    surfaces=[profiles[k] for k in mesh.face_materials]
    finish_pbr(model,surfaces,texture_size=1024)
    team_surface(model,surfaces)
    sail_motion(rig,asset_id,scale)
    export_glb(str(Path(outdir)/(asset_id+'.glb')),export_skins=True,export_animation_mode='ACTIONS',
               export_force_sampling=True,export_tangents=True,export_vertex_color='ACTIVE')

BUILDINGS={'dock':(dock,(2.92,2.87,1.89)), 'harbor_fort':(harbor_fort,(1.89,1.92,1.89))}
SHIPS=('fishing_boat','transport_ship','war_galley','fire_ship','demolition_raft','cannon_galleon')


def build_building(name,path):
    reset_scene()
    g=Joinery()
    sculpt,size=BUILDINGS[name]
    sculpt(g)
    lo,hi=[Vector(tuple(f(v[i] for v in g.verts) for i in range(3))) for f in (min,max)]
    origin=Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))
    scale=Vector(tuple(size[i]/(hi[i]-lo[i]) for i in range(3)))
    g.verts=[(v-origin)*scale for v in g.verts]
    finish_building(g,name,PAINT | HARBOR_PAINT)
    export_glb(str(path/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)


if __name__=='__main__':
    directory,ids=generator_args()
    for ident in selected_assets((*BUILDINGS,*SHIPS),ids,key=str):
        if ident in BUILDINGS:
            build_building(ident,directory/'buildings')
        else:
            build_ship(ident,directory/'units')
