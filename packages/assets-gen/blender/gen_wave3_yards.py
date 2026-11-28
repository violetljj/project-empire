"""Reed-thatched muster yard and the slaters' open shooting gallery."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, barrel, fence, plot
from common_utils import add_socket, export_glb, reset_scene
from gen_wave2_forts import leaf_clumps
from generator_cli import generator_args, selected_assets
from hero_royal import PROFILE, lamp
from pbr_craft import finish_pbr
from royal_masonry import clipped, crest_banner, masonry_face, place, royal_palette, spun


def planks(g, x, y, z, width, depth, count):
    for i in range(count):
        g.box(x+width*((i+.5)/count-.5),y,z,width/count-.004,depth,.038,
              ('oak','oak','sap','wood')[(i*7)%4])


def roof_deck(g, x, y, z, w, d, rise, finish):
    """Boarded soffits, diagonal bargeboards and visibly projecting rafter tails."""
    for side in (-1, 1):
        points = [(x+u*w, y+side*v*d/2, z+(1-v)*rise)
                  for u,v in ((-.5,0),(.5,0),(.5,1),(-.5,1))]
        g.rings([points, [(a,b,c-.035) for a,b,c in points]], finish)
        for end in (-.5, .5):
            g.stick((x+w*end,y+side*d*.5,z), (x+w*end,y,z+rise),
                    .075,'oak',end_width=.060)
        for i in range(16):
            xx = x+(i/15-.5)*(w-.11)
            g.stick((xx,y+side*d*.385,z+.12),(xx,y+side*d*.505,z-.045),.048,'wood')


def slate_roof(g, x, y, z, w, d, rise):
    """Staggered natural slate. Each exposed tail has a cleft surface and chipped arris."""
    roof_deck(g,x,y,z,w,d,rise,'wood')
    rows, columns = 10, 17
    for side in (-1,1):
        for row in range(rows):
            shift = .5*(row%2)
            for col in range(-1, columns):
                left = max(0,(col+shift)/columns)
                right = min(1,(col+1+shift)/columns)
                if right-left < .01:
                    continue
                seed = col*11.73+row*3.39+side
                along = (right-left)*w-.002
                origin = x+(left-.5)*w+.001
                top = row/rows
                bottom = (row+1)/rows + .026 + .009*sin(seed)
                contour = [(0,0), (.98,0), (1,.87), (.94,1), (.46,1.02), (.07,.97), (0,.86)]
                def edge(u,v,dz):
                    t = top+(bottom-top)*v
                    return (origin+along*u, y+side*d*t/2, z+rise*(1-t)+.031+.020*v+dz)
                rim = [edge(u,v,0) for u,v in contour]
                cleft = [edge(.02+.96*u,.02+.96*v,.008+.002*sin(seed+u*4)) for u,v in contour]
                # A slater mixes blocks from several seams across courses.
                # Hash both coordinates independently of the staggered half-tile offset.
                mix = int((.5+.5*sin(col*73.21+row*41.39+side*5.12))*3623)
                shade = ('lead','slateblue','shale','lead','slateblue','slateblue','lead')[mix%7]
                g.rings([[edge(u,v,-.014) for u,v in contour],rim,cleft],shade)
    for i in range(16):
        a,b = x-w/2+w*i/16, x-w/2+w*(i+1)/16+.004
        g.stick((a,y,z+rise+.049),(b,y,z+rise+.048),.105,'lead' if i%4 else 'shale',
                n=8,squash=.76)


def reed_roof(g, x, y, z, w, d, rise):
    """Bound reed butts overlap like steps. Raised crown and thin split stalks catch light."""
    roof_deck(g,x,y,z,w,d,rise,'rush')
    for side in (-1,1):
        for row in range(6):
            for col in range(24):
                seed = col*3.37+row*5.17+side*1.36
                xx = x+w*((col+.5)/24-.5)
                low = row/6-.013
                high = (row+1)/6+.040+.012*sin(seed)
                tint = ('rush','straw','strawshade','wheat','straw','strawshade','straw')[(col*5+row)%7]
                def stalk(u,t,lift):
                    return (xx+u*w/24+.007*sin(seed)*t, y+side*d*t*.5,
                            z+(1-t)*rise+.075+.022*(2*(xx-x)/w)**4+lift)
                outline = [(-.53,-.012),(-.52,.023),(-.29,.044),(.03,.049),
                           (.38,.041),(.54,.019),(.51,-.016),(.17,-.03),(-.30,-.025)]
                loops = [[stalk(u*width,at,lift+v*height) for u,v in outline]
                         for at,width,lift,height in ((low,.77,0,.52),((low+high)/2,1,.012,1),
                                                     (high,.99,.004,1))]
                g.rings(loops,tint)
                # Small groups of stalks break the dense silhouette at every cut edge.
                for j in range(1+int((col+row)%3==0)):
                    u = (j-.55)*.43
                    g.stick(stalk(u,high-.038,.034),stalk(u+.03,high+.023+.008*cos(seed+j),-.010),
                            .014,'wheat' if (col+j)%5==0 else tint,end_width=.005,n=5)
    for i in range(18):
        xx=x+w*((i+.5)/18-.5)
        g.stick((xx-.046,y-.095,z+rise+.032),(xx+.046,y+.095,z+rise+.194),.023,'oak',n=6)
        g.stick((xx-.046,y+.095,z+rise+.035),(xx+.046,y-.095,z+rise+.194),.023,'sap',n=6)
    g.stick((x-w*.52,y,z+rise+.116),(x+w*.52,y,z+rise+.116),.10,'wood',n=8)


def beast_finial(g,x,y,z,side):
    # Carved pony-head terminals: neck hollow, notched ears and a pierced cheek.
    silhouette=[(-.055,0),(-.067,.167),(-.027,.266),(.042,.304),(.05,.365),(.087,.333),
                (.123,.354),(.115,.304),(.174,.254),(.180,.215),(.151,.196),(.076,.222),
                (.061,.176),(.084,.101),(.069,.018)]
    g.front([(x+side*u,z+h) for u,h in silhouette],y-.035,.070,'oak')
    for face in (-1,1):
        g.stick((x+side*.092,y+face*.035,z+.282),(x+side*.092,y+face*.045,z+.282),
                .023,'dark',n=8)
        for i in range(4):
            g.stick((x+side*(-.042+i*.012),y+face*.038,z+.117+i*.032),
                    (x+side*(-.008+i*.015),y+face*.042,z+.140+i*.032),.009,'sap',n=5)


def muster_hall(g):
    x, y, w, d = 0, .62, 2.30, 1.06
    front, rear = y-d/2, y+d/2
    clipped(g,x,y,.083,w+.11,d+.08,.104,'mossstone')
    # Build the front as two wings around an actual entry passage.
    faces=[(0,rear,w,pi),(-w/2,y,d,-pi/2),(w/2,y,d,pi/2),
           (-.774,front,.752,0),(.774,front,.752,0)]
    for cx,cy,length,yaw in faces:
        panel=Joinery()
        panel.box(0,.05,.148,length,.10,.951,'plaster')
        masonry_face(panel,length,.291,3)
        for u in (-.47,0,.47):
            panel.stick((u*length,-.009,.168),(u*length+.009,-.016,1.095),.076,'wood',n=7)
        panel.box(0,-.006,1.066,length+.02,.119,.084,'oak')
        if abs(yaw)<.01:
            for slit in (-.15,.15):
                panel.box(slit,-.009,.648,.043,.03,.186,'dark')
                panel.box(slit,-.021,.634,.069,.031,.020,'oak')
        place(g,panel,cx,cy,.012,yaw)
    for end in (-1,1):
        xx=end*w/2
        g.rings([[(xx+t,front,1.11),(xx+t,rear,1.11),(xx+t,y,1.75)]
                 for t in (-.025,.025)],'plaster')
        for yy in (front,rear):
            g.stick((xx+end*.027,yy,1.105),(xx+end*.027,y,1.764),.063,'wood')
        g.stick((xx+end*.034,y,1.081),(xx+end*.034,y,1.737),.066,'oak')
    for side in (-1,1):
        xx=side*.375
        g.stick((xx,front,.159),(xx,front,1.148),.110,'wood',n=7)
        # Split fabric panels frame the opening; each pinched fold narrows at the foot.
        rows=[[(side*(.386-u*span),front-.035-.018*cos(u*4*pi),h+.015*cos(u*pi))
               for u in (0,.17,.33,.5,.67,.83,1)]
              for h,span in ((1.065,.221),(.741,.163),(.531,.083),(.296,.102))]
        for a,b in zip(rows,rows[1:]):
            for j in range(6):
                g.rings([[a[j],a[j+1],b[j+1],b[j]],
                         [(cx,cy+.009,cz) for cx,cy,cz in (a[j],a[j+1],b[j+1],b[j])]],'team')
    g.box(0,front-.016,1.033,.83,.142,.106,'wood')
    planks(g,0,.292,.136,.786,.624,10)
    for i in range(2):
        clipped(g,0,front-.16+i*.081,.084+i*.024,.80-.024*i,.106,.031,'ashlar',.013)
    reed_roof(g,0,y,1.106,2.54,1.363,.663)
    for side in (-1,1):
        beast_finial(g,side*1.218,y,1.814,side)
    lamp(g,-.436,front-.082,.856)


def effigy(g,x,y):
    spun(g,x,y,[(.086,.104),(.128,.127),(.16,.068),(.89,.058)],8,['slate','ashlar','oak'])
    spun(g,x,y,[(.43,.084),(.48,.123),(.63,.140),(.72,.109)],9,
         ['rush','wheat','straw'])
    for z,r in ((.51,.128),(.645,.145)):
        g.pillar(x,y,z,r,r,.022,'cord',9)
    spun(g,x+.010,y,[(.72,.062),(.75,.089),(.855,.101),(.897,.059)],9,
         ['cord','wheat','straw'])
    g.stick((x-.273,y,.673),(x+.258,y,.689),.077,'oak',end_width=.065,n=7)
    for s in (-1,1):
        g.stick((x+s*.17,y,.685),(x+s*.232,y,.685),.095,'cord',n=7)


def hurdle(g,x0,y0,x1,y1,count):
    # Paired saplings form an irregular pale through two weaving willow rails.
    for i in range(count):
        t=i/(count-1)
        x,y=x0+(x1-x0)*t,y0+(y1-y0)*t
        z=.514+.037*sin(i*2.16)
        g.stick((x,y,.082),(x+.007*sin(i),y+.008*cos(i),z),.067,'oak',.056,n=7)
        g.stick((x+.007*sin(i),y+.008*cos(i),z),
                (x+.011*sin(i),y+.009*cos(i),z+.084),.055,'sap',.009,n=7)
    for level in (.234,.397):
        points=[(x0+(x1-x0)*i/(count-1)+.035*cos(pi*i)*(y1-y0)/max(abs(y1-y0),1),
                 y0+(y1-y0)*i/(count-1)-.035*cos(pi*i)*(x1-x0)/max(abs(x1-x0),1),
                 level+.007*sin(i)) for i in range(count)]
        for a,b in zip(points,points[1:]):
            g.stick(a,b,.032,'rush',n=5)


def barracks(g):
    plot(g,3)
    muster_hall(g)
    for side in (-1,1):
        hurdle(g,side*1.313,-1.24,side*1.313,.593,15)
        hurdle(g,side*1.313,-1.26,side*.387,-1.26,9)
        effigy(g,side*.68,-.64+side*.095)
    for j in range(2):
        barrel(g,-1.01+.22*j,-.092,.086,.12,.27+.049*j)
    for xx in (.643,.996):
        g.box(xx,-.159,.084,.071,.186,.186,'wood')
    clipped(g,.818,-.156,.266,.60,.209,.046,'oak',.015)
    for j,(xx,yy) in enumerate(((-.12,-1.15),(.075,-.877),(-.053,-.604),(.044,-.331))):
        clipped(g,xx,yy,.082,.210+.021*j,.084,.015,'mossstone',.022)
    for x,y in ((-1.18,-1.01),(1.19,.081)):
        leaf_clumps(g,x,y,.83)
    add_socket('SOCKET_RALLY',(0,-1.23,.085))


def gallery(g):
    gx, gy = 0, .683
    planks(g,gx,gy,.101,2.39,.901,22)
    for xx in (-1.132,-.565,0,.565,1.132):
        for yy in (.232,1.089):
            # Piers taper through five bonded courses up to an oak sill.
            for k in range(5):
                level=.09+.072*k
                size=.158+.008*(4-k)
                clipped(g,xx,yy,level,size,size*.94,.070,
                        ('ashlar','mossstone','creamstone','ashlar')[k%4],.013)
            g.box(xx,yy,.442,.086,.094,.623,'wood')
            for side in (-1,1):
                if abs(xx+side*.16) < 1.2:
                    g.stick((xx,yy,.806),(xx+side*.177,yy,1.017),.064,'oak',.077)
                    g.stick((xx+side*.039,yy-.050,.865),(xx+side*.039,yy-.061,.865),
                            .020,'iron',n=7)
        for yy in (.234,1.09):
            g.stick((xx,yy,1.05),(xx,gy,1.523),.064,'oak')
        g.stick((xx,.202,1.032),(xx,1.107,1.032),.076,'wood')
    for yy in (.238,1.100):
        g.box(0,yy,.996,2.43,.111,.110,'wood')
    for xx in (-.855,-.285,.285,.855):
        g.box(xx,1.088,.107,.566,.074,.911,'plaster')
        g.stick((xx-.232,1.039,.404),(xx+.216,1.039,.945),.065,'wood')
        g.stick((xx,1.03,.113),(xx,1.03,.984),.061,'oak')
    for end in (-1,1):
        xx=end*1.138
        g.rings([[(xx+offset,.232,1.028),(xx+offset,1.099,1.028),(xx+offset,gy,1.526)]
                 for offset in (-.022,.022)],'plaster')
        g.stick((xx+end*.035,gy,1.022),(xx+end*.035,gy,1.510),.052,'wood')
    g.box(0,.938,.404,2.173,.157,.048,'oak')
    for x in (-.866,0,.866):
        g.box(x,.941,.139,.077,.118,.274,'wood')
    slate_roof(g,0,gy,1.098,2.529,1.152,.491)
    lamp(g,-1.132,.157,.790)


def straw_roundel(g,x,y,scale,yaw):
    p=Joinery()
    for a,b in (((-.24,-.10,0),(.073,.044,.735)),((.24,-.10,0),(-.073,.044,.735)),
                ((0,.32,0),(0,.08,.610))):
        p.stick(a,b,.064,'oak')
    z=.595
    # Bundled straw coils are cut as concentric rope beads around the painted target.
    rings=[(.358,.126,'rush'),(.337,.156,'wheat'),(.310,.173,'cord'),
           (.291,.179,'straw'),(.249,.185,'oxblood'),(.210,.188,'linen'),
           (.162,.193,'oxblood'),(.116,.197,'linen'),(.066,.200,'oxblood')]
    for i,(r,depth,mat) in enumerate(rings):
        back=.066 if i==0 else -rings[i-1][1]+.001
        p.stick((0,back,z),(0,-depth,z),2*r,mat,n=20)
    for i in range(8):
        a=i*tau/8
        p.stick((.322*cos(a),-.147,z+.322*sin(a)),(.358*cos(a),.036,z+.358*sin(a)),
                .014,'cord',n=4)
    for band,(radius,depth) in enumerate(((.328,.157),(.344,.145),(.277,.181))):
        # Continuous braided straw ridge. Twist is visible around the white and red face.
        meridians, strands = 40, 6
        loops=[]
        for k in range(meridians):
            angle=tau*k/meridians
            ring=[]
            for n in range(strands):
                twist=tau*n/strands
                r=radius+.009*cos(twist)+.003*sin(angle*15+band)
                ring.append((r*cos(angle),-depth+.009*sin(twist),z+r*sin(angle)))
            loops.append(ring)
        faces=[(k*strands+i,k*strands+(i+1)%strands,
                ((k+1)%meridians)*strands+(i+1)%strands,((k+1)%meridians)*strands+i)
               for k in range(meridians) for i in range(strands)]
        p.solid([v for loop in loops for v in loop],faces,'wheat' if band%2 else 'rush')
    for side in (-1,1):
        b=side*.065
        p.stick((b,-.21,z+.075*b),(b+side*.062,-.39,z+.035),.012,'oak',n=4)
        p.stick((b+side*.062,-.39,z+.035),(b+side*.047,-.35,z+.031),.039,'linen',.012)
    p.verts=[v*scale for v in p.verts]
    place(g,p,x,y,.086,yaw)


def quiver(g,x,y):
    spun(g,x,y,[(.087,.073),(.111,.089),(.415,.109),(.441,.111),(.450,.094)],
         10,['iron','wood','oak','cord'])
    g.pillar(x,y,.449,.089,.088,.002,'dark',10)
    for j in range(7):
        a=j*2.4
        xx=x+.064*cos(a); yy=y+.064*sin(a); zz=.592+.050*sin(j*1.67)
        g.stick((x+.04*cos(a),y+.04*sin(a),.436),(xx,yy,zz),.013,'sap',n=4)
        g.stick((xx,yy,zz-.049),(xx+.006*cos(a),yy+.006*sin(a),zz+.011),
                .015,'linen' if j%3 else 'oxblood',.039)


def archery(g):
    plot(g,3)
    gallery(g)
    # The second and third targets share the lane, each with a slight inward yaw.
    for j in range(3):
        xx=(j-1)*.80
        straw_roundel(g,xx,-.324-.026*cos(j),.84+.025*(j%2),.11*(j-1))
        for i in range(12):
            a=i*2.4
            x=xx+.32*cos(a)
            y=-.388+.13*sin(a)
            g.horizontal([(x,y),(x+.054*cos(a),y+.054*sin(a)),
                          (x+.023*cos(a)-.009*sin(a),y+.023*sin(a)+.009*cos(a))],
                         .086,.004,'rush')
    for end in (-1,1):
        fence(g,(end*1.28,-1.266),(end*1.28,1.12),7,.292)
        fence(g,(end*1.27,-1.266),(end*.365,-1.266),3,.292)
    for i in range(24):
        g.box((i-11.5)*.093,-.92,.084,.090,.230,.026,'oak' if i%5 else 'wood')
    g.stick((-.471,-1.26,.084),(-.471,-1.26,1.013),.049,'wood',n=7)
    crest_banner(g,-.471,-1.271,1.010,.258,.492)
    quiver(g,1.052,.014)
    add_socket('SOCKET_RALLY',(0,-1.19,.086))


RECIPES=[('barracks_west_europe_dark',barracks),('archery_range_west_europe_feudal',archery)]


def create(name,recipe):
    reset_scene()
    g=Joinery()
    recipe(g)
    colors=royal_palette()
    colors['cord']=colors['linen']
    obj=g.object(name,colors,ao=True)
    finish_pbr(obj,[PROFILE[tag] for tag in g.materials],texture_size=1024)
    return obj


if __name__=='__main__':
    directory,only=generator_args()
    for name,recipe in selected_assets(RECIPES,only):
        create(name,recipe)
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)
