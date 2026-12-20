"""Work linen: the same cutting pattern drives the mesh and the PBR folds."""
from math import sin, cos
import numpy as np

from artisan_people import ramp, bell

# Centre back UV seam; front is a=0. The neck binding stands above the yoke.
# Rows 9-11 gather above the belt, 12-13 are caught under it.
PANELS = [(583,28,29),(589,34,36),(577,39,40),(565,62,45),
          (555,84,51),(537,94,61),(514,95,66),(487,88,66),
          (462,83,62),(444,84,65),(426,92,70),(415,83,61),
          (398,67,54),(378,78,62),(351,91,75),(310,99,81),(288,100,82)]
SLEEVES = [(551,9,13,54,0),(550,25,32,74,.19),(536,31,39,86,.5),
           (512,34,40,98,.87),(487,32,36,109,1),(472,36,39,115,1),
           (463,29,33,117,.93),(461,34,37,118,.92),(444,33,34,124,.51),
           (441,17,17,126,.48)]


def pleat(a,j):
    # Vertical furrows narrow into the cinch. One diagonal compression
    # under the bag strap interrupts the longer vertical lines.
    drop = ramp(j,12,16)
    b = a+.122*np.sin(3*a+.52) + .10*np.sin(2*a-.48)*drop
    fan = 7*b-.35+.38*np.sin(2*a+j*.37)
    ridges = .79*np.cos(fan)-.29*np.cos(2*fan+.33)+.24*np.sin(4*b+.43)
    pinch = np.cos(2.24*j+3.8*np.sin(a)+.7*np.sin(3*a))
    return (ridges*(.3+.74*drop+.42*bell(j,9.7,2.4))+
            pinch*(.92*bell(j,9.65,1.94)+.41*bell(j,6,1.1)))


def body(row,a,t,j):
    h,rx,rz=row
    front=max(0,cos(a))
    side=sin(a)
    # Sloping trapezius, deeper split only on the chest.
    y=h-front**7*[28,26,24,18,9,3,0][min(j,6)]
    y+=side**2*(4 if j==3 else 1)-3.7*side*bell(j,4,2)
    tension=pleat(a,j)
    fold=tension*(1.6+4.1*ramp(j,4,10))*(1-.79*bell(j,12,1.1))
    x=(rx+fold)*side
    z=-8+(rz+fold)*cos(a)
    if j>=13:
        # Long back panel, side vents, left edge caught under the pouch.
        y+=ramp(j,13,16)*(6*cos(a)+17*side**8+8*side+3*sin(5*a-.4)+3*tension)
    if 7<=j<=11:
        y+=3.8*sin(2*a+.6*j)+2*tension-6*bell(j,10,1.1)*front
    if j<7:
        s='L' if x>0 else 'R'
        clav=.56*ramp(abs(x),25,78)*(1-ramp(j,4,7))
        neck=.24*(1-ramp(j,0,3))
        arm=.16*ramp(abs(x),55,92)*bell(j,5,1.4)
        weights={'Chest':1-clav-neck-arm,'Clavicle.'+s:clav,'Arm.'+s:arm,'Neck':neck}
    elif h>=404:
        b=min(1,(h-404)/73)
        weights={'Chest':b,'Spine':1-b}
    elif h>=351:
        b=(h-338)/66
        weights={'Spine':b,'Pelvis':1-b}
    else:
        b=(338-h)/120*(.65+.24*front)
        l=ramp(x,-46,46)
        weights={'Pelvis':1-b,'Thigh.L':l*b,'Thigh.R':(1-l)*b}
    return (x,y,z),(173+137*t,811+j*8.5),False,weights


def rolled(row,a,t,j,side,sign):
    h,rx,rz,x,arm=row
    # Rolled cuffs are cut on the bias. Leave slack at the inside elbow.
    outer=sin(a)*sign
    crease=sin(5*a+.39*j)+.44*sin(3*a-.2*j)
    ripple=crease*(1.1+2.8*bell(j,5,1.35))
    tilt=outer*(-6+11*ramp(j,1,5))+2*sin(2*a+.32)+sign*2.3
    y=h+tilt+1.9*ripple*bell(j,5,1.7)
    p=(sign*x+(rx+ripple)*sin(a),y,-12+(rz+ripple)*cos(a))
    if j<5:
        clav=(1-arm)*.62
        owner={'Arm.'+side:arm,'Clavicle.'+side:clav,'Chest':1-arm-clav}
    else:
        owner={'Arm.'+side:arm,'Fore.'+side:1-arm}
    return p,(19+128*t,1272+j*13),False,owner


def cloth_tiles(tex,kind,weave,grime,rub):
    # UV-space relief shares every seam and tension line with the geometry.
    v,u=np.mgrid[:153,:153]
    noise=weave[:153,:153]*.65+rub[:153,:153]*4-grime[:153,:153]*3
    for sleeve in (False,True):
        a = ((u-19)/128-.5)*np.pi*2 if sleeve else ((u-7)/137-.5)*np.pi*2
        j = (v-9)/13 if sleeve else (v-7)/8.5
        if sleeve:
            fold=.78*np.sin(5*a+.39*j)+.44*np.sin(3*a-.2*j)
            fold+=.78*np.cos(3.7*j+2.3*np.sin(a))*bell(j,4.9,1.5)
            shadow=48*bell(j,6.32,.43)+34*bell(j,8.85,.25)+23*bell(j,0,1.0)
            stitch=bell(j,7.92,.085)+bell(j,7.23,.09)
            light=6+10*bell(j,7.6,.74)
        else:
            fold=pleat(a,j)
            # Soft undercut beneath the collar and the bloused fold.
            shadow=28*bell(j,2.15,.36)+35*bell(j,11.37,.85)+30*bell(j,12.9,1.1)
            shadow+=17*bell(j,15.87,.22)+19*bell(j,6.7,1.55)*np.sin(a)**6
            shadow+=39*bell(a,-.82+.183*(j-3),.15)*bell(j,7,5.5)
            shadow+=24*bell(j,1.94,.26)+19*bell(j,15.3,.19)
            # Fine channels between the broader folds. Break the spacing
            # towards the cut edge, not across the entire piece.
            furrow=np.sin(16*a+1.3*np.sin(3*a+j*.52)+.36*j)
            fold+=.61*furrow*(bell(j,14.6,2.5)+.76*bell(j,8.1,2.35))
            fold+=.48*np.sin(5*j+7*np.sin(a))*bell(j,9.33,1.55)
            stitch=bell(j,1.53,.106)+bell(j,15.57,.098)
            light=8*bell(j,1,.62)-9*ramp(j,13,16)
        broken=stitch*(.55+.45*np.cos(2.1*u))
        relief=fold+.27*broken-.014*shadow+.012*noise
        if kind=='base':
            value=161+light+28*fold+noise*1.47-shadow+32*broken
            tile=value[:,:,None]*[1.04,.945,.79]
        elif kind=='orm':
            tile=np.stack((226-1.45*shadow+11*fold,224+noise*.54,0*u),axis=-1)
        else:
            dv,du=np.gradient(relief)
            tile=np.stack((128-66*du,128+70*dv,251-8*np.hypot(du,dv)),axis=-1)
        x,y=(0,1263) if sleeve else (166,804)
        tex[y:y+153,x:x+153,:3]=np.clip(tile,0,255)
