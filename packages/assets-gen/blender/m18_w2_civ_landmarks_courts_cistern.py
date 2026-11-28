"""Two stacked Roman arcades, a stepped porphyry cistern and bronze valve."""
from math import cos, pi, sin, sqrt, tau
from mathutils import Vector
from building_craft import Joinery
from royal_masonry import place, spun
from m18_w2_civ_landmarks_courts_carving import arch, courses, curve, flag, pitched, star, tiles


def ripple(x,y):
    d=sqrt(x*x+(y-.133)**2)
    return .003*sin(31*x+8*y)+.0025*cos(29*y-6*x)+.009*cos(d*46)/(1+4*d)


def water(g):
    nx,ny=32,28
    start=len(g.verts)
    for row in range(ny+1):
        for col in range(nx+1):
            x=(col/nx-.5)*1.243
            y=-.171+(row/ny-.5)*1.148
            g.verts.append(Vector((x,y,.134+ripple(x,y))))
    for j in range(ny):
        for i in range(nx):
            a=start+j*(nx+1)+i
            g.faces.append((a,a+1,a+nx+2,a+nx+1))
            g.materials.append('ca_water')
    # Broken highlights gather around the impact and disappear toward the quiet rim.
    for j,r in enumerate((.039,.073,.104,.161,.227)):
        for k in range(3):
            a=tau*k/3+j*.58
            xyz=[]
            for t in range(13):
                u=a+t*.092
                x,y=r*cos(u),.133+.78*r*sin(u)
                xyz.append((x,y,.138+ripple(x,y)))
            curve(g,xyz,.0018 if j>2 else .003,'ca_spray',5)
    stream=[]
    for k in range(5):
        t=k/4
        stream.append([(t*.060-.030+.002*sin(j*.52+t),.388-.255*j/20+.002*cos(j*.71+t),
                        1.112-.969*(j/20)**2) for j in range(21)])
    for k in range(4):
        for j in range(20):
            corners=[stream[k][j],stream[k+1][j],stream[k+1][j+1],stream[k][j+1]]
            start=len(g.verts)
            g.verts.extend(Vector(p) for p in corners)
            g.faces.append((start,start+3,start+2,start+1))
            g.materials.append('ca_aqua' if k%3==0 else 'ca_spray')
    for i in range(3):
        phase=i*tau/5
        pts=[]
        for j in range(21):
            t=j/20
            pts.append((.017*cos(phase)+.030*cos(phase)*t+.003*sin(8*t+phase),
                        .392-.259*t+.01*sin(phase),1.115-.963*t*t))
        curve(g,pts,.009-.002*(i%2),'ca_spray' if i in (1,4) else 'ca_aqua',7)


def aqueduct_tier(g,base,span,count,jamb,rise,thick,top):
    y=.630
    bay=span/count
    radius=bay*.387
    band=.055 if count==3 else .032
    for i in range(count):
        x=span*((i+.5)/count-.5)
        arch(g,x,y-thick/2,base,radius,jamb,rise,band,thick,
             ['ca_pale','ca_brick','ca_pale','ca_clay'],False,18 if count==3 else 14,(top,'ca_brick'))
    for i in range(count+1):
        x=span*(i/count-.5)
        width=bay-2*radius
        g.box(x,y,base,width,thick,jamb,'ca_joint')
        rows=8 if count==3 else 5
        for j in range(rows):
            z=base+j*jamb/rows
            g.bevel_box(x,y,z,width+.011,thick+.008,jamb/rows-.003,
                        'ca_brick' if j in (3,4) else ('ca_ash','ca_pale')[j%2],.008)
        for k in (0,.87,.96):
            g.bevel_box(x,y,base+k*jamb,width+.034,thick+.040,.037,'ca_pale',.008)
    # Individually cut cladding stops at the curved extrados, leaving both faces open.
    for s in (-1,1):
        detail=Joinery()
        def opening(u,z):
            idx=min(count-1,max(0,int((u+span/2)/bay)))
            dx=abs(u-span*((idx+.5)/count-.5))
            R=radius+band+.008
            if dx>R: return False
            return z<base+jamb+(rise+band)*sqrt(max(0,1-(dx/R)**2))+.019
        courses(detail,0,0,base+jamb,span,top-base-jamb,
                6 if count==3 else 5,round(span*17),
                ('ca_brick','ca_brick','ca_clay','ca_rose'),opening)
        place(g,detail,0,y+s*thick/2,0,0 if s<0 else pi)
    for j in range(14):
        x=span*((j+.5)/14-.5)
        g.bevel_box(x,y,top-.005,span/14-.002,thick+.043,.047,'ca_cream' if j%4 else 'ca_ash',.007)


