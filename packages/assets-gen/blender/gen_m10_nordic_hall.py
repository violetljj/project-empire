"""Frostwolf royal seat: crossed dragon gables, raised nave and two stone watchtowers."""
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
from royal_masonry import clipped, crest_banner, place, spun

ID = 'town_center_nordic_viking_castle'
PAINT = {
    'bedrock': ('53616c','granite'), 'stone_a': ('8f959b','stone'),
    'stone_b': ('9ea4a5','stone'), 'stone_c': ('858e93','stone'),
    'coping': ('b7b2a1','granite'), 'mortar': ('59606a','masonry'),
    'tar': ('51413b','wood'), 'cedar': ('996840','wood'),
    'heartwood': ('a77546','wood'), 'carving': ('c5975e','wood'),
    'ridge': ('b28752','bronze'), 'gilding': ('e7b765','bronze'),
    'brass': ('d9a25a','bronze'), 'slate1': ('4c626c','shingle'),
    'slate2': ('546b75','shingle'), 'slate3': ('596f77','shingle'),
    'slate4': ('49616b','shingle'), 'fascia': ('36464d','wood'),
    'snow': ('c9d1cd','stone'), 'iron': ('52585a','steel'),
    'soot': ('42352d','wood'), 'honey': ('ffd071','windowlight'),
    'carmine': ('a34939','cloth'), 'bone': ('eacfa3','stone'),
}
STONE = ('stone_a','stone_b','stone_a','stone_c','stone_a','stone_b')
SLATES = ('slate2','slate1','slate3','slate2','slate4','slate1','slate2')


def face(g, coords, color, normal):
    pts = [Vector(p) for p in coords]
    if (pts[1]-pts[0]).cross(pts[2]-pts[0]).dot(Vector(normal)) < 0:
        pts.reverse()
    start=len(g.verts)
    g.verts.extend(pts)
    g.faces.append(tuple(range(start,start+len(pts))))
    g.materials.append(color)


def ashlar(g, width, height, rows):
    """Raised chipped faces on a shared mortar body; alternate half-stone joints."""
    for j in range(rows):
        bottom=j*height/rows+.008
        top=(j+1)*height/rows-.005
        n=max(1,round(width/.33))
        bounds=[0]+[(i+.49*(j%2))*width/n for i in range(n) if 0 < i+.49*(j%2) < n]+[width]
        for k,(a,b) in enumerate(zip(bounds,bounds[1:])):
            x0,x1=a-width/2+.008,b-width/2-.008
            notch=(.028,.019,.032)[(j+k)%3]
            outline=[(x0+notch,bottom),(x1,bottom+.002),(x1,top-.026),
                     (x1-notch,top),(x0,top-.003),(x0,bottom+.032)]
            cx,cz=(x0+x1)/2,(bottom+top)/2
            edge=[(x,-.007,z) for x,z in outline]
            topface=[(cx+(x-cx)*.958,-.020-.004*((j+k)%2),cz+(z-cz)*.91) for x,z in outline]
            face(g,topface,STONE[(j*2+k)%len(STONE)],(0,-1,0))
            for l in range(len(edge)):
                m=(l+1)%len(edge)
                face(g,[edge[l],edge[m],topface[m],topface[l]],
                     STONE[(j+k+2)%len(STONE)],(0,-1,0))


def court(g):
    clipped(g,0,0,0,3.84,3.84,.11,'bedrock',.21)
    clipped(g,0,0,.09,3.78,3.78,.06,'coping',.20)
    clipped(g,0,.11,.14,2.75,2.99,.47,'mortar',.11)
    for x,y,w,yaw in ((0,-1.386,2.50,0),(0,1.606,2.50,pi),
                      (1.376,.11,2.72,pi/2),(-1.376,.11,2.72,-pi/2)):
        wall=Joinery()
        ashlar(wall,w,.462,3)
        place(g,wall,x,y,.143,yaw)
    clipped(g,0,.11,.59,2.81,3.04,.083,'coping',.13)
    # Long shallow steps remain clear of the fire plinths and entrance columns.
    for i in range(7):
        edge=-1.88+i*.085
        depth=-.94-edge
        clipped(g,0,edge+depth/2,.142,1.13-i*.012,depth,(i+1)*.075,'stone_b',.024)
    for side in (-1,1):
        g.stick((side*.56,-1.865,.19),(side*.56,-1.27,.72),.087,'coping')
        for j in range(3):
            clipped(g,side*(.83+j*.34),-1.62,.145,.315,.33,.026,'stone_a',.029)


