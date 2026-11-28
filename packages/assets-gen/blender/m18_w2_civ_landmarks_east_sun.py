"""Talud-tablero temple, with paired feathered-serpent balustrades and a pierced roof comb."""
from math import cos, pi, sin, tau
from royal_masonry import clipped, spun
from m18_w2_civ_landmarks_east_surfaces import cord, oval, streamer


def facing_block(g, nx, ny, along, cy, z, run, h, r0, r1, mat, bevel):
    """Inset eight-sided face on a battered wall, with a visible lip and no hidden back."""
    cut=min(bevel,h*.18,run*.15)
    outline=[(-run/2+cut,0),(run/2-cut,0),(run/2,cut),(run/2,h-cut),
             (run/2-cut,h),(-run/2+cut,h),(-run/2,h-cut),(-run/2,cut)]
    faces=[tuple(range(8,16))]+[(j,(j+1)%8,(j+1)%8+8,j+8) for j in range(8)]
    pts=[]
    for inset,lip in ((0,0),(.002,.007)):
        for u,v in outline:
            u*=1-2*inset/run
            vv=inset+v*(1-2*inset/h)
            r=r0+(r1-r0)*vv/h+lip
            pts.append((-ny*(along+u)+nx*r,cy+nx*(along+u)+ny*r,z+vv))
    g.solid(pts,faces,mat)


def terrace(g, level, r, cy, z):
    height=.337
    taper=.089
    # The stair is cut into the battered face: leave its central channel open to the sky.
    def wing(rad,h,s):
        return [(x,cy+y,z+h) for x,y in ((s*.461,-rad),(s*rad,-rad),(s*rad,rad),(s*.461,rad))]
    def back(rad,h):
        lip=max(cy-rad,-1.412+1.102*(z+h)/1.125)
        return [(x,y,z+h) for x,y in ((-.461,lip),(.461,lip),(.461,cy+rad),(-.461,cy+rad))]
    # Corbel the wall itself out behind the two mosaic courses and their coping.
    # The three solid runs meet at the rear and return along the sides of the stair cut.
    section = [(0, 0), (.231, .061), (.258, .039), (.318, .041), (.326, .025), (.361, .032)]
    bands = ['sandMortar', 'sunHoney', 'quetzal', 'sunHoney', 'sunShell']
    faces = ['sandMortar'] + [mat for mat in bands for _ in range(4)] + ['sunAshlar']
    for side in (-1, 1):
        g.rings([wing(r - setback, h, side) for h, setback in section], faces)
    g.rings([back(r - setback, h) for h, setback in section], faces)
    for axis,(nx,ny) in enumerate(((0,-1),(1,0),(0,1),(-1,0))):
        def trim_stair(a, b):
            if ny != -1:
                return a, b
            return (a, min(-.461, b)) if a+b < 0 else (max(.461, a), b)
        for row in range(3):
            h=.079
            base=.025+row*.080
            r0=r-taper*base/height
            r1=r-taper*(base+h)/height
            count=round(2*r0/.176)
            for j in range(count+1):
                a=max(-r0,-r0+2*r0*(j-.5*(row%2))/count)
                b=min(r0,-r0+2*r0*(j+1-.5*(row%2))/count)
                a,b=trim_stair(a,b)
                if b-a<.015: continue
                u=(a+b)/2
                shade=('sunAshlar','sunShell','sunAshlar','sunHoney','sunShell')[(j*7+3*row+axis+level)%5]
                facing_block(g,nx,ny,u,cy,z+base,b-a-.005,h-.005,r0,r1,shade,.008)
        # A projecting, weathered turquoise mosaic tablero, edged in pale coping.
        edge=r-taper*.80
        n=round(edge*2/.086)
        for row in range(2):
            for i in range(n):
                a,b=trim_stair((i/n*2-1)*edge,((i+1)/n*2-1)*edge)
                if b-a<.012: continue
                tint=('quetzal','malachite','skyTessera','malachite','quetzal','sunHoney')[(i*11+row*3+level+axis)%6]
                facing_block(g,nx,ny,(a+b)/2,cy,z+.260+row*.030,b-a-.004,.029,
                             r-.041,r-.043,tint,.004)
        for i in range(round(r*9)):
            ncap=round(r*9)
            a,b=trim_stair((2*i/ncap-1)*(r-.038), (2*(i+1)/ncap-1)*(r-.038))
            if b-a<.012: continue
            facing_block(g,nx,ny,(a+b)/2,cy,z+.320,b-a-.005,.041,r-.027,r-.033,'sunShell',.004)
        markers=(-.69*(r-.10),.69*(r-.10)) if ny==-1 else (0,)
        for u in markers:
            for du,dz,w,h,tint in ((0,-.012,.190,.168,'sunHoney'),(0,.008,.129,.127,'oxideRed')):
                facing_block(g,nx,ny,u+du,cy,z+.069+dz,w,h,r-.004+(dz+.015),r-.024+(dz+.015),tint,.006)


