"""Shield Kingdom farmstead and jettied town house. The front of each plot is -Y."""

from math import cos, pi, sin
from pathlib import Path
from random import Random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, barrel, doorway, plot
from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from gen_wave2_forts import courses
from hero_royal import PROFILE
from pbr_craft import finish_pbr
from royal_masonry import clipped, crest_banner, place, remove_buried_faces, royal_palette


def casement(g,x,y,z,w,h,shutters=False):
    # The double bottom rail projects out beyond the glass and the shutters.
    g.box(x,y,z,w,.042,h,'dark')
    g.box(x,y-.025,z+.021,w-.034,.026,h-.037,'glass')
    for xx in (-.47,0,.47):
        g.box(x+xx*w,y-.046,z,.023,.019,h,'oak')
    g.box(x,y-.046,z+h*.55,w,.020,.018,'oak')
    clipped(g,x,y-.034,z-.023,w+.071,.099,.034,'sap',.008)
    if shutters:
        for side in (-1,1):
            g.box(x+side*w*.679,y-.012,z+.025,w*.286,.054,h-.043,'wood')
            for j in range(4):
                g.box(x+side*w*.679,y-.042,z+.032+j*(h-.057)/4,w*.277,.026,.019,'sap')


def doorstep(g,x):
    for i,(w,d,z) in enumerate(((.39,.19,.038),(.33,.135,.024),(.27,.12,.014))):
        clipped(g,x+.018*sin(i*1.9),-.64-i*.10,.083,w,d,z,'ashlar' if i!=1 else 'mossstone',.023)


def log_stack(g,x,y):
    for row,count in ((0,4),(1,3),(2,2)):
        for col in range(count):
            xx=x+(col-(count-1)/2)*.082
            zz=.136+.072*row
            front=y-.24+.012*cos(col+row*4)
            g.stick((xx,front,zz),(xx+.011,y+.21,zz+.004),.100,
                    'wood' if row else 'dark',.086,n=7)
            g.stick((xx,front-.008,zz),(xx,front+.002,zz),.084,'sap',.089,n=7)
            if col%2==0:
                g.stick((xx+.004,front-.010,zz),(xx+.004,front-.005,zz),.047,'oak',n=7)
    for yy in (y-.20,y+.14):
        for side in (-1,1):
            g.stick((x+side*.189,yy,.09),(x+side*.170,yy,.287),.033,'oak',n=5)


def reed_roof(g,x,y,z):
    # Full reed courses overlap on two swept planes. The eaves separate into bunches.
    for side in (-1,1):
        def p(t,u,relief):
            return (x+side*.677*t,y+.687*u,z+.478*(1-t)+.048*sin(pi*t)+
                    .041*(1-t)**2*abs(u)**3+relief)
        core=[p(0,-1,-.005),p(0,1,-.005),p(1,1,-.005),p(1,-1,-.005)]
        g.solid(core+[(a,b,c-.060) for a,b,c in core],
                [(0,1,2,3),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0),(4,7,6,5)],'strawshade')
        for j in range(4):
            edges=[-1]+[-1+2*(k+.5*(j%2))/11 for k in range(11) if k+.5*(j%2)>0]+[1]
            for i,(a,b) in enumerate(zip(edges,edges[1:])):
                u=(a+b)/2
                toe=(j+1)/4+.018*cos(i*2+j*.9)
                head=j/4
                pts=[p(head,a,.027),p(head,u,.041),p(head,b,.027),
                     p(toe,a,.023),p(toe+.037,u,.057),p(toe,b,.025)]
                pts.extend((xx,yy,zz-.036) for xx,yy,zz in pts[3:6])
                mat=('wheat','straw','straw','strawshade','straw')[(j*7+i)%5]
                g.solid(pts,[(0,1,4,3),(1,2,5,4),(3,4,7,6),(4,5,8,7)],
                        [mat,mat,'rush','strawshade'])
                if j==3:
                    for k in range(3):
                        t=a+(b-a)*(k+.5)/3
                        g.solid([p(toe-.024,t-.015,.038),p(toe-.021,t+.012,.04),
                                 p(toe+.070+.025*cos(i+k),t+.013,-.014)],[(0,1,2)],'rush')
        for along in (-.62,.04,.72):
            path=[p(t,along,.043) for t in (0,.22,.47,.72,.97)]
            for a,b in zip(path,path[1:]):
                g.stick(a,b,.014,'cord',n=4)
    for k in range(9):
        yy=y+(k-4)*.15
        top=z+.553+.041*abs((k-4)/4)**3
        for side in (-1,1):
            g.stick((x-side*.018,yy-.047,top),(x+side*.111,yy+.029,top-.111),.019,'oak',n=4)


