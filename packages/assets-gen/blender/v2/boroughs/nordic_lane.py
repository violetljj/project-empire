"""Joinery for the frost quay: pegged logs, knee braces and open work bays."""
from math import cos, sin, tau

from nordic_viking_keel import timber


def pier(k,x,y,base,head,size=.078):
    # Feet are broad glacial cobbles, not a continuous concrete skirt.
    k.drum((x,y,.028),size*1.17,size*.90,base-.018,6,'sill')
    k.drum((x,y,base-.012),size*.98,size*.88,.045,6,'quarry')
    timber(k,(x,y,base),(x,y,head),size,'tar')
    k.box((x,y,head-.073),(size*1.32,size*1.35,.051),'cut')


def wall(k,a,b,base,head,tone):
    """Six hewn logs, each one bellied; end grain exposed beyond the joint."""
    x,y=a
    u,v=b
    length=((u-x)**2+(v-y)**2)**.5
    dx,dy=(u-x)/length,(v-y)/length
    h=(head-base)/6
    for i in range(6):
        z=base+i*h
        end=.058 if i%2 else .034
        course=[(0,0),(.027,.21),(.031,.77),(0,1),(-.03,1),(-.03,0)]
        ring=[(x+dy*r-dx*end,y-dx*r-dy*end,z+h*t) for r,t in reversed(course)]
        far=[(a+dx*(length+2*end),b+dy*(length+2*end),c) for a,b,c in ring]
        k.join(ring,far,'tar' if not i else tone)
        k.panel(ring[::-1],'cut')
        k.panel(far,'cut')


def lodge(k,left,right,front,back,base,head,tone='oak'):
    corners=[(left,front),(right,front),(right,back),(left,back)]
    for i,corner in enumerate(corners):
        wall(k,corners[i-1],corner,base,head,tone)
        pier(k,*corner,max(.079,base),head,.086)
    x,y=(left+right)*.5,(front+back)*.5
    for h in [base,head]:
        k.box((x,y,h),(right-left+.12,back-front+.12,.072),'tar')
    # The floor and the full height of the side sill stay visible on stilts.
    if base>.15:
        for t in [front+.088,back-.088]:
            timber(k,(left-.134,t,base-.067),(right+.134,t,base-.067),.081,'oak')
        for side in [left,right]:
            pier(k,side,y,base,head,.073)
    # Service side faces the next lane: brace the corner and vent the loft.
    height=head-base
    timber(k,(right,back+.038,base+.115),(right-height*.51,back+.038,head-.03),.056,'tar')
    u=left+(right-left)*.366
    z=head-height*.471
    k.box((u,back+.042,z),(.282,.026,.179),'shade')
    for i in [-1,0,1]:
        timber(k,(u+i*.079,back+.056,z-.088),(u+i*.079,back+.056,z+.086),.025,'cut')
    timber(k,(u-.193,back+.066,z+.092),(u+.193,back+.066,z+.092),.057,'oak')
    timber(k,(u-.169,back+.066,z-.091),(u+.169,back+.066,z-.091),.038,'cut')


def doorway(k,x,y,base,w,h):
    k.door(x,y,base,w,h)
    for side in [-1,1]:
        u=x+side*w*.495
        timber(k,(u,y-.019,base),(u,y-.019,base+h+.028),.052,'cut')
    timber(k,(x-.147,y-.048,base+h*.21),(x+.129,y-.048,base+h*.677),.036,'tar')
    k.drum((x+.086,y-.058,base+h*.422),.025,.033,.046,6,'bronze')


def porch(k,x,wall_y,edge,width,base,head):
    """A real inset: a dry walk, knee braces, then the door behind the posts."""
    span=wall_y-edge
    for i in range(4):
        k.box((x,wall_y-span*(i+.5)/4,base-.021),
              (width+.184,.246*span,.044),'oak' if i%3 else 'cut')
    timber(k,(x-width*.59,edge,head-.038),(x+width*.59,edge,head-.038),.108,'tar')
    timber(k,(x-width*.58,edge-.019,head-.081),(x+width*.58,edge-.019,head-.081),.052,'cut')
    for side in [-1,1]:
        u=x+side*.5*width
        pier(k,u,edge+.044,max(base,.079),head,.093)
        timber(k,(u,edge+.044,head-.306),(u-side*.187,edge,head-.065),.063,'oak')
        timber(k,(u,edge-.087,head-.021),(u,wall_y+.079,head-.021),.085,'oak')
        timber(k,(u,edge-.045,base-.042),(u,wall_y,base-.042),.067,'tar')


