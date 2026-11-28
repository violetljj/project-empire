"""Imperial academy: rear lecture hall, lingxing gate and inscription court."""
from math import cos, pi, sin
from building_craft import Joinery
from royal_masonry import clipped, place, spun
from m18_w2_civ_landmarks_east_surfaces import cord, skin, streamer


def glazed_roof(g, x, y, eave, w, d, rise, pitch, bands):
    """Bowed hip faces. Each tapered pan has its own raised convex cover tile."""
    ridge = max(.015,(w-d*.76)/2)
    lift = min(d*.105,rise*.39)
    for nx,ny in ((0,-1),(1,0),(0,1),(-1,0)):
        half = (w if ny else d)/2
        outer = (d if ny else w)/2
        inner = 0 if ny else ridge
        crown = ridge if ny else .002
        def p(u,v,dz=0):
            along = u*(crown+(half-crown)*v)
            out = inner+(outer-inner)*v
            h = eave+rise*(1-v)**1.65+lift*v**1.65*abs(u)**4 + dz
            return (x-ny*along+nx*out,y+nx*along+ny*out,h)
        divisions=8 if d>.7 else 4
        rows = [[p(2*i/divisions-1,j/4) for i in range(divisions+1)] for j in range(5)]
        skin(g,rows,'scholarTile',(nx,ny,1))
        # Model the lip/rib/crown of each rounded tile; the continuous bed fills the valleys.
        n=max(3,int(half*2/(pitch*1.30))); bands_on_face=max(2,bands-1)
        levels=[j/bands_on_face for j in range(bands_on_face+1)]
        for i in range(n):
            u=2*(i+.5)/n-1
            shade=('pineGlaze','scholarTile','celadon','scholarTile')[(i*3)%4]
            profile=((-0.55,0),(-.20,.255),(.20,.255),(.55,0)) if d>.65 else ((-.55,0),(0,.29),(.55,0))
            rows=[[p(u+off/n,v,.002+bulge*pitch*(.55+.45*v)) for off,bulge in profile]
                  for v in levels]
            skin(g,rows,shade,(nx,ny,1))
            # Rounded drip caps cast small shadows in a row against the cornice.
            end=p(u,1,.002)
            if d>.65 or i%2==0:
                g.stick((end[0]-nx*.003,end[1]-ny*.003,end[2]),(end[0]+nx*.014,end[1]+ny*.014,end[2]),
                        pitch*.65,'oldGold' if i%8==0 else shade,n=5)
        cord(g,[p(-1+2*i/divisions,1,-.011) for i in range(divisions+1)],pitch*.22,'oldGold',5)
        cord(g,[p(-1,v,.014) for v in levels],pitch*.37,'oldGold',7)
        end=p(-1,1,.012)
        g.stick(end,(end[0]+nx*.025,end[1]+ny*.025,end[2]+.063),.022,'oldGold',.009,n=7)
    cord(g,[(x-ridge,y,eave+rise+.013),(x+ridge,y,eave+rise+.013)],pitch*.48,'oldGold',8)
    for dx in (-ridge,ridge):
        side=1 if dx>0 else -1
        cord(g,[(x+dx-side*.057,y,eave+rise+.018),(x+dx,y,eave+rise+.031),
                (x+dx+side*.016,y,eave+rise+.078)],pitch*.27,'oldGold',7)


def brackets(g,x,y,z,span):
    # The cross arms are supported from below by two stepped, outward raked tou.
    for a,b in ((1,0),(0,1)):
        for side in (-1,1):
            g.stick((x,y,z),(x+side*a*span*.63,y+side*b*span*.63,z+.067),
                    .040,'blueBracket',.058)
            g.box(x+side*a*span*.64,y+side*b*span*.64,z+.065,.055,.052,.034,'redBeam')
        g.box(x,y,z+.094,span*2 if a else .047,span*2 if b else .047,.034,'blueBracket')


def chinese_column(g,x,y,z,h,r):
    spun(g,x,y,[(z,r*1.47),(z+.026,r*1.49),(z+.047,r*1.18),(z+.075,r*1.03)],12,
         ['paleMarble','warmAshlar','paleMarble'])
    g.pillar(x,y,z+.071,r,r*.91,h-.071,'redBeam',12)


def carved_beam(g,x,y,z,w):
    g.box(x,y,z,w,.072,.106,'blueBracket')
    for dz in (.006,.09):
        g.box(x,y-.039,z+dz,w,.014,.013,'oldGold')
    for k in range(max(1,round(w/.16))):
        n=max(1,round(w/.16)); px=x+w*((k+.5)/n-.5)
        g.front([(px-.050,z+.048),(px,z+.018),(px+.050,z+.048),(px,z+.080)],y-.044,.009,'celadon')
        g.front([(px-.015,z+.048),(px,z+.031),(px+.015,z+.048),(px,z+.064)],y-.048,.010,'oldGold')