def cottage_thatch(g,x,y):
    """Combed reed sheaves in four overlapping sweeps with a double hazel ridge."""
    rng=Random(1739)
    rise=.73
    for side in (-1,1):
        def surface(t,u,h):
            return (x+side*.700*t,y+.705*u,.80+rise*(1-t)+.034*sin(t*pi)+h)
        core=[surface(t,u,0) for t,u in ((0,-1),(0,1),(1,1),(1,-1))]
        g.rings([[(a,b,c-.045) for a,b,c in core],core],'strawshade')
        for row in range(4):
            upper=row/4
            edges=[-1]+[-1+2*(i+.5*(row%2))/31 for i in range(31) if i+.5*(row%2)>0]+[1]
            for lo,hi in zip(edges,edges[1:]):
                head=upper-.016 if row else 0
                toe=upper+.253+rng.uniform(-.006,.009)
                middle=(lo+hi)/2
                shade=rng.choice(('straw','straw','straw','wheat','rush'))
                pts=[surface(t,u,level) for t,h in ((head,.016),(head+.13,.035),(toe,.050))
                     for u,level in ((lo,h),(middle,h+.009),(hi,h))]
                pts.extend(surface(toe+.004,u,.003) for u in (lo,middle,hi))
                g.solid(pts,[(0,1,4,3),(1,2,5,4),(3,4,7,6),(4,5,8,7),
                             (6,7,10,9),(7,8,11,10)],[shade]*4+['strawshade']*2)
                # Convex split reeds give the clap of each course its cut fringe.
                for j in range(5):
                    u=lo+(hi-lo)*(j+.5)/5
                    shift=rng.uniform(-.003,.003)
                    w=(hi-lo)*rng.uniform(.045,.078)
                    end=toe+rng.uniform(.006,.034)
                    tip=surface(end,u+shift,.015)
                    fiber=[surface(t,axis+offset,h+height) for t,axis,h in
                           ((head+.038,u,.022),(head+.135,u+shift/2,.042),(toe-.012,u+shift,.055))
                           for offset,height in ((-w,0),(0,.003),(w,0))]
                    g.solid(fiber+[tip],[(0,1,4,3),(1,2,5,4),(3,4,7,6),(4,5,8,7),
                                         (6,7,9),(7,8,9)],rng.choice(('straw','rush','wheat')))
        for along in (-1.005,1.005):
            g.stick(surface(0,along,-.021),surface(1,along,-.026),.047,'wood',n=7)
    for offset in (-.035,.035):
        g.stick((x+offset,y-.72,1.564),(x+offset,y+.72,1.564),.062,'oak',n=10)
    for j in range(10):
        start=y-.704+j*.139
        for direction in (-1,1):
            chain=[(x+direction*.081*cos(pi*t),start+.145*t,1.55+.072*sin(pi*t))
                   for t in (0,.18,.38,.60,.82,1)]
            for a,b in zip(chain,chain[1:]):
                g.stick(a,b,.016,'cord',n=6)
    for v in (-.71,.71):
        for s in (-1,1):
            g.stick((x-s*.071,y+v,1.519),(x+s*.042,y+v,1.648),.036,'oak',n=7)


