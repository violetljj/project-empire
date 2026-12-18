"""The merchant council hears petitions above twin gravity-fed spillways."""
from math import cos, sin, tau


def stepped_water(k,rank):
    k.box((0,-.01,.271),(2.116,.762,.469),'sand')
    k.box((0,-.012,.511),(2.171,.781,.047),'plaster')
    for i in range(6):
        y = -1.633+.228*i
        k.box((0,y,.081+.041*i),(1.209,.231,.088+.082*i),'lime')
        k.box((0,y-.066,.122+.082*i),(1.194,.112,.028),'plaster')
    for side in (-1,1):
        x = .823*side
        # The water descends over two lips beside the stairs. Every basin
        # has a real rim and a recess below its dry coping.
        for i,(front,back,h) in enumerate([(-1.75,-1.236,.197),(-1.236,-.801,.362),
                                            (-.801,-.379,.529)]):
            mid = (back+front)/2
            k.box((x,mid,(h+.037)/2),(.398,back-front,h-.037),'sand')
            k.box((x,mid,h),(.374,back-front,.031),'jade')
            k.box((x,mid,h+.014),(.332,back-front,.019),'turquoise')
            for s in [-1,1]:
                k.box((x+s*.222,mid,(h+.114)/2),(.094,back-front,h+.042),'lime')
                k.box((x+s*.222,mid,h+.083),(.111,back-front+.014,.054),'plaster')
            if i:
                k.box((x,front-.026,h-.021),(.33,.096,.051),'fossil')
                k.sheet([(x-.111,front-.102,h-.148),(x+.111,front-.102,h-.148),
                         (x+.139,front,h+.026),(x-.139,front,h+.026)],'copper')
            else:
                k.box((x,front-.023,h-.042),(.554,.106,.176),'plaster')
                k.box((x,front-.038,h+.05),(.583,.128,.068),'lime')
        k.box((x,-.311,.658),(.37,.168,.314),'turquoise')
        k.box((x,-.383,.756),(.207,.192,.102),'gold')
        k.sheet([(x-.047,-.548,.552),(x+.047,-.548,.552),
                 (x+.047,-.468,.751),(x-.047,-.468,.751)],'copper')
        # Low stepped retaining walls beyond the water.
        for i in range(3):
            k.box((side*1.44,-1.299+.446*i,.118+.057*i),
                  (.731,.461,.158+.114*i),'sand')
        if rank:
            k.box((side*1.749,-.828,.314),(.145,1.455,.548),'lime')
            k.box((side*1.754,-.833,.613),(.178,1.51,.059),'plaster')


def guild_turret(k,x,y,z,rank):
    # The treasury lantern is broader, lower and round, unlike the high
    # square wind scoop opposite. Only the prosperous guild can gild it.
    height = [.149,.304,.464][rank]
    k.drum((x,y,z-.035),.472,.492,.12,8,'plaster')
    k.drum((x,y,z+.08),.386,.389,height,8,'sand')
    if rank:
        for i in range(8):
            a = (i+.5)*tau/8
            ux,uy = cos(a),sin(a)
            def pt(side,h):
                return x+.368*ux-side*uy, y+.368*uy+side*ux, z+.064+h*height
            k.panel([pt(-.068,.15),pt(.068,.15),pt(.068,.76),pt(0,.92),
                     pt(-.068,.76)],'shade')
            k.drum((x+cos(i*tau/8)*.394,y+sin(i*tau/8)*.394,z+.052),
                   .046,.033,height+.061,6,'plaster')
    z += .084+height
    k.drum((x,y,z-.017),.473,.501,.082,12,'turquoise')
    k.dome((x,y,z+.059),.489,.409,14,'gold' if rank else 'snow')
    if rank:
        k.drum((x,y,z+.441),.121,.03,.124,8,'clay')
        k.drum((x,y,z+.554),.061,0,.191,7,'gold')
