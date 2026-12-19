"""Cast bolt guns, warping gear and storm lights. The shore is local south."""
from math import cos, sin, tau

from siege_fittings import axle, turn


def gun(k,x,y,z,yaw,s=1.,*,sleeve='smoke',trim='gold',wood='oak',twin=False,
        binding=None):
    """A compact pivot mount. Yaw from south; positive turns to starboard in plan.

    Leave the muzzle dark and hollow. Neither a land carriage on wheels nor the
    large powder siege cannon: a short, banded tube trained over the sea wall.
    """
    start=len(k.verts)
    radius=.299 if twin else .247
    k.drum((0.,0.,-.009),radius,radius*.944,.079,12,'tar')
    k.drum((0.,0.,.052),radius*.963,radius*.89,.052,12,trim)
    k.drum((0.,0.,.093),radius*.76,radius*.838,.114,10,wood)
    k.box((0.,-.007,.199),(.695 if twin else .507,.408,.093),'tar')
    k.box((0.,.086,.249),(.558 if twin else .391,.177,.069),'cut')
    axle(k,0.,-.021,.359,.746 if twin else .565,.044,'iron')
    for side in (-1,1):
        u=side*(.292 if twin else .189)
        k.extrude([(u-.048,v,h) for v,h in
                   ((-.212,.208),(.206,.208),(.169,.306),(.068,.411),
                    (-.086,.411),(-.173,.342))],(.096,0.,0.),wood)
        axle(k,u+side*.057,-.021,.359,.077,.08,'iron')
        axle(k,u+side*.096,-.021,.359,.058,.053,trim,6)
        k.box((u,.153,.24),(.109,.055,.146),'iron')
    for u in ((-.136,.136) if twin else (0.,)):
        n=8 if twin else 10
        def ring(v,r):
            r*=.78 if twin else 1.
            return [(u+r*cos(i*tau/n),-.019-v*.957+.29*r*sin(i*tau/n),
                     .384+.29*v+.957*r*sin(i*tau/n)) for i in range(n)]
        a=ring(-.248,.045)
        k.panel(a[::-1],trim)
        ends=((.424,.108,sleeve),(.461,.14,trim),(.531,.141,'iron'),
              (.564,.133,trim),(.564,.09,trim),(.395,.081,'shade'))
        if binding:
            ends=((.259,.127,sleeve),(.273,.147,binding),(.331,.145,binding),
                  (.342,.123,'iron'),(.472,.115,sleeve),(.48,.131,trim),
                  (.558,.132,'iron'),(.558,.094,'sill'),(.423,.087,'shade'))
        for v,r,m in ((-.192,.066,trim),(-.151,.154,'iron'),(-.081,.16,trim),
                      (.074,.142,sleeve),(.092,.157,trim),(.142,.155,trim),
                      (.158,.135,'iron'),*ends):
            b=ring(v,r)
            k.join(a,b,m)
            a=b
        k.panel(a,'shade')
    for i in range(start,len(k.verts)):
        u,v,h=k.verts[i]
        k.verts[i]=(s*u,s*v,z+s*h)
    turn(k,start,x,y,yaw)


def light(k,x,y,z,r,*,wire='iron',copper='gold'):
    """A ribbed storm lantern with a lens, broad drip skirt and vent."""
    def point(a,t,h):
        return x+r*t*cos(a),y+r*t*sin(a),z+r*h
    k.drum((x,y,z-.05*r),1.19*r,1.27*r,.31*r,8,wire)
    k.drum((x,y,z+.23*r),1.11*r,.89*r,.245*r,8,copper)
    k.drum((x,y,z+.447*r),.831*r,1.026*r,.71*r,8,'spice')
    k.drum((x,y,z+1.134*r),1.026*r,.876*r,.84*r,8,'amber')
    for i in range(6):
        a=tau*i/6
        k.beam(point(a,.913,.29),point(a,1.056,1.08),r*.125,r*.137,wire)
        k.beam(point(a,1.056,1.08),point(a,.935,2.04),r*.127,r*.122,wire)
    k.drum((x,y,z+1.882*r),1.16*r,1.35*r,.214*r,8,wire)
    k.drum((x,y,z+2.093*r),1.36*r,.369*r,.58*r,8,copper)
    k.drum((x,y,z+2.64*r),.353*r,.249*r,.36*r,7,wire)


def hawsers(k,f,u,z,span,*,out=.01,fall=.16):
    """Two heavy bitts with a pair of unequal hanging bights."""
    for s in (-1,1):
        v=u+s*span*.5
        f.bar(k,v,out,z,.117,.171,.29,'tar')
        f.bar(k,v,out+.021,z+.097,.153,.175,.047,'iron')
        f.bar(k,v,out+.055,z+.066,.128,.16,.042,'reed')
    for j in range(2):
        def p(i):
            t=i/6
            return f(u+span*(t-.5),out+.108+.028*j+.043*t*(1-t),
                     z+.062-4*t*(1.-t)*fall*(1.+.473*j))
        for i in range(6):
            k.beam(p(i),p(i+1),.027,.029,'reed' if not j else 'cut')


def hatch(k,x,y,z,*,w=.326,d=.288,wood='oak'):
    """A companionway grating with an iron band at either end."""
    k.box((x,y,z+.012),(w,d,.046),'shade')
    for i in range(5):
        k.box((x+w*.189*(i-2),y,z+.039),(.112*w,d*.971,.036),wood)
    for s in (-1,1):
        k.box((x,y+s*d*.373,z+.058),(w*1.03,.051,.032),'iron')