def cottage_masonry(g,x,y):
    """Split fieldstones around the footings and an open, battered rubble flue."""
    rng=Random(9811)
    tones=('mossstone','ashlar','stone','ashlar','creamstone')
    def courses(cx,cy,z,w,d,h,rows,count):
        for side,(span,reach) in enumerate(((w,d),(d,w))*2):
            face=Joinery()
            for row in range(rows):
                offsets=[0]+[(n+.47*(row%2))/count for n in range(count) if n+.47*(row%2)>0]+[1]
                for a,b in zip(offsets,offsets[1:]):
                    width=span*(b-a)
                    face.bevel_box(span*((a+b-1)*.5),-.006+rng.uniform(-.008,.005),
                                   row*h/rows,width-.003,.053,h/rows-.002,
                                   rng.choice(tones),min(.023,width*.19))
            angle=side*pi/2
            place(g,face,cx+sin(angle)*reach/2,cy-cos(angle)*reach/2,z,angle)
    courses(x,y,.083,1.16,1.225,.159,2,9)
    cx,cy=x+.323,y+.391
    clipped(g,cx,cy,1.11,.159,.187,.478,'mortar',.015)
    courses(cx,cy,1.124,.159,.187,.51,8,2)
    g.box(cx,cy,1.623,.154,.177,.007,'dusk')
    for side in (-1,1):
        g.bevel_box(cx+.090*side,cy,1.633,.054,.240,.043,'creamstone',.009)
        g.bevel_box(cx,cy+.092*side,1.633,.145,.054,.043,'ashlar',.009)


def cottage(g):
    cx,cy=-.136,.108
    fy=cy-.610
    clipped(g,cx,cy,.082,1.167,1.236,.112,'mossstone',.043)
    g.box(cx,cy,.18,1.092,1.187,.619,'wood')
    for side in (-1,1):
        xx=cx+side*.556
        for j in range(6):
            level=.224+j*.099
            g.stick((xx,fy-.035,level),(xx,cy+.637,level),.119,
                    'oak' if j%3 else 'wood',end_width=.11,n=7)
        for yy in (cy-.49,cy+.51):
            g.stick((xx+side*.025,yy,.183),(xx+side*.017,yy,.812),.084,'wood',n=5)
        yy=cy+side*.607
        g.front([(cx-.567,.78),(cx+.567,.78),(cx,1.497)],yy-.013,.034,'wood')
        for layer in range(7):
            z=.84+layer*.085
            half=.56*(1-(z-.80)/.73)
            g.stick((cx-half,yy+side*.019,z),(cx+half,yy+side*.019,z),.099,'oak',n=9)
        g.stick((cx-.56,yy+side*.030,.801),(cx+.56,yy+side*.030,.801),.080,'wood')
    cottage_thatch(g,cx,cy)
    cottage_masonry(g,cx,cy)
    g.box(cx,fy,.174,1.078,.042,.584,'oak')
    for j in range(6):
        z=.213+j*.093
        g.stick((cx-.56,fy-.027,z),(cx+.56,fy-.027,z+.006*sin(j)),.110,
                'oak' if j%3 else 'wood',n=7)
    for x in (cx-.54,cx+.54):
        g.stick((x,fy-.047,.159),(x,fy-.047,.816),.087,'wood',n=6)
    doorway(g,cx-.185,fy-.078,.131,.264,.49)
    casement(g,cx+.293,fy-.088,.408,.205,.194)
    side_window=Joinery()
    casement(side_window,0,0,0,.262,.231,True)
    place(g,side_window,cx+.589,cy+.10,.411,pi/2)
    crest_banner(g,cx+.046,fy-.122,.690,.124,.218)

    # A ragged planked hood shelters the threshold.
    for i in range(6):
        xx=cx-.185+(i-2.5)*.076
        projection=.18+.013*cos(i*2)
        yz=[(fy-.035,.746),(fy-projection,.669),(fy-projection,.643),(fy-.035,.722)]
        g.rings([[(xx+d,y,z) for y,z in yz] for d in (-.037,.037)],
                'wood' if i%3==0 else 'sap')
    for x in (cx-.351,cx-.025):
        g.stick((x,fy-.063,.520),(x,fy-.164,.661),.035,'wood')
    log_stack(g,cx+.318,-.630)
    doorstep(g,cx-.185)
    barrel(g,-.735,-.29,.082,.092,.215)