def tiled_roof(g,x,y,z,width,depth,rise,rows,columns,yaw=0):
    """Hand-split shingles following concave eaves; alternating laps show at RTS zoom."""
    roof=Joinery()
    w=width/2
    def pt(side,u,t,extra=0):
        return (side*w*(1-t),u,z+rise*(.78*t+.22*t*t)+extra)
    for side in (-1,1):
        for t,tt in ((0,.33),(.33,.66),(.66,1)):
            face(roof,[pt(side,-depth/2,t,-.014),pt(side,depth/2,t,-.014),
                       pt(side,depth/2,tt,-.014),pt(side,-depth/2,tt,-.014)],'fascia',(side,0,1))
        for row in range(rows):
            t0,t1=row/rows,(row+1)/rows
            bounds=[-.5*depth]+[(k+.5*(row%2))*depth/columns-depth/2
                                 for k in range(0,columns) if k+.5*(row%2)>0]+[depth/2]
            for j,(a,b) in enumerate(zip(bounds,bounds[1:])):
                s=.0026
                low=max(0,t0-.018)
                lip=.018+.003*((row+j)%3)
                base=[pt(side,a+s,low,lip),pt(side,b-s,low,lip),
                      pt(side,b-s,t1,.006),pt(side,a+s,t1,.006)]
                shade=SLATES[(row*13+j*19)%len(SLATES)]
                face(roof,base,shade,(side,0,1))
                face(roof,[base[0],base[1],pt(side,b-s,low,-.009),pt(side,a+s,low,-.009)],'fascia',(side,0,0))
        roof.stick((side*w,-depth/2,z),(side*w,depth/2,z),.055,'carving',n=5)
    for end in (-1,1):
        v=end*depth/2
        roof.front([(-w,z),(.0,z+rise),(w,z)],v,.012,'tar')
        proud=v+end*.025
        for k in range(-4,5):
            u=k*w/6
            top=z+rise*(1-abs(u)/w)-.024
            face(roof,[(u-.018,proud,z+.022),(u+.018,proud,z+.022),
                       (u+.018,proud,top),(u-.018,proud,top)],'heartwood',(0,end,0))
        for side in (-1,1):
            roof.stick((side*.56*w,proud+end*.009,z+.037),
                       (0,proud+end*.009,z+rise*.64),.042,'carving')
        diamond=[(0,z+.13*rise),(w*.126,z+.34*rise),
                 (0,z+.55*rise),(-w*.126,z+.34*rise)]
        face(roof,[(u,proud+end*.035,h) for u,h in diamond],'honey',(0,end,0))
        roof.stick((0,proud+end*.042,z+.13*rise),(0,proud+end*.042,z+.55*rise),.017,'carving')
        for side in (-1,1):
            pathway=[pt(side,v,t,.028) for t in (0,.27,.55,.8,1)]
            for a,b in zip(pathway,pathway[1:]):
                roof.stick(a,b,.071,'ridge',n=5)
    roof.stick((0,-depth/2,z+rise+.018),(0,depth/2,z+rise+.018),.062,'ridge',n=8)
    # Only a broken lip of hoarfrost survives on the leeward ridge.
    for j in range(columns):
        a=depth*((j+.07)/columns-.5)
        b=depth*((j+.91)/columns-.5)
        if j%5!=3:
            face(roof,[(.015,a,z+rise+.037),(.015,b,z+rise+.037),
                       (.038,b-.008,z+rise+.009),(.060+.009*(j%3),a+.009,z+rise-.019)],'snow',(1,0,1))
    place(g,roof,x,y,0,yaw)


