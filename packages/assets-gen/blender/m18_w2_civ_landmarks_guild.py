"""Flemish stepped-gable guildhall and its companion municipal grain depot."""
from math import cos, pi, sin, tau

from building_craft import Joinery
from m18_w2_civ_landmarks_guild_grain import PAINT as GRAIN_PAINT, granary
from royal_masonry import clipped, crest_banner, place, spun

PAINT = GRAIN_PAINT | {
    'guildchalk': ('ddc7a1','stone'), 'guildhoney': ('c1a780','stone'),
    'guildsill': ('a08d74','granite'), 'guildjoint': ('82715e','masonry'),
    'guildbrick': ('a66042','masonry'), 'guildburnt': ('864832','masonry'),
    'guildsalmon': ('b47353','masonry'), 'guildwhite': ('e3cda6','plaster'),
    'guildslate': ('526174','shingle'), 'guildblue': ('627589','shingle'),
    'guildlead': ('435265','shingle'), 'guildwood': ('795537','wood'),
    'guildcarve': ('98754d','wood'), 'guildshadow': ('403b39','wood'),
    'guildmullion': ('b39a73','stone'), 'guildpane': ('445e67','glazed_tile'),
    'guildamber': ('b18e55','glazed_tile'), 'guildgold': ('dab169','gilt_bronze'),
    'guildiron': ('554d48','cast_iron'),
}


def ring(g,x,y,z,r,inner,depth,mat,n=24):
    for i in range(n):
        a,b=tau*i/n,tau*(i+1)/n
        points=[(x+rr*cos(t),yy,z+rr*sin(t)) for yy in (y,y+depth)
                for rr,t in ((r,a),(r,b),(inner,b),(inner,a))]
        g.solid(points,[(0,1,2,3),(4,7,6,5),(0,4,5,1),(2,6,7,3)],mat)


def wheel(g,x,y,z,r):
    ring(g,x,y,z,r,.84*r,r*.18,'guildgold',32)
    ring(g,x,y-.006,z,r*.96,r*.92,.007,'guildcarve',32)
    for i in range(8):
        a=tau*i/8
        def p(rr,yy):
            return (x+rr*cos(a),yy,z+rr*sin(a))
        g.stick(p(.13*r,y+.012),p(.91*r,y+.012),.090*r,'guildgold',.055*r,n=7)
    g.stick((x,y-.027,z),(x,y+.024,z),.40*r,'guildgold',.48*r,n=16)
    g.stick((x,y-.040,z),(x,y-.026,z),.20*r,'guildcarve',.30*r,n=12)


def mullions(g,x,y,z,w,h,n,stone=False):
    frame='guildmullion' if stone else 'guildcarve'
    g.box(x,y+.007,z,w,.039,h,'guildshadow')
    lane=w/n
    for i in range(n):
        xx=x-w/2+(i+.5)*lane
        g.box(xx,y-.015,z+.028,lane-.026,.008,h-.055,'guildpane')
        # Both families of lead cames terminate on the inside edge of each mullion.
        step=lane*.63
        for k in range(-2,int(h/step)+2):
            mid=z+.032+(k+.5)*step+lane*.425*1.52
            if z+h*.57<mid-step*.5 and mid+step*.5<z+h-.026 and (i+k)%3:
                cloud=step*.44
                g.front([(xx,mid-cloud),(xx+cloud/1.52,mid),(xx,mid+cloud),(xx-cloud/1.52,mid)],
                        y-.020,.003,'guildamber')
            for s in (-1,1):
                yy=y-.022
                zl=z+.032+k*step
                left=max(-lane*.425,(z+.032-zl)/1.52-lane*.425)
                right=min(lane*.425,(z+h-.029-zl)/1.52-lane*.425)
                if right-left>.014:
                    a,b=xx+s*left,xx+s*right
                    low,high=zl+(left+lane*.425)*1.52,zl+(right+lane*.425)*1.52
                    # Triangular lead strips. Their flat backs sit against the glazing.
                    g.solid([(a-.003,yy,low),(a,yy-.004,low),(a+.003,yy,low),
                             (b-.003,yy,high),(b,yy-.004,high),(b+.003,yy,high)],
                            [(0,1,4,3),(1,2,5,4)],'guildiron')
        if i:
            g.box(xx-lane/2,y-.022,z,.025,.043,h,frame)
    for a in (-1,1):
        g.box(x+a*w/2,y-.025,z,.036,.060,h+.030,frame)
    for height in (z-.012,z+h*.72,z+h):
        g.box(x,y-.024,height,w+.063,.064,.025,frame)