def slate_roof(g,x,y,z,width,depth,rise):
    # Creased slate faces, separate overhanging toes and a row of saddle ridge tiles.
    hw,hd=width/2,depth/2
    for s in (-1,1):
        def p(t,u,offset):
            return (x+s*hw*t,y+hd*u,z+rise*(1-t)+.035*sin(pi*t)+offset)
        core=[p(0,-1,0),p(0,1,0),p(1,1,0),p(1,-1,0)]
        g.solid(core+[(a,b,c-.047) for a,b,c in core],
                [(0,1,2,3),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0),(4,7,6,5)],'lead')
        rows=6 if width>1 else 2
        pitch=8 if width>1 else 3
        for j in range(rows):
            edges=[-1]+[-1+2*(k+.5*(j%2))/pitch for k in range(pitch)
                        if 0<k+.5*(j%2)<pitch]+[1]
            for i,(a,b) in enumerate(zip(edges,edges[1:])):
                kind=(i*7+j*11+s)%13
                u=(a+b)*.5
                root=j/rows
                toe=(j+1)/rows+.016
                pts=[p(root,a+.002,.010),p(root,b-.002,.010),
                     p(toe-.024,b-.002,.033),p(toe+.005,u,.034),p(toe-.012,a+.002,.032)]
                pts.extend((xx,yy,zz-.018) for xx,yy,zz in pts[2:5])
                mat='slateblue' if kind<7 else 'lead' if kind<10 else 'shale'
                g.solid(pts,[(0,1,3,4),(1,2,3),(2,5,6,3),(3,6,7,4)],
                        [mat,mat,'lead','lead'])
        for face in (-1,1):
            g.stick((x,y+face*(hd+.008),z+rise),(x+s*hw,y+face*(hd+.008),z),
                    .051,'wood',n=5)
    caps=10 if width>1 else 2
    for i in range(caps):
        yy=y+depth*(i/caps-.5)
        g.stick((x,yy,z+rise+.021),(x,yy+depth/caps+.009,z+rise+.025),min(.091,width*.11),
                'lead' if i%3 else 'shale',n=7)


def jetty(g,x,y,z,w,d):
    # Each wall is carried on its own projecting floor joists and curved knee braces.
    clipped(g,x,y,z-.061,w+.045,d+.045,.098,'wood',.023)
    for side,(span,reach) in enumerate(((w,d),(d,w),(w,d),(d,w))):
        local=Joinery()
        for i in range(4):
            u=(i-1.5)*span*.24
            local.box(u,.041,-.085,.061,.147,.056,'sap')
            yz=[(.142,-.270),(.095,-.270),(.089,-.200),(.041,-.143),
                (-.009,-.114),(-.009,-.082),(.142,-.082)]
            local.rings([[(u+shift,b,c) for b,c in yz] for shift in (-.023,.023)],'wood')
        a=side*pi/2
        place(g,local,x+sin(a)*reach/2,y-cos(a)*reach/2,z,a)


def timber_panel(g,w,h):
    g.box(0,0,0,w,.037,h,'plaster')
    for level in (.014,h-.042):
        g.box(0,-.030,level,w+.035,.055,.047,'wood')
    for i in range(5):
        xx=(i-2)*w/4
        g.box(xx,-.027,.022,.043,.060,h-.025,'oak')
    for sign in (-1,1):
        g.stick((sign*w*.253,-.040,.045),(sign*w*.471,-.040,h-.038),.043,'wood')


