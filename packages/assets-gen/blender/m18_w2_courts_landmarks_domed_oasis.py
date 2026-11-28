"""The sultan's council, approached across a water garden between two arcaded galleries."""
from math import cos, pi, sin, tau

from building_craft import Joinery
from civ6_details import face
from gen_courts import tube
from gen_m10_domed_courts import arch, base, drape, round_windows, steps, zellij
from m18_w2_courts_landmarks_domed import (
    archivolt, column, crown, enamel_dome, facing, march_floor, perforated_screen)
from royal_masonry import clipped, place, spun


def arcade(g, n, span, start, height):
    for i in range(n+1):
        column(g,start+i*span,.064,.18,height-.18,.043,'lime')
    for i in range(n):
        x=start+(i+.5)*span
        archivolt(g,x,0,height,span-.048,.235,.132)
        arch_top=height+.29
        # Triangular spandrels join the curved voussoirs to the horizontal cornice.
        for side in (-1,1):
            pts=[(x+side*.5*span,0,arch_top),
                 (x,0,arch_top)]+[(x+side*.5*span*cos(a*pi/16),0,height+.266*sin(a*pi/16))
                                   for a in range(8,-1,-1)]
            face(g,pts,'traves',(0,-1,0))
    cx=start+n*span/2
    clipped(g,cx,.16,height+.28,n*span+.12,.45,.091,'traves')
    zellij(g,cx,-.073,height+.31,n*span+.10,.072,n*4)
    for i in range(n*3):
        xx=start+(i+.5)*span/3
        g.front([(xx-.038,height+.383),(xx-.038,height+.414),(xx,height+.473),
                 (xx+.038,height+.414),(xx+.038,height+.383)],-.026,.05,'lime')


def lantern(g,x,y,z,r,height):
    n=8
    for i in range(n):
        a=tau*i/n
        g.pillar(x+r*cos(a),y+r*sin(a),z,.018,.015,height,'lime',8)
        panel=Joinery()
        span=2*r*sin(pi/n)
        archivolt(panel,0,0,height*.70,span-.019,height*.28,.025)
        a+=pi/n
        rr=r*cos(pi/n)
        place(g,panel,x+rr*cos(a),y+rr*sin(a),z,a+pi/2)
    spun(g,x,y,[(z+height-.01,r+.04),(z+height+.033,r+.07),(z+height+.055,r+.065)],
         16,['traves','goldleaf'])


def minaret(g,x,y):
    levels=[(.177,.232),(.29,.238),(.35,.203),(.53,.195),(1.23,.175),(1.30,.184),
            (1.34,.168),(1.92,.148),(1.97,.161),(2.02,.148),(2.36,.144),
            (2.405,.170),(2.44,.181),(2.49,.212),(2.53,.245),(2.56,.246)]
    spun(g,x,y,levels,20,['basalt','traves','tufa','sandwork','traves','copper','tufa',
                           'traves','goldleaf','tufa','traves','lime','tufa','lime','goldleaf'])
    for i in range(12):
        a=i*tau/12
        bay=Joinery()
        for k in range(2):
            arch(bay,0,-.004,0,.021,.14,.049,.014,.017,glazed=True)
            place(g,bay,x+.158*cos(a),y+.158*sin(a),1.59+k*.58,a+pi/2)
            bay=Joinery()
        shelf=[(x+(r)*cos(a),y+(r)*sin(a),zz) for r,zz in
               ((.15,2.37),(.196,2.43),(.195,2.47),(.228,2.51))]
        tube(g,shelf,.020,'lime',6)
        # A screened parapet with a real view through to the lantern.
        panel=Joinery()
        w=.121
        for s in (-1,1):
            panel.stick((s*w*.48,0,0),(s*w*.48,0,.146),.014,'traves')
        for k in range(3):
            u=w*(k-1)/3
            panel.stick((u-.014,0,.02),(u+.014,0,.114),.012,'traves')
            panel.stick((u+.014,0,.02),(u-.014,0,.114),.012,'traves')
        place(g,panel,x+.229*cos(a),y+.229*sin(a),2.557,a+pi/2)
    spun(g,x,y,[(2.691,.24),(2.714,.242),(2.737,.230)],16,['lime','goldleaf'])
    lantern(g,x,y,2.715,.164,.30)
    spun(g,x,y,[(3.068,.238),(3.094,.244),(3.115,.207),(3.25,.037),(3.263,.028)],
         24,['goldleaf','tile','tilelit','goldleaf'])
    crown(g,x,y,3.25,.48)


def kiosk(g,x,y):
    spun(g,x,y,[(.177,.29),(.205,.302),(.27,.284),(.302,.255)],12,['traves','tile','lime'])
    lantern(g,x,y,.300,.218,.39)
    profile=[(.731,.274),(.76,.276),(.79,.249)]
    spun(g,x,y,profile,20,['lime','goldleaf'])
    enamel_dome(g,x,y,.79,.232,.222,8)
    crown(g,x,y,1.01,.32)