def bay(g,x,y,z,w,h):
    g.box(x,y,z,w,.074,.095,'guildwood')
    for lx in (-.24,0,.24):
        if abs(lx)>w/2-.085: continue
        for s in (-1,1):
            g.stick((x+lx-.045,y-.04,z+.022+(.0 if s==1 else .046)),
                    (x+lx+.045,y-.04,z+.022+(.046 if s==1 else .0)),.018,'guildcarve')
    mullions(g,x,y-.018,z+.115,w-.062,h-.151,3)
    for sx in (-1,1):
        xx=x+sx*(w*.5-.004)
        g.box(xx,y-.020,z-.025,.047,.076,h+.050,'guildwood')
        g.box(xx,y-.035,z+h-.077,.068,.081,.086,'guildcarve')


def stone_screen(g,w,h):
    # Local y=0 is the outer face; shallow individual ashlar relief leaves shadow in the beds.
    g.box(0,.037,0,w,.072,h,'guildjoint')
    rows=round(h/.103)
    for row in range(rows):
        stride=.246
        cuts=[-w/2]+[v for j in range(round(w/stride)+2)
                      if -w/2+.03 < (v:=-w/2+(j+.5*(row%2))*stride)<w/2-.03]+[w/2]
        for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
            z0,z1=row*h/rows+.002,(row+1)*h/rows-.002
            d=.008+.002*cos(i*19+row*7)
            pts=[(a+.002,z0+.009),(a+.010,z0),(b-.010,z0),(b-.002,z0+.008),
                 (b-.002,z1-.007),(b-.008,z1),(a+.008,z1),(a+.002,z1-.01)]
            # The eight corners fade into sloping beds instead of hard extruded brick edges.
            inner=[((x-(a+b)/2)*.965+(a+b)/2,(z-(z0+z1)/2)*.91+(z0+z1)/2) for x,z in pts]
            g.solid([(x,.000,z) for x,z in pts]+[(x,-d,z) for x,z in inner],
                    [tuple(range(8,16))]+[(j,(j+1)%8,8+(j+1)%8,8+j) for j in (0,2,3,4,6)],
                    ('guildchalk','guildhoney','guildchalk','guildmullion')[(row*7+i*13)%4])


def roof(g,w,d,z,rise,rows,cols):
    # Main roof ridge runs front-to-back; every slate has a lifted cut toe.
    base=[(-w/2,-d/2,z),(w/2,-d/2,z),(0,-d/2,z+rise)]
    g.solid(base+[(x,d/2,h) for x,_,h in base],
            [(0,1,2),(3,5,4),(0,3,4,1),(1,4,5,2),(2,5,3,0)],'guildlead')
    for s in (-1,1):
        def pt(t,y,lift):
            return (s*(w/2*t+lift*.45),y,z+rise*(1-t)+lift)
        for row in range(rows):
            y0,y1=-d/2,d/2
            cuts=[y0]+[v for j in range(cols+1) if y0+.018<(v:=y0+(j+.5*(row%2))*d/cols)<y1-.018]+[y1]
            for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
                t=(row+1)/rows
                top=[pt(row/rows,a+.001,.008),pt(row/rows,b-.001,.008),
                     pt(t,b-.002,.017),pt(t+.004,(a+b)/2,.021),pt(t,a+.002,.017)]
                g.solid(top+[(x,y,h-.014) for x,y,h in top[2:]],
                        [(0,1,2,3,4),(2,5,6,3),(3,6,7,4)],
                        ('guildslate','guildblue','guildslate','guildlead','guildblue')[(row*7+i*3)%5])
        for sy in (-1,1):
            g.stick(pt(.99,sy*d/2,.024),pt(.01,sy*d/2,.024),.054,'guildhoney',n=6)
    g.stick((0,-d/2,z+rise+.016),(0,d/2,z+rise+.016),.055,'guildhoney',n=8)