def basin(g):
    g.bevel_box(0,0,0,1.86,1.86,.105,'ca_ash',.024)
    # Each coping spans two faces of the tank. The rose courses descend into the water.
    for s in (-1,1):
        for i in range(11):
            y=(i/11-.5)*1.83+.082
            g.bevel_box(s*.845,y,.104,.169,.167,.171,'ca_ash' if i%4 else 'ca_pale',.009)
            g.bevel_box(s*.845,y,.274,.180,.166,.027,'ca_pale',.006)
        for row in range(3):
            for j in range(11):
                y=-.176+(j-5)*.130
                g.bevel_box(s*(.645+.039*row),y,.124+.035*row,.048,.129,.050,
                            'ca_rose' if (row+j)%4 else 'ca_clay',.006)
    for row in range(3):
        for j in range(12):
            x=(j-5.5)*(.113+.004*row)
            for y in (-.771-.044*row,.428+.04*row):
                g.bevel_box(x,y,.104,.112+.004*row,.070,.059+.043*row,'ca_rose',.005)
    tiles(g,0,.632,.105,1.58,.43,12,4,('ca_ash','ca_pale','ca_ash'))
    water(g)


def valve(g):
    x,y=.684,-.281
    g.bevel_box(x,y,.209,.324,.332,.109,'ca_ash',.009)
    for s in (-1,1):
        for t in (-1,1):
            g.bevel_box(x+s*.127,y+t*.114,.309,.060,.068,.270,'ca_pale',.008)
    roof=Joinery()
    pitched(roof,0,0,.583,.398,.337,.125,4,7,('ca_clay','ca_brick','ca_rose'))
    place(g,roof,x,y,0,pi/2)
    wy=y-.144
    curve(g,[(x+.098*cos(t*tau/40),wy,.433+.098*sin(t*tau/40)) for t in range(40)],
          .014,'ca_gilt',8,True)
    g.stick((x,y+.034,.433),(x,wy-.023,.433),.049,'ca_gilt',n=12)
    for j in range(6):
        a=j*tau/6
        g.stick((x,wy,.433),(x+.095*cos(a),wy,.433+.095*sin(a)),.020,'ca_gilt',n=7)


def aqueduct_cistern(g):
    basin(g)
    aqueduct_tier(g,.113,1.666,3,.501,.238,.330,.948)
    aqueduct_tier(g,.990,1.666,6,.196,.137,.249,1.405)
    for i in range(18):
        x=1.75*((i+.5)/18-.5)
        for y in (.493,.771):
            g.bevel_box(x,y,1.439,.096,.063,.080,'ca_pale' if i%4 else 'ca_ash',.007)
    for j in range(4):
        x=(j/3-.5)*1.666
        for s in (-1,1):
            g.bevel_box(x,.63+s*.136,1.470,.123,.108,.082,'ca_ash',.009)
            g.bevel_box(x,.63+s*.136,1.551,.136,.125,.034,'ca_cream',.007)
    g.box(0,.631,1.445,1.75,.230,.016,'ca_water')
    for s in (-1,1):
        x=s*.837
        for j in range(14):
            z=.113+j*.096
            g.bevel_box(x,.63,z,.131,.371,.094,'ca_brick' if j in (4,5,9,12) else 'ca_ash',.006)
    # The sluice spills from a stone lion-mouth lip in the lower cornice.
    for x in (-.055,.055): g.box(x,.452,1.078,.031,.139,.071,'ca_cream')
    g.box(0,.442,1.062,.141,.155,.031,'ca_pale')
    g.box(0,.463,1.096,.083,.123,.018,'ca_water')
    g.box(0,.514,1.059,.142,.086,.10,'ca_ash')
    # Outside pipe and flanged bends return the water supply to the winch shelter.
    pipe=[(.782,.652,1.536),(.819,.614,1.544),(.866,.55,1.536),(.894,.464,1.501),
          (.903,.425,1.445),(.903,.420,.438),(.895,.403,.394),(.855,.354,.365),
          (.81,.260,.362),(.811,-.114,.363),(.775,-.17,.37),(.729,-.175,.414)]
    curve(g,pipe,.026,'ca_gilt',12)
    for z in (.468,.749,1.01,1.312): spun(g,.903,.420,[(z,.030),(z+.008,.035),(z+.025,.035),(z+.032,.029)],
                                            12,['ca_iron','ca_gilt','ca_iron'])
    valve(g)
    flag(g,-.805,.432,1.111,.153,.521)
    star(g,-.805,.425,.89,.047,'ca_gilt',8)