def light(k,x,y,z,w,h,west=False):
    """A pair of hinged shutters pitched out to let warm light escape."""
    def p(a,b,c):
        return (x-b,y+a,z+c) if west else (x+a,y-b,z+c)
    for sign in [-1,1]:
        a=sign*w*.49
        timber(k,p(a,.015,0),p(a,.015,h),.043,'tar')
        k.sheet([p(a,.019,0),p(a,.019,h),p(a*1.63,.081,h),p(a*1.63,.081,0)],'cut')
        timber(k,p(a,.023,.036),p(a*1.63,.087,.036),.023,'iron')
    k.sheet([p(-w*.5,0,0),p(w*.5,0,0),p(w*.5,0,h),p(-w*.5,0,h)],'honey')
    timber(k,p(0,.018,0),p(0,.018,h),.028,'tar')
    timber(k,p(-w*.5,.018,h*.56),p(w*.5,.018,h*.56),.019,'tar')
    for t in [0,h]:
        timber(k,p(-w*.68,.027,t),p(w*.68,.027,t),.056,'cut')


def gable(k,x,front,back,half,head,rise,mat):
    """A cross-gable tied straight into the larger roof, with overhung courses."""
    def p(a,b,dz=0):
        return (x+half*a,front+(back-front)*b,
                head+rise*(1-abs(a))**1.22+.06*(1-b)**2+dz)
    for sign in [-1,1]:
        for j in range(3):
            a,b=sign*j/3,sign*(j+1)/3
            k.sheet([p(a,0),p(b,0),p(b,1),p(a,1)],'tar')
            k.sheet([(x,front+.011,head-.01),p(a,0),p(b,0)],'oak')
            timber(k,p(a,0,.026),p(b,0,.026),.057,'cut')
            timber(k,p(a,1),p(b,1),.047,'tar')
            for i in range(5):
                l,r=i*.194+.026,i*.194+.216
                color='slate' if (i*3+sign+j)%5==0 else mat
                k.sheet([p(a,l,.014),p(b,l,.044),p(b,r,.044),p(a,r,.014)],color)
        timber(k,p(sign,0),p(sign,1),.061,'oak')
        timber(k,p(0,-.027,.032),(x+sign*.117,front-.016,head+rise+.206),.046,'cut')
    timber(k,p(0,0,.05),p(0,1,.03),.069,'tar')
    timber(k,(x-half,front,head),(x+half,front,head),.066,'cut')
    timber(k,(x,front-.016,head),p(0,0,.021),.051,'tar')
    for s in [-1,1]:
        timber(k,(x+s*half*.65,front-.022,head+.026),
               (x,front-.023,head+rise*.49),.029,'cut')


def sail(k,x,root,width,depth,z,fall,tone):
    """Roped sun cloth; the low, scalloped corners belong to the workbench."""
    def p(i,j):
        a=i/7
        return (x+(a-.5)*width,root-depth*j,
                z-fall*j-.163*j*(1-j)-.26*a*(1-a)-.021*(i%2))
    for i in range(7):
        for lo,hi in [(0,.5),(.5,1)]:
            k.sheet([p(i,lo),p(i+1,lo),p(i+1,hi),p(i,hi)],'linen' if i in [1,5] else tone)
        a,b=p(i,1),p(i+1,1)
        v=(a[0]+width/14,a[1]-.016,min(a[2],b[2])-.086)
        k.sheet([a,b,v],'linen' if i in [1,5] else tone)
    for i in [0,7]:
        a,b=p(i,0),p(i,1)
        timber(k,(b[0],b[1],.035),b,.046,'oak')
        timber(k,a,b,.047,'tar')
    timber(k,p(0,1),p(7,1),.037,'cut')
    timber(k,p(0,0),p(7,0),.054,'tar')


def tun(k,x,y,z,r,open_top=False):
    """Sloped staves under iron hoops. Leave headroom for the mash paddle."""
    def ring(t,a):
        return [(x+r*a*cos(i*tau/10),y+r*a*sin(i*tau/10),z+t*r) for i in range(10)]
    for i,(a,b) in enumerate(zip([0,.23,.4,1.05,1.58,1.76],[.23,.4,1.05,1.58,1.76,1.92])):
        k.join(ring(a,1-.172*(1-a)**2),ring(b,1-.172*(1-b)**2),
               ['oak','iron','cut','oak','iron','cut'][i])
    k.panel(ring(1.92,.85),'cut')
    k.panel(ring(1.922,.727),'honey' if open_top else 'oak')
    if open_top:
        timber(k,(x,y,z+1.92*r),(x-.087,y+.151,z+2.83*r),.039,'cut')
        for i in range(4):
            k.dome((x+.07*cos(1.3*i),y+.053*sin(1.3*i),z+1.922*r),r*.32,.052,6,'linen',rings=2)