def quetzal(g, x):
    # The stair rails carry pointed coverts over larger shield-shaped flight feathers.
    y0,y1=-1.293,-.324; z0,z1=.168,1.096
    g.stick((x,y0,z0),(x,y1,z1),.128,'sunHoney',.135,n=8,squash=.77)
    for j in range(14):
        t=j/14
        by=y0+(y1-y0)*t; bz=z0+(z1-z0)*t
        for k in (-1,0,1):
            xx=x+k*.037; yy=by+.022*(1-abs(k)); zz=bz+.062
            # Carved pointed, cambered feathers, each with a pigmented central quill.
            def point(u,v,h):
                return xx+u, yy+v-.045*h, zz+v+.053*h
            edge=[(-.022,-.005),(-.027,.045),(-.014,.084),(0,.103),(.017,.078),(.027,.043),(.020,-.006)]
            pts=[point(u,v,.04) for u,v in edge]+[point(0,.052,.22)]
            g.solid(pts,[(i,(i+1)%7,7) for i in range(7)],'sunShell' if (j+k)%3 else 'quetzal')
            g.stick(point(0,.011,.12),point(0,.084,.16),.008,'oxideRed',.003,n=5)
    # Upper and lower jaw are split by a dark cavity. Eyes and brow ridges protrude laterally.
    clipped(g,x,-1.316,.028,.238,.211,.087,'sunAshlar',.018)
    clipped(g,x,-1.341,.105,.193,.184,.048,'quetzal',.019)
    g.bevel_box(x,-1.303,.149,.154,.117,.087,'doorShadow',.011)
    clipped(g,x,-1.354,.204,.207,.191,.060,'malachite',.017)
    for side in (-1,1):
        oval(g,(x+side*.077,-1.283,.264),(.043,.064,.046),'quetzal',12,8)
        g.stick((x+side*.101,-1.296,.265),(x+side*.115,-1.296,.265),.042,'oldGold',n=12)
        g.stick((x+side*.116,-1.296,.265),(x+side*.120,-1.296,.265),.021,'doorShadow',n=10)
        for j in range(3): g.pillar(x+side*.071,-1.397+j*.041,.171,.002,.013,.035,'sunShell',7)
        g.pillar(x+side*.066,-1.391,.150,.013,.002,.028,'sunShell',7)
        g.stick((x+side*.064,-1.422,.241),(x+side*.064,-1.441,.239),.019,'doorShadow',n=7)


def sun_pyramid(g):
    cy=.037
    # The base approaches the square plot on all sides; the stairs project in front.
    clipped(g,0,cy,0,2.84,2.84,.061,'sunHoney',.017)
    for i in range(3):
        terrace(g,i,1.40-i*.184,cy,.059+i*.339)
    for side in (-1,1):
        clipped(g,side*.704,cy,1.072,.481,1.89,.053,'sunAshlar',.008)
    clipped(g,0,.336,1.072,.924,1.29,.053,'sunAshlar',.008)
    # The exposed front stair terminates above the lowest battered slope.
    y0,y1=-1.412,-.310
    for j in range(25):
        y=y0+(y1-y0)*(j+.5)/25
        for k in range(3):
            g.bevel_box((k-1)*.222,y,.014+j*.044,.220,.064,.056,
                        ('sunAshlar','sunHoney','sunShell')[(j+2*k)%3],.0045)
    for side in (-1,1):
        x=side*.409
        # Masonry spine supporting the stair and visually closing the side profile.
        poly=[(y0,.015),(y1,.015),(y1,1.130),(y0,.109)]
        g.rings([[(xx,yy,zz) for yy,zz in poly] for xx in (x-.070,x+.070)],'sunHoney')
        quetzal(g,x)
    # Small red sanctuary with an actual dark inset doorway below a corbelled lintel.
    sy=.211
    g.box(0,sy+.081,1.123,.976,.693,.504,'oxideRed')
    for s in (-1,1):
        g.bevel_box(s*.35,sy-.274,1.124,.274,.097,.511,'oxideRed',.008)
        g.bevel_box(s*.201,sy-.320,1.123,.066,.07,.407,'sunHoney',.006)
    g.box(0,sy-.272,1.128,.327,.022,.398,'doorShadow')
    clipped(g,0,sy-.315,1.509,.470,.097,.081,'sunHoney',.007)
    for z,w,d,h,m in ((1.621,1.023,.824,.049,'sunHoney'),(1.67,1.048,.849,.119,'quetzal'),
                      (1.787,1.08,.877,.038,'sunShell')):
        clipped(g,0,sy,z,w,d,h,m,.009)
    for nx,ny in ((0,-1),(1,0),(0,1),(-1,0)):
        extent=.523 if ny else .423; face=.425 if ny else .525
        n=8 if ny else 6
        for j in range(n):
            u=(j+.5)*2*extent/n-extent
            for du,z,w,h in ((0,1.698,.048,.049),(.037,1.729,.025,.028)):
                facing_block(g,nx,ny,u+du,sy,z,w,h,face,face,'skyTessera',.002)
    # The geometric merlon/comb is pierced all the way through. Sun seen against sky from either face.
    for side in (-1,1):
        for j in range(3):
            x=side*(.092+j*.133); hi=2.417-.046*j
            g.bevel_box(x,sy,1.824,.049,.080,hi-1.824,'sunShell',.005)
            g.box(side*(.154+j*.128),sy,hi-.057,.169,.081,.056,'sunShell')
            g.box(side*(.154+j*.127),sy,1.862+j*.049,.167,.081,.045,'sunShell')
            g.box(side*(.176+j*.129),sy,hi-.122,.026,.073,.079,'sunAshlar')
    for i in range(12):
        a=tau*i/12
        g.stick((.122*cos(a),sy-.063,2.116+.122*sin(a)),(.247*cos(a),sy-.063,2.116+.247*sin(a)),
                .033,'oldGold',.026,n=6)
    oval(g,(0,sy-.068,2.116),(.164,.041,.164),'sunDisk',28,14)
    for side in (-1,1):
        x=side*.739; y=-.293
        spun(g,x,y,[(1.123,.043),(1.173,.027),(1.548,.012),(1.579,.026),(1.603,.003)],9,
             ['sunHoney','redBeam','oldGold','oldGold'])
        g.stick((x-.087,y,1.493),(x+.087,y,1.493),.021,'oldGold',n=7)
        streamer(g,(x-.074,y,1.488),(x+.074,y,1.488),.218,'team',1.)
        g.box(x,y-.023,1.366,.048,.012,.048,'oldGold')