def imperial_academy(g):
    # Pale court flags are bonded in staggered courses, edged by low white stone sills.
    clipped(g,0,0,0,2.87,2.88,.060,'warmAshlar',.030)
    for row in range(9):
        for i in range(11):
            width=2.79/10; x0=max(-1.395,-1.395+width*(i-(row%2)*.5))
            x1=min(1.395,-1.395+width*(i+1-(row%2)*.5))
            x0=max(-1.175,x0); x1=min(1.175,x1)
            if x1<=x0+.01: continue
            clipped(g,(x0+x1)/2,(row-6.5)*.199,.057,x1-x0-.006,.194,.016,
                    ('courtStone','paleMarble','courtStone','warmAshlar')[(3*i+row)%4],.003)
    hy=.76
    clipped(g,0,hy,.073,2.57,1.18,.19,'paleMarble',.025)
    for j in range(4):
        clipped(g,0,.028+j*.04,.072,1.26,.095,.043*(j+1),'paleMarble',.006)
    g.box(0,hy+.055,.260,2.26,.788,.72,'redPlaster')
    # Four carved panel doors per bay; exposed square lattice in front of dark red timber.
    for i in range(5):
        x=(i-2)*.438
        g.box(x,.407,.27,.409,.053,.672,'doorShadow')
        for j in range(4):
            px=x+(j-1.5)*.10
            g.bevel_box(px,.371,.296,.091,.036,.224,'redBeam',.007)
            g.box(px,.362,.55,.084,.024,.31,'doorShadow')
            for k in (-1,0,1):
                g.box(px+.027*k,.347,.55,.008,.010,.31,'redBeam')
            for k in range(6):
                g.box(px,.345,.555+.06*k,.084,.012,.008,'redBeam')
        for dz in (.273,.531,.875):
            g.box(x,.358,dz,.429,.046,.028,'redBeam')
    for x in (-1.14,-.70,-.24,.24,.70,1.14):
        for y in (.265,1.24):
            chinese_column(g,x,y,.262,.748,.044)
            brackets(g,x,y,.972,.084)
    for side in (-1,1):
        g.box(side*1.135,hy,.275,.043,.88,.711,'redPlaster')
    carved_beam(g,0,.258,.995,2.39)
    g.box(0,hy,1.046,2.36,.99,.07,'redBeam')
    glazed_roof(g,0,hy,1.12,2.83,1.32,.285,.055,5)
    g.box(0,hy,1.36,2.17,.814,.221,'blueBracket')
    for sy in (-1,1):
        carved_beam(g,0,hy+sy*.425,1.409,2.23)
        for x in (-.97,-.63,-.25,.25,.63,.97): brackets(g,x,hy+sy*.42,1.476,.072)
    glazed_roof(g,0,hy,1.58,2.55,1.14,.401,.051,7)
    spun(g,0,hy,[(1.99,.052),(2.025,.031),(2.056,.046),(2.093,.025),(2.111,.009)],12,['oldGold']*4)
    # The flanking covered cloisters form the narrow walls on either side of the court.
    for side in (-1,1):
        xx=side*1.29
        clipped(g,xx,-.46,.071,.218,1.64,.094,'paleMarble',.01)
        g.box(xx+side*.019,-.46,.163,.138,1.62,.45,'redPlaster')
        gallery=Joinery()
        glazed_roof(gallery,0,0,.615,1.77,.318,.125,.057,3)
        place(g,gallery,xx,-.46,0,pi/2)
        for j in range(5):
            y=-1.20+j*.368
            chinese_column(g,xx-side*.12,y,.129,.469,.025)
            if j in (1,3):
                streamer(g,(xx-side*.119,y-.046,.55),(xx-side*.119,y+.046,.55),.246,'team')
        g.box(side*1.03,-1.30,.085,.59,.12,.344,'redPlaster')
        glazed_roof(g,side*1.03,-1.30,.423,.65,.190,.080,.060,3)
    # Three-bay ceremonial gate; its raised central ridge leaves the court visible from above.
    for x in (-.79,-.338,.338,.79):
        chinese_column(g,x,-1.27,.084,.521,.045)
        brackets(g,x,-1.27,.557,.072)
    for x,w,z in ((-.558,.49,.618),(0,.71,.752),(.558,.49,.618)):
        if not x:
            for xx in (-.338,.338): g.pillar(xx,-1.27,.61,.041,.04,.185,'redBeam',12)
        carved_beam(g,x,-1.27,z-.041,w)
        glazed_roof(g,x,-1.27,z+.069,w+.115,.30,.114,.049,4)
    # Open bronze rubbing stele in a square pavilion, flanked by white carved screen walls.
    sy=-.31
    clipped(g,0,sy,.071,.33,.245,.071,'warmAshlar',.012)
    g.front([(-.103,.139),(.103,.139),(.101,.422),(.073,.467),(0,.495),(-.084,.458)],sy-.044,.062,'inkStele')
    for j in range(6):
        for k in range(4):
            px=(k-1.5)*.035; z=.190+j*.035
            g.box(px,sy-.047,z,.016+.007*((j+k)%2),.010,.007,'stoneIncision')
    for x in (-.154,.154):
        for y in (sy-.086,sy+.086): chinese_column(g,x,y,.080,.414,.016)
    glazed_roof(g,0,sy,.515,.421,.320,.124,.043,4)
    for x in (-.676,.676):
        clipped(g,x,sy,.073,.466,.15,.058,'warmAshlar',.01)
        g.bevel_box(x,sy,.127,.39,.084,.237,'paleMarble',.012)
        for j in range(4):
            cord(g,[(x-.147,sy-.051,.173+j*.012),(x-.010,sy-.052,.259+j*.014),
                    (x+.122,sy-.051,.254+j*.019)],.005,'stoneIncision',4)
        glazed_roof(g,x,sy,.361,.468,.151,.052,.049,3)