def loggia(g):
    for x in (-.94,-.314,.314,.94):
        clipped(g,x,-1.024,.136,.196,.211,.104,'guildhoney',.014)
        spun(g,x,-1.024,[(.235,.111),(.26,.103),(.294,.078),(.598,.071),(.634,.087),(.647,.109)],
             12,['guildmullion','guildchalk','guildchalk','guildmullion','guildchalk'])
        clipped(g,x,-1.024,.642,.196,.210,.053,'guildchalk',.014)
    for x in (-.627,0,.627):
        for band,mat in ((0,'guildchalk'),(.044,'guildhoney')):
            for i in range(15):
                a,b=pi*(i+.015)/15,pi*(i+.985)/15
                def arc(t,r):
                    return (x+r*cos(t),.685+(.271+r-.263)*sin(t)+.05*(1-abs(cos(t)))**3)
                shape=[arc(a,.254+band),arc(b,.254+band),arc(b,.293+band),arc(a,.293+band)]
                g.front(shape,-1.12-.010*(band==0),.187,mat)
        g.front([(x-.31,1.030),(x-.31,.751),(x-.24,.899),(x-.145,.987),(x,1.040),
                 (x+.145,.987),(x+.24,.899),(x+.31,.751),(x+.31,1.088),(x-.31,1.088)],
                -1.097,.168,'guildhoney')
    # Doorway and glazed lights sit back in the sheltered loggia.
    g.bevel_box(0,-.717,.134,.548,.077,.770,'guildchalk',.028)
    g.front([(-.228,.135),(.228,.135),(.228,.734),(.150,.809),(0,.863),(-.150,.809),(-.228,.734)],
            -.762,.042,'guildshadow')
    for j in range(8):
        xx=(j-3.5)*.052
        g.bevel_box(xx,-.770,.139,.051,.020,.701-.096*abs(xx)/.19,'guildwood',.004)
    for side in (-1,1):
        mullions(g,side*.613,-.754,.34,.348,.407,2,True)
        for h in (.392,.648):
            g.box(side*.128,-.785,h,.173,.018,.024,'guildiron')
        g.stick((side*.050,-.782,.481),(side*.050,-.801,.480),.035,'guildgold',n=7)


def stepped_gable(g):
    bottom=1.974
    # Brick returns at both ends. Each level has heat-darkened headers and stone coping.
    for end in (-1,1):
        local=Joinery()
        for row in range(9):
            xwide=.956-row*.108
            z=bottom+row*.138
            local.box(0,0,z,2*xwide,.135,.14,'guildjoint')
            for course in range(2):
                count=max(1,round(xwide/.079))
                cuts=[-xwide]+[v for j in range(count+1) if -xwide+.022<
                       (v:=-xwide+2*xwide*(j+.5*(course%2))/count)<xwide-.022]+[xwide]
                for k,(a,b) in enumerate(zip(cuts,cuts[1:])):
                    x0,x1=a+.002,b-.002
                    z0=z+course*.069+.002
                    local.solid([(x0,-.077,z0),(x1,-.077,z0),(x1,-.077,z0+.065),
                                 (x0,-.077,z0+.065),(x0,-.069,z0+.068),(x1,-.069,z0+.068)],
                                [(0,1,2,3),(3,2,5,4)],('guildbrick','guildburnt','guildbrick','guildsalmon')[(row*5+k+course)%4])
            for side in (-1,1):
                xx=side*(xwide-.052)
                local.bevel_box(xx,-.003,z+.131,.151,.180,.037,'guildchalk',.009)
                local.box(side*(xwide-.023),-.074,z+.011,.048,.036,.120,'guildhoney')
        local.bevel_box(0,0,3.208,.212,.192,.055,'guildchalk',.008)
        if end==-1:
            mullions(local,0,-.098,2.027,.341,.386,2,True)
            wheel(local,0,-.115,2.747,.208)
            for side in (-1,1):
                for j in range(7):
                    z=2.034+j*.025
                    xx=side*(.49-.025*max(0,j-3))
                    local.bevel_box(xx,-.084,z,.027,.027,.031,'guildhoney',.005)
        place(g,local,0,-.804 if end==-1 else 1.115,0,0 if end==-1 else pi)
    g.stick((0,-.804,3.218),(0,-.804,3.558),.028,'guildgold',.013,n=10)
    for z,r in ((3.263,.035),(3.386,.026)):
        spun(g,0,-.804,[(z-r,.009),(z,r),(z+r,.009)],12,['guildgold','guildgold'])
    g.front([(-.139,3.471),(-.081,3.441),(.159,3.441),(.115,3.468),(.176,3.500),
             (-.08,3.482),(-.08,3.5)],-.818,.023,'guildgold')


