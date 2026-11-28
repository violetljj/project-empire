"""The weathered roadside timber obstacle, with exposed heartwood and worn metalwork."""
from math import cos, sin, tau
from random import Random
from mathutils import Vector
from building_craft import Joinery
from civ6_details import face
from gen_courts import tube
from landmark6_carving import hoop


STAKE_PAINT = {
    'weathered': ('75614e','bark'), 'ridge': ('907657','bark'),
    'split': ('594b40','bark'), 'sapwood': ('ccab7e','wood'),
    'pale_cut': ('ddc29b','endgrain'), 'endcut': ('bb9466','endgrain'),
    'iron_band': ('555250','cast_iron'), 'iron_edge': ('856753','steel'),
    'dome_nail': ('8c7b67','cast_iron'), 'rope_fibre': ('b99a70','rope'),
    'soilclod': ('73614f','earth'), 'siltpatch': ('8d7b60','earth'),
    'fieldrock': ('96938a','granite'), 'strawblade': ('97895b','cloth'),
}


def frame(a,b):
    axis=(b-a).normalized()
    u=axis.cross(Vector((0,1,0))).normalized()
    return axis,u,axis.cross(u)


def log(g,a,b,r,seed,taper):
    axis,u,v=frame(a,b)
    n=12 if taper else 20
    angles=[i*tau/n for i in range(n)]
    facet=[1+.075*sin(7*t+.41*seed)+.035*cos(3*t+.18*seed) for t in angles]
    span=((0,.90),(.17,.99),(.60,1),(.79,.91),(.86,.72),(1,.075)) if taper else (
        (0,.93),(.017,1),(.27,.99),(.55,.98),(.78,1.01),(.985,.97),(1,.87))
    loops=[]
    for level,(t,k) in enumerate(span):
        loop=[]
        for j,deg in enumerate(angles):
            shift=.008*sin(j*7+seed) if level==3 and taper else 0
            drift=.004*sin(t*3.5+seed)
            radial=k*r*facet[j]*(1+.015*cos(t*8+j))
            loop.append(a.lerp(b,t+shift)+(cos(deg)*u+sin(deg)*v)*radial+u*drift)
        loops.append(loop)
    colors=['endcut']
    for level in range(len(loops)-1):
        for j in range(n):
            if taper and level>=3:
                colors.append(('pale_cut','endcut','sapwood','pale_cut')[j%4])
            else:
                colors.append(('weathered','ridge','weathered','split','weathered')[(j+seed)%5])
    g.rings(loops,colors+['pale_cut'])
    # Thin lifted bark plates catch the light on the trunk between the metal details.
    for j in range(n if not taper else n//2):
        angle=angles[j]
        radial=u*cos(angle)+v*sin(angle)
        tangent=v*cos(angle)-u*sin(angle)
        start=.12+.11*sin(j*7.1+seed)
        end=min(.76,start+.24+.1*cos(j*5.9+seed))
        pa=a.lerp(b,start)+radial*(r*facet[j]*1.01)
        pb=a.lerp(b,end)+radial*(r*facet[j]*1.01)
        mid=pa.lerp(pb,.48)+radial*.005
        face(g,[pa,mid+tangent*.006,pb,mid-tangent*.004],'ridge',tuple(radial))
    return axis,u,v


def ferrule(g,center,axis,u,v,r,width):
    n=12
    circles=[(k*width,r*rad) for k,rad in ((-.50,.99),(-.43,1.045),(.41,1.045),(.50,.99))]
    rings=[[center+axis*d+(u*cos(tau*j/n)+v*sin(tau*j/n))*rr for j in range(n)] for d,rr in circles]
    # The sleeve has an open centre: only the flared lips and the outside are visible.
    for j in range(n):
        k=(j+1)%n
        radial=(u*cos(tau*(j+.5)/n)+v*sin(tau*(j+.5)/n))
        for q,material in enumerate(('iron_edge','iron_band','iron_edge')):
            face(g,[rings[q][j],rings[q][k],rings[q+1][k],rings[q+1][j]],material,radial)
    for j in range(3):
        rad=u*cos(j*tau/3+.18)+v*sin(j*tau/3+.18)
        p=center+rad*(r*1.046)
        g.stick(p,p+rad*.005,width*.24,'dome_nail',width*.16,6)


def field_stakes():
    g=Joinery()
    rng=Random(18277)
    # The shallow mat follows the three groups of feet, then tapers at either end.
    rim=[]
    for side in (-1,1):
        for k in range(17):
            t=(k if side<0 else 16-k)/16
            shoulder=min(1,.20+5*min(t,1-t))
            width=shoulder*(.179+.025*cos(6*tau*t+.25)+.009*rng.random())
            rim.append((.934*(t-.5),side*width))
    rings=[[(x,y,0) for x,y in rim],
           [(.962*x,.874*y,.0055+.003*sin(k)) for k,(x,y) in enumerate(rim)],
           [(.904*x,.777*y,.013+.003*sin(1.5*k)) for k,(x,y) in enumerate(rim)]]
    g.rings(rings,['soilclod']+['siltpatch']*len(rim)+['soilclod']*(len(rim)+1))
    a,b=Vector((-.453,.0,.235)),Vector((.453,.004,.245))
    axis,u,v=log(g,a,b,.075,5,False)
    for t in (.057,.389,.61,.942):
        ferrule(g,a.lerp(b,t),axis,u,v,.077,.035)
    for t,normal in ((0,-1),(1,1)):
        center=a.lerp(b,t)+axis*normal*.001+u*.001
        for rr in (.018,.033,.052):
            hoop(g,center,u,v,rr,.0015,'sapwood',19)
        for j in range(3):
            angle=1.9*j+.1
            rad=cos(angle)*u+sin(angle)*v
            g.stick(center+rad*.030,center+rad*.064,.0027,'split',.0014)
    for i,x in enumerate((-.290,0,.291)):
        for s in (-1,1):
            a=Vector((x+s*.036,-s*.168,.015))
            b=Vector((x-s*.035,s*(.141+.013*sin(i)),.489+.018*cos(i*3+s)))
            axis,u,v=log(g,a,b,.041,3*i+s+2,True)
            for t in (.18,.748):
                ferrule(g,a.lerp(b,t),axis,u,v,.042 if t<.3 else .04,.030)
        # The relief around the central join is drawn as an ornamental crossed cord.
        for turn in range(3):
            line=[]
            for j in range(19):
                angle=tau*j/18
                line.append((x+(.066+.002*sin(3*angle))*cos(angle),
                             .079*sin(angle),.231+turn*.009+.019*cos(angle)*(-1 if turn%2 else 1)))
            tube(g,line,.0065,'rope_fibre',5)
    for i in range(22):
        x,y=rng.uniform(-.435,.435),rng.uniform(-.17,.17)
        r=rng.uniform(.009,.023)
        c=rng.uniform(0,tau)
        rings=[[(x+w*r*cos(c+j*tau/6),y+w*.8*r*sin(c+j*tau/6),z+.002*sin(j*4+i)) for j in range(6)]
               for w,z in ((.65,.015),(1,.017+r*.29),(.43,.017+r*.80))]
        g.rings(rings,'fieldrock' if i%4 else 'soilclod')
        for j in range(3):
            angle=c+j*2.1
            tip=(x+.02*cos(angle),y+.02*sin(angle),.04+.024*rng.random())
            face(g,[(x-.0025,y,.018),(x+.003,y+.002,.018),tip],'strawblade',(0,-1,1))
    return [('field_stakes',g)]