def town_house(g):
    cx,cy=-.065,.115
    w,d=1.126,1.088
    base=.082
    g.box(cx,cy,base,w,d,.592,'mortar')
    for s,(span,reach) in enumerate(((w,d),(d,w),(w,d),(d,w))):
        a=s*pi/2
        courses(g,cx+sin(a)*reach/2,cy-cos(a)*reach/2,base,span,.576,3,3,a,s)
    doorway(g,cx-.19,cy-d/2-.018,.125,.284,.452)
    casement(g,cx+.286,cy-d/2-.039,.303,.202,.230)
    upper_w,upper_d=1.318,1.282
    jetty(g,cx,cy,.697,upper_w,upper_d)
    for side,(span,reach) in enumerate(((upper_w,upper_d),(upper_d,upper_w))*2):
        a=side*pi/2
        panel=Joinery()
        timber_panel(panel,span,.535)
        if side%2:
            casement(panel,0,-.029,.129,.318,.266,True)
        place(g,panel,cx+sin(a)*reach/2,cy-cos(a)*reach/2,.715,a)
    for sign in (-1,1):
        # A long fachwerk gable contrasts with the clipped, low farmhouse eaves.
        local=Joinery()
        local.front([(-.65,0),(.65,0),(0,.605)],-.005,.046,'plaster')
        local.box(0,-.025,.004,.051,.048,.559,'wood')
        for s in (-1,1):
            local.stick((s*.628,-.031,.021),(0,-.031,.594),.053,'wood')
            local.stick((s*.382,-.030,.021),(s*.10,-.030,.329),.044,'oak')
        place(g,local,cx,cy+sign*upper_d/2,1.239,0 if sign<0 else pi)
    fy=cy-upper_d/2
    # A three-light oriel is built out from the front timber wall.
    clipped(g,cx,fy-.052,.835,.446,.174,.049,'oak',.028)
    casement(g,cx,fy-.124,.891,.386,.237)
    for side in (-1,1):
        local=Joinery()
        casement(local,0,0,0,.121,.237)
        place(g,local,cx+side*.201,fy-.066,.891,side*pi/2)
    slate_roof(g,cx,fy-.059,1.137,.472,.247,.116)
    slate_roof(g,cx,cy,1.246,1.56,1.492,.634)
    for side in (-1,1):
        crest_banner(g,cx+side*.482,fy-.068,1.159,.130,.219)

    # The upper stack is open: the black flue sits below four coping stones.
    x,y=cx+.423,cy+.310
    clipped(g,x,y,1.408,.181,.211,.477,'mortar',.011)
    for i in range(5):
        clipped(g,x,y,1.495+i*.087,.184,.214,.057,'ashlar' if i%2 else 'stone',.01)
    clipped(g,x,y,1.900,.226,.258,.053,'creamstone',.015)
    g.box(x,y,1.952,.142,.174,.008,'dusk')
    for side in (-1,1):
        g.box(x+side*.099,y,1.951,.034,.252,.048,'ashlar')
        g.box(x,y+side*.108,1.951,.177,.036,.048,'creamstone')
    doorstep(g,cx-.19)
    barrel(g,.707,-.335,.082,.109,.248)
    barrel(g,.736,-.098,.082,.084,.222)


RECIPES=(('house_west_europe_dark',cottage),('house_west_europe_feudal',town_house))


def build_mesh(name,recipe):
    reset_scene()
    g=Joinery()
    plot(g,2)
    recipe(g)
    remove_buried_faces(g)
    paints=royal_palette()
    paints['cord']=paints['linen']
    obj=g.object(name,paints,ao=True)
    finish_pbr(obj,[PROFILE[tag] for tag in g.materials],texture_size=1024)
    return obj


if __name__=='__main__':
    directory,only=generator_args()
    for name,recipe in selected_assets(RECIPES,only):
        build_mesh(name,recipe)
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)