def dragon(g,x,y,z,scale,yaw):
    """Carved longship head: curved neck, hollow jaw, swept horns and bronze cheek."""
    h=Joinery()
    def carve(route,mat,n=8):
        loops=[]
        for i,(xx,zz,depth,r) in enumerate(route):
            p,q=route[max(i-1,0)],route[min(i+1,len(route)-1)]
            a=Vector((q[0]-p[0],0,q[1]-p[1])).normalized()
            v=Vector((-a.z,0,a.x))
            loops.append([Vector((xx,0,zz))+v*(r*cos(j*tau/n))+Vector((0,depth*sin(j*tau/n),0))
                          for j in range(n)])
        h.rings(loops,mat)
    carve([(-.21,-.020,.05,.044),(-.090,.015,.055,.063),(-.028,.10,.053,.062),
           (-.036,.211,.053,.063),(-.006,.276,.061,.059),(.083,.298,.061,.055),
           (.151,.286,.046,.049),(.215,.249,.036,.031),(.231,.255,.022,.018)],'ridge',10)
    carve([(.045,.278,.041,.036),(.087,.225,.033,.028),(.136,.203,.024,.018),
           (.172,.212,.020,.011),(.188,.229,.007,.004)],'gilding')
    for s in (-1,1):
        # A small eye on both cheeks, a crest plume and tapered nostril decorations.
        h.stick((.083,s*.049,.305),(.093,s*.067,.308),.029,'soot',n=7)
        h.stick((.035,s*.041,.327),(-.055,s*.057,.377),.037,'gilding',.005,n=6)
        h.stick((.18,s*.025,.267),(.192,s*.032,.275),.014,'soot',n=5)
    for k in range(3):
        h.stick((-.052+.006*k,0,.119+.051*k),(-.133+.012*k,0,.157+.054*k),
                .042,'gilding',.006,n=6)
    h.verts=[v*scale for v in h.verts]
    place(g,h,x,y,z,yaw)