def iwan(g):
    """Five graduating rows of pendant niches follow the soffit, clear of the doorway."""
    y=-.43
    for s in (-1,1):
        clipped(g,s*.675,y+.14,.177,.27,.35,1.47,'sandwork',.015)
        zellij(g,s*.696,y-.048,.26,.115,1.38,1)
        drape(g,s*.417,y+.049,1.425,.35,1.07,True,s)
    arch(g,0,y-.038,.177,.556,.84,.53,.09,.31,True)
    g.box(0,y+.13,1.568,1.61,.37,.20,'tile')
    for k in range(2):
        zellij(g,0,y-.066,1.592+.075*k,1.59,.073,17+2*k)
    for s in (-1,1):
        for j in range(8):
            a,b=pi*j/16,pi*(j+1)/16
            face(g,[(s*.65*cos(a),y-.03,1.013+.632*sin(a)),(s*.65*cos(b),y-.03,1.013+.632*sin(b)),
                    (s*.65*cos(b),y-.03,1.65),(s*.65*cos(a),y-.03,1.65)],'tilelit',(0,-1,0))
        for j in range(5):
            x=s*(.579+j*.043)
            zellij(g,x,y-.041,1.46+.018*(j%2),.044,.105,1)
    for row in range(4):
        radius=.549-.075*row
        count=17-row*2
        for i in range(count):
            a=(i+.5)*pi/count
            x,z=radius*cos(a),1.02+radius*.97*sin(a)
            yy=y+.048+.065*row
            w=.046+.009*sin(a)
            top=z+.046
            # Fluted concave vault, alternating its gold crease and shadow face.
            p=[(x-w,yy,top),(x+w,yy,top),(x+w*.65,yy,z-.012),
               (x,yy+.044,z-.069),(x-w*.65,yy,z-.012),(x,yy+.083,z+.049)]
            g.solid(p,[(0,1,5),(1,2,5),(2,3,5),(3,4,5),(4,0,5)],['traves','lime','goldleaf','tufa','lime'])
    for j in range(13):
        x=(j-6)*.118
        g.front([(x-.039,1.765),(x-.039,1.786),(x,1.849),(x+.039,1.786),(x+.039,1.765)],
                y-.023,.068,'traves')


def pool(g):
    clipped(g,0,-1.07,.180,.67,1.41,.045,'lapis',.06)
    clipped(g,0,-1.07,.224,.56,1.30,.016,'lagoon',.045)
    for s in (-1,1):
        for j in range(9):
            clipped(g,s*.33,-1.65+j*.15,.196,.08,.144,.056,'lime',.008)
        for j in range(7):
            x=s*(.52+(j%2)*.09)
            y=-1.59+j*.166
            for k in range(8):
                a=k*pi/4
                face(g,[(x,y,.183),(x+.05*cos(a),y+.05*sin(a),.183),
                        (x+.05*cos(a+.28),y+.05*sin(a+.28),.183)],'lapis',(0,0,1))
    x,y=0,-1.34
    spun(g,x,y,[(.234,.22),(.25,.245),(.28,.239),(.302,.175),(.323,.127),(.363,.059),
                (.394,.061),(.42,.161),(.447,.177),(.453,.154)],
         24,['lime','traves','marblegray','lime','traves','goldleaf','lime','pale','lagoon'])
    for j in range(8):
        a=tau*j/8
        tube(g,[(x+r*cos(a),y+r*sin(a),z) for r,z in ((.02,.453),(.056,.497),(.098,.497),
                                                        (.158,.458),(.201,.361))],.006,'lagoon',5)


def build(g):
    base(g,'basalt','traves')
    march_floor(g,'lime','lapis')
    cy=.80
    clipped(g,0,cy,.178,2.74,1.85,1.015,'tufa')
    for angle,dist,width,count in ((0,.933,2.65,6),(pi,.933,2.65,6),(pi/2,1.376,1.78,4),
                                  (-pi/2,1.376,1.78,4)):
        side=Joinery()
        facing(side,0,-.004,.185,width/2,.99,count*2,5)
        for i in range(count):
            xx=(i-(count-1)/2)*width/count
            arch(side,xx,-.026,.40,.131,.346,.17,.033,.033,True,True)
            perforated_screen(side,xx,-.042,.46,.21,.355)
        zellij(side,0,-.042,1.038,width,.119,count*4)
        place(g,side,dist*sin(angle),cy-dist*cos(angle),0,angle)
    clipped(g,0,cy,1.179,2.82,1.92,.073,'traves')
    spun(g,0,cy,[(1.24,.93),(1.28,.968),(1.328,.938),(1.70,.938),(1.743,.976),
                 (1.779,.949)],24,['lime','goldleaf','sandwork','lime','goldleaf'],pi/24)
    round_windows(g,0,cy,1.337,.946,24,.329)
    enamel_dome(g,0,cy,1.779,.899,1.049)
    crown(g,0,cy,2.81,.96)
    for s in (-1,1):
        minaret(g,s*1.55,1.40)
        row=Joinery()
        arcade(row,5,.54,-1.35,.62)
        place(g,row,s*1.40,-.04,0,s*pi/2)
        kiosk(g,s*1.39,-1.51)
        clipped(g,s*.96,-1.699,.180,.65,.125,.168,'traves')
        zellij(g,s*.96,-1.771,.205,.595,.101,7)
    iwan(g)
    pool(g)
    steps(g,0,-1.916,.006,.95,4,.075,.049,'lime')