def guild_hall(g):
    clipped(g,0,.076,0,2.15,2.49,.15,'guildsill',.051)
    for i in range(3):
        clipped(g,0,-1.305+i*.066,0,.745,.098,.052*(i+1),'guildchalk',.014)
    for s in (-1,1):
        wall=Joinery()
        stone_screen(wall,1.925,.930)
        for xx in (-.53,.20):
            mullions(wall,xx,-.035,.233,.353,.456,2,True)
        place(g,wall,s*.967,.234,.147,s*pi/2)
    for fy,yaw in ((-.702,0),(1.196,pi)):
        wall=Joinery()
        stone_screen(wall,1.974,.923)
        if yaw:
            for xx in (-.65,0,.65):
                mullions(wall,xx,-.035,.257,.357,.459,2,True)
        place(g,wall,0,fy,.148,yaw)
    loggia(g)
    clipped(g,0,.024,1.076,2.156,2.351,.082,'guildwood',.016)
    g.box(0,.024,1.149,2.089,2.30,.655,'guildwhite')
    for x,y,span,angle,windows in ((0,-1.135,2.09,0,4),(0,1.18,2.09,pi,4),
                  (-1.046,.021,2.285,-pi/2,4),(1.046,.021,2.285,pi/2,4)):
        face=Joinery()
        width=span/windows
        for i in range(windows):
            xx=(i+.5-windows/2)*width
            bay(face,xx,0,1.163,width-.013,.633)
        for i in range(windows+1):
            xx=(i-windows/2)*width
            face.stick((xx,.015,1.018),(xx,-.055,1.170),.074,'guildcarve',.056)
        place(g,face,x,y,0,angle)
    clipped(g,0,.019,1.805,2.228,2.394,.09,'guildwood',.017)
    shell=Joinery()
    roof(shell,2.314,1.913,1.879,1.155,16,26)
    place(g,shell,0,.155)
    # A narrow rain hood makes a continuous shadow line beneath the brick gable.
    for row in range(5):
        for col in range(23):
            a=-1.147+.10*col
            y=-1.216+row*.085
            za=1.872+row*.033
            top=[(a,y,za),(a+.098,y,za),(a+.098,y+.095,za+.030),(a,y+.095,za+.030)]
            g.rings([[(x,y,z-.012) for x,y,z in top],top],'guildslate' if (col+row)%3 else 'guildblue')
    stepped_gable(g)
    # Two roof dormers frame the side elevations and open directly into the loft.
    for s in (-1,1):
        local=Joinery()
        local.front([(-.181,2.125),(.181,2.125),(.181,2.421),(0,2.629),(-.181,2.421)],
                    0,.275,'guildwood')
        mullions(local,0,-.023,2.153,.238,.258,2)
        cap=Joinery()
        roof(cap,.449,.399,2.419,.236,5,7)
        place(local,cap,0,.127)
        place(g,local,s*.843,.13,0,s*pi/2)
    # Stepped shoulders brace the masonry rear wall.
    for k in range(4):
        for xx in (-.926,0,.926):
            clipped(g,xx,1.214,.136+k*.209,.174-.019*k,.29-.04*k,.212,'guildhoney',.012)
    for side in (-1,1):
        for y in (.78,1.096):
            for k in range(4):
                width=.232-k*.036
                clipped(g,side*(.957+width/2),y,.14+k*.225,width,.137,.212,'guildchalk',.013)
                g.box(side*(.957+width/2),y,.348+k*.225,width+.013,.151,.029,'guildhoney')
    for s in (-1,1):
        flag=Joinery()
        crest_banner(flag,0,0,1.754,.254,.529)
        wheel(flag,0,-.044,1.552,.065)
        place(g,flag,s*.849,-1.207)
    for j in range(17):
        z=2.138+j*.049
        g.bevel_box(-.67,.741,z,.264,.243,.049,'guildbrick' if j%3 else 'guildburnt',.003)
    for top in (2.928,2.991):
        g.bevel_box(-.67,.741,top,.292,.265,.042,'guildhoney',.007)
    for x in (-.733,-.608):
        spun(g,x,.741,[(3.019,.046),(3.157,.045),(3.170,.050),(3.180,.050),
                        (3.180,.032),(3.143,.032)],12,
             ['guildbrick','guildburnt','guildbrick','guildburnt','guildshadow'])