def shield(g,x,y,z,r,phase):
    s=Joinery()
    n=12
    ring=lambda rad,d:[(rad*cos(j*tau/n),d,rad*sin(j*tau/n)) for j in range(n)]
    rim=ring(r*.91,-.015)
    outer=ring(r,-.002)
    for i in range(n):
        j=(i+1)%n
        face(s,[outer[i],outer[j],rim[j],rim[i]],'gilding',(0,-1,0))
    for i in range(n):
        a=i*tau/n
        b=(i+1)*tau/n
        face(s,[(0,-.018,0),(r*.90*cos(a),-.018,r*.90*sin(a)),
                (r*.90*cos(b),-.018,r*.90*sin(b))],
             ('team' if phase%3 else 'carmine') if ((i+phase)%n)//4%2==0 else 'bone',(0,-1,0))
    rim=ring(r*.26,-.016)
    for i in range(n):
        face(s,[rim[i],rim[(i+1)%n],(0,-.048,0)],'iron',(0,-1,0))
    place(g,s,x,y,z)


def window(g,x,y,z,w,h):
    outline=[(-.5,0),(.5,0),(.5,.68),(.30,.89),(0,1),(-.30,.89),(-.5,.68)]
    def panel(f,d,tag):
        p=[(x+u*w*f,z+h*(.5+(v-.5)*f)) for u,v in outline]
        g.front(p,y+d,.012,tag)
    panel(1,0,'carving')
    panel(.80,-.009,'honey')
    for sign in (-1,1):
        g.stick((x-sign*w*.23,y-.018,z+.18*h),(x+sign*w*.24,y-.018,z+.72*h),.015,'cedar')


def hall_side(g,length,bays,eave,z,shields):
    # One bay is a visible window framed by two curved diagonal knees and a shield rail.
    pitch=length/bays
    for i in range(bays):
        x=-length/2+(i+.5)*pitch
        window(g,x,0,z+.15*eave,pitch*.48,eave*.60)
        if shields:
            shield(g,x,-.147,z+.078,.121,i)
    for j in range(bays+1):
        x=j*pitch-length/2
        g.box(x,-.06,z,.075,.095,eave,'carving')
        for sign in (-1,1):
            if not (j==0 and sign<0 or j==bays and sign>0):
                g.stick((x,-.105,z+eave*.63),(x+sign*pitch*.31,-.105,z+eave-.005),
                        .041,'cedar',n=4)
    g.box(0,-.04,z+eave-.045,length+.085,.12,.055,'heartwood')
    if shields:
        g.box(0,-.090,z+.068,length+.09,.075,.061,'heartwood')


def porch(g):
    for s in (-1,1):
        for y in (-1.415,-.90):
            spun(g,s*.446,y,[(.658,.092),(.718,.092),(.754,.076),(1.20,.070),
                              (1.246,.090),(1.288,.090),(1.349,.073)],8,
                 ['coping','carving','heartwood','ridge','carving','cedar'],pi/8)
            g.stick((s*.445,y,1.109),(s*.29,y,1.34),.063,'carving')
        crest_banner(g,s*.446,-1.50,1.331,.20,.45)
    g.box(0,-.944,.671,.79,.09,.70,'tar')
    for i in range(8):
        g.box((i-3.5)*.080,-1.000,.673,.075,.04,.575+.074*(1-abs(i-3.5)/3.5),'heartwood')
    for s in (-1,1):
        for z in (.784,1.093):
            g.box(.171*s,-1.025,z,.21,.023,.025,'iron')
        g.stick((s*.06,-1.023,.919),(s*.06,-1.042,.919),.027,'brass',n=7)
    tiled_roof(g,0,-1.078,1.31,1.31,.905,.815,5,8)
    for s in (-1,1):
        # Gold bands form a looped beak above each side of the foremost gable.
        g.stick((s*.621,-1.542,1.343),(s*.049,-1.542,2.045),.083,'gilding',n=5)
        dragon(g,s*.09,-1.535,2.014,.70,0 if s>0 else pi)
    for j in range(3):
        z=1.426+j*.109
        w=.227-.049*j
        g.stick((-w,-1.545,z),(0,-1.545,z+.103),.031,'carving')
        g.stick((0,-1.545,z+.103),(w,-1.545,z),.031,'carving')


def nave(g):
    g.box(0,.165,.655,2.38,2.21,.704,'cedar')
    for x,y,w,n,yaw in ((0,-.945,2.31,5,0),(0,1.274,2.31,5,pi),
                        (1.196,.165,2.11,5,pi/2),(-1.196,.165,2.11,5,-pi/2)):
        part=Joinery()
        hall_side(part,w,n,.705,.665,True)
        place(g,part,x,y,0,yaw)
    for s in (-1,1):
        # Long standards hang from the stone gallery coping, clear of the shield rail.
        for yy in (-.56,.71):
            cloth=Joinery()
            crest_banner(cloth,0,0,.704,.229,.374)
            place(g,cloth,s*1.410,yy,0,s*pi/2)
    tiled_roof(g,0,.165,1.355,2.54,2.68,.648,6,14,pi/2)
    g.box(0,.267,1.655,2.035,1.20,.525,'heartwood')
    for y,yaw in ((-.338,0),(.871,pi)):
        part=Joinery()
        hall_side(part,1.94,6,.405,1.76,False)
        place(g,part,0,y,0,yaw)
    tiled_roof(g,0,.266,2.159,1.532,2.39,.666,6,13,pi/2)
    for side in (-1,1):
        dragon(g,side*1.16,.267,2.847,1.20,0 if side>0 else pi)
    porch(g)


def brazier(g,x,y):
    spun(g,x,y,[(.152,.132),(.308,.130),(.337,.100),(.381,.068),(.445,.133),(.465,.143)],
         9,['bedrock','coping','iron','ridge','gilding'])
    g.pillar(x,y,.458,.120,.104,.025,'coalglow',9)
    for j in range(5):
        a=tau*j/5
        xx,yy=x+.066*cos(a),y+.066*sin(a)
        p=[(xx,yy,.475),(xx+.014*cos(a+.4),yy+.014*sin(a+.4),.544),
           (xx+.012*cos(a),yy+.016*sin(a),.583+.060*(j%2))]
        g.stick(p[0],p[1],.064,'coalglow',.054,n=5)
        g.stick(p[1],p[2],.054,'firegold',.004,n=5)


def watchtower(g,x,y):
    n=8
    phase=pi/8
    for j,(z,r,h) in enumerate(((.137,.388,.095),(.218,.353,.526),(.729,.358,.072),
                                (.787,.281,.478),(1.244,.301,.105))):
        spun(g,x,y,[(z,r),(z+h*.86,r),(z+h,.95*r)],n,
             [('coping' if j%2==0 else 'mortar')]*2,phase)
    for z,r,height,rows in ((.235,.353,.503,3),(.812,.281,.432,2)):
        for k in range(n):
            a=phase+(k+.5)*tau/n
            p=Joinery()
            ashlar(p,2*r*sin(pi/n)-.01,height,rows)
            if r<.3 and k%2==0:
                p.front([(-.025,.07),(.025,.07),(.025,.204),(0,.239),(-.025,.204)],-.027,.012,'soot')
            place(g,p,x+r*cos(pi/n)*cos(a),y+r*cos(pi/n)*sin(a),z,a+pi/2)
    for i in range(n):
        a=i*tau/n+phase
        xx,yy=x+.273*cos(a),y+.273*sin(a)
        g.pillar(xx,yy,1.337,.045,.036,.534,'carving',7)
        end=(x+.273*cos(a+tau/n),y+.273*sin(a+tau/n))
        g.stick((xx,yy,1.478),(*end,1.478),.026,'heartwood')
        g.stick((xx,yy,1.688),(*end,1.845),.041,'cedar')
        if i%2==0:
            b=Joinery()
            crest_banner(b,0,0,1.389,.176,.334)
            place(g,b,x+.31*cos(a),y+.31*sin(a),0,a+pi/2)
    spun(g,x,y,[(1.337,.344),(1.365,.347),(1.393,.322)],8,['cedar','gilding'],phase)
    spun(g,x,y,[(1.852,.360),(1.902,.378),(1.940,.433)],8,['cedar','fascia'],phase)
    for row in range(4):
        rr=.445*(1-row/4)**1.3
        neck=.445*(1-(row+1)/4)**1.3+.011
        spun(g,x,y,[(1.928+row*.151,rr),(1.947+row*.151,rr),(2.096+row*.151,neck)],8,
             ['fascia',SLATES[row]],phase)
    spun(g,x,y,[(2.545,.024),(2.562,.045),(2.596,.034),(2.685,.004)],8,
         ['gilding','ridge','gilding'],phase)


def build(directory):
    reset_scene()
    g=Joinery()
    court(g)
    nave(g)
    watchtower(g,-1.495,-1.00)
    watchtower(g,1.495,.99)
    for x in (-.80,.80):
        brazier(g,x,-1.67)
    model=finish_building(g,ID,PAINT)
    model.data.calc_loop_triangles()
    count=len(model.data.loop_triangles)
    print(f'{ID}: {count:,} triangles',flush=True)
    if not 11000 <= count <= 16000:
        raise ValueError(f'Unexpected royal-hall triangle count {count}')
    directory.mkdir(parents=True,exist_ok=True)
    export_glb(str(directory/(ID+'.glb')),export_yup=True,export_tangents=True,
               export_vertex_color='ACTIVE')


if __name__=='__main__':
    out,only=generator_args(default_directory=Path(__file__).resolve().parents[2]/'client/public/assets/models/buildings')
    for _ in selected_assets((ID,),only,key=str):
        build(out)
