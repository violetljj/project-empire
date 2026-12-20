"""Disturbed ground at the feet of the horse trap, never a solid tile."""
from math import sin


def scars(k, feet, arid):
    # The ends of four drag marks reach the registered plot. Leave actual
    # gaps between them so the battlefield shows through the low trestle.
    owners = [max(range(len(feet)),key=lambda n:s*feet[n][axis])
              for axis,s in ((0,-1),(1,-1),(0,1),(1,1))]
    for i,(x,y,_) in enumerate(feet):
        rim=[]
        bank=[]
        for j,(u,v) in enumerate(((-1.,0.),(-.612,-.86),(.06,-1.),(.768,-.526),
                                  (1.,.08),(.471,.753),(-.083,1.),(-.773,.443))):
            a=x+u*(.102+.019*sin(i*3.7+j*6.))
            b=y+v*(.111+.025*sin(i*5.2+j*4.))
            if j%2==0 and i==owners[j//2]:
                if j in (0,4):
                    a=-.5 if j==0 else .5
                else:
                    b=-.5 if j==2 else .5
            rim.append((max(-.5,min(.5,a)),b,0.))
            r=.061+.007*sin(i*3.96+j*2.4)
            bank.append((x+u*r,y+v*r,.046+.012*sin(i*2.1+j*1.58)))
        k.panel(rim[::-1],'loam')
        k.join(rim,bank,'loam')
        peak=(x+.003,y-.007,.069)
        for j,p in enumerate(bank):
            tone='sand' if arid and (j+i)%4!=2 else 'loam'
            k.panel([bank[j-1],p,peak],tone)
