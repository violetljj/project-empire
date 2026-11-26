"""The veteran oak, upland spruce and gold-bearing granite outcrop."""

from math import cos, pi, sin, tau
from random import Random

from mathutils import Vector

from building_craft import Joinery, palette
from common_utils import export_glb, reset_scene


# Vertex pigment supplies the large colour masses; the PBR relief supplies the grain.
SWATCHES = {
    'bark': {'umber':'735439', 'fissure':'594231', 'cork':'a18156', 'moss':'829154'},
    'leaf': {'olive':'808d40', 'fern':'95a751', 'canopy':'6d893e', 'sunleaf':'b5bd62',
             'shadowleaf':'4d703c', 'lime':'a4b657'},
    'needle': {'fir':'426c59', 'pine':'638665', 'lightneedle':'90a774', 'tip':'a6b57b'},
    'granite': {'bedrock':'515561', 'fracture':'696972', 'granite':'899097',
              'weathering':'a3a297', 'mica':'b4a998', 'dust':'8d806b'},
    'gold': {'bullion':'f7c052', 'honeygold':'e7a438', 'electrum':'ffe090'},
    'wood': {'timber':'936c49', 'endgrain':'c8a175'}, 'rope': {'hemp':'c0a478'},
}
COLORS = {tag: colour for patches in SWATCHES.values() for tag,colour in patches.items()}
PROFILE = {tag: profile for profile, patches in SWATCHES.items() for tag in patches}
UP = Vector((0,0,1))


def limb(g, path, sides, colour, phase=0):
    """Swept, twisting wood. Sections follow the changing tangent of the limb."""
    pts = [Vector(p[:3]) for p in path]
    reference = Vector((0,1,0)) if abs((pts[-1]-pts[0]).normalized().y)<.83 else Vector((1,0,0))
    rings = []
    for j,(p,section) in enumerate(zip(pts,path)):
        tangent = (pts[min(j+1,len(pts)-1)]-pts[max(0,j-1)]).normalized()
        across = tangent.cross(reference).normalized()
        v = tangent.cross(across)
        ring = []
        for i in range(sides):
            a = phase+tau*i/sides+.075*j
            r = section[3]*(1+.07*sin(3*a+j*.25))
            ring.append(p+r*(across*cos(a)+v*sin(a)))
        rings.append(ring)
    g.rings(rings,colour)


def oak_lobe(g, rng, center, width, depth, height, shade):
    """Low scalloped mass on a twig, with a windward crest and a broken lower edge."""
    # The perimeter alternates drooping leafy fingers with smaller inward clefts.
    lobes = 6
    rim, shoulder = [], []
    for i in range(lobes):
        a = tau*i/lobes + rng.uniform(-.11,.11)
        outer = rng.uniform(.96,1.19)
        notch = rng.uniform(.63,.84)
        rim.extend((center+Vector((width*outer*cos(a),depth*outer*sin(a),-height*rng.uniform(.20,.52))),
                    center+Vector((width*notch*cos(a+.46),depth*notch*sin(a+.46),height*rng.uniform(-.19,.10)))))
        shoulder.append(center+Vector((width*(.72*cos(a+.05)+.095),
                                       depth*(.74*sin(a+.05)-.10),
                                       height*rng.uniform(.22,.68))))
    tip = center+Vector((width*.20,-depth*.07,height))
    underside = center+Vector((-.09*width,.07*depth,-height*.60))
    edge = len(rim)
    bottom, top = edge+lobes, edge+lobes+1
    pts = rim+shoulder+[underside,tip]
    faces, tones = [], []
    for i in range(lobes):
        a,b,c = 2*i,2*i+1,(2*i+2)%edge
        u,v = edge+i,edge+(i+1)%lobes
        faces.extend([(bottom,b,a),(bottom,c,b),(a,b,u),(b,v,u),(b,c,v),(u,v,top)])
        tones.extend(['shadowleaf','shadowleaf',shade,'canopy',shade,'fern' if i%3==0 else shade])
    g.solid(pts,faces,tones)


def leaf_rosette(g, p, azimuth, reach, shade):
    """Three folded limber leaves break the outline of the denser crown."""
    for offset,scale,rise in ((-.77,.82,.04),(.05,1,-.15),(.88,.77,.10)):
        a = azimuth+offset
        f = Vector((cos(a),sin(a),rise))
        side = Vector((-sin(a),cos(a),0))
        length = reach*scale
        tip = p+f*length-UP*length*.15
        shoulder = p+length*.57*f
        pts = [p, shoulder+side*length*.22, shoulder+UP*length*.14,
               shoulder-side*length*.24, tip]
        g.solid(pts,[(0,2,1),(1,2,4),(0,3,2),(2,3,4)],[shade,shade,'canopy',shade])


def oak(g):
    rng = Random(1709)
    limb(g,[(0,0,.025,.154),(-.052,.022,.22,.142),(-.10,-.012,.43,.115),
            (-.035,.013,.63,.111),(.058,.048,.82,.091),(.044,.102,1.04,.064),
            (.098,.113,1.27,.043),(.026,.105,1.56,.020)],9,'umber')
    for i in range(7):
        a = i*tau/7+.24
        axis = Vector((cos(a),sin(a),0))
        side = Vector((-sin(a),cos(a),0))
        points = [(-.054,.009,.34,.050),(*(.115*axis+.025*side+UP*.117),.058),
                  (*(.22*axis-.024*side+UP*.045),.039),(*(.32*axis-.043*side+UP*.020),.013)]
        limb(g,points,5,'moss' if i in (1,3,6) else 'cork',a)
    # Broken lateral limb has a honey-coloured face and two raised bark seams.
    limb(g,[(-.065,.012,.53,.052),(-.143,-.104,.61,.037),
            (-.18,-.132,.66,.035)],6,['umber']+['umber','cork','umber','umber','moss','umber']*2+['endgrain'])
    # Each main fork has a distinct elbow and a second lateral limb; their gaps remain visible.
    boughs = [(3.43,.54,.47,1.04),(-1.27,.41,.56,1.31),(.10,.49,.72,1.40),
              (1.60,.40,.78,1.51),(2.65,.33,.94,1.62),(-.68,.23,1.06,1.70)]
    for index,(a,reach,z,h) in enumerate(boughs):
        f, s = Vector((cos(a),sin(a),0)), Vector((-sin(a),cos(a),0))
        start = Vector((-.047+index*.018,.024,z))
        knee = start+f*reach*.41+s*(.065 if index%2 else -.065)+UP*.11
        fore = start+f*reach*.79+s*.035+UP*(h-z)*.48
        end = start+f*reach+UP*(h-z)
        limb(g,[(*start,.076-index*.005),(*knee,.065-index*.004),
                (*fore,.046-index*.002),(*end,.019)],6,'umber')
        other = fore+s*(.155 if index%2 else -.155)+UP*.17
        limb(g,[(*knee,.036),(*fore,.029),(*other,.012)],5,'cork')
        for j,(p,w,d,hh) in enumerate(((end,.213,.183,.167),(other,.161,.167,.133),
                        (end-f*.125+s*.086+UP*.127,.234,.193,.167))):
            shade = ('canopy','olive','fern','lime')[(index+j)%4]
            oak_lobe(g,rng,p,w,d,hh,shade)
            for k in range(2):
                theta = a+(k-.5)*1.78+.6*j
                origin = p+Vector((w*.86*cos(theta),d*.82*sin(theta),hh*.12*(1-k)))
                leaf_rosette(g,origin,theta,.15,shade if k else 'lime')
            if j==2 and index%3!=1:
                leaf_rosette(g,p+Vector((.03,-.02,hh*.88)),a+.5,.105,'sunleaf')


def pine_fan(g, base, heading, length, width, droop, rng):
    """Continuous bough with folded central ridge and comb-like ends of the needle sprays."""
    f = Vector((cos(heading),sin(heading),0))
    s = Vector((-sin(heading),cos(heading),0))
    def spine(t):
        return base+f*length*t+s*length*.065*sin(t*pi)+UP*(.08*sin(t*pi)-droop*t*t)
    # All serrations face outwards, with successively smaller teeth towards the terminal bud.
    rows = [(0,.04),(.15,.34),(.33,.92),(.30,.52),(.54,1),(.48,.56),(.73,.80),
            (.64,.38),(.87,.50),(.81,.25),(.99,.045)]
    if length < .28:
        del rows[8:10]
    pts = []
    for t,spread in rows:
        spine_height = spine(t)
        for sign in (-1,0,1):
            shift = spread*width*(1+.12*sin(5*t+sign))
            pos = spine_height + s*sign*shift
            if sign:
                pos += f*(shift*.32) - UP*shift*(.44+sign*.08)
            pts.append(pos)
    faces, colours = [],[]
    flank = rng.choice(('pine','fir','pine'))
    for j in range(len(rows)-1):
        b = 3*j
        faces.extend([(b,b+3,b+4,b+1),(b+1,b+4,b+5,b+2)])
        colours.extend([flank, 'lightneedle' if j in (2,5,8) else 'pine'])
    g.solid(pts,faces,colours)
    # Two shorter branchlets hang clear of the comb and catch a rim of light.
    for sign in (-1,1):
        p = spine(.43)+sign*s*width*.34
        tip = p+f*length*.38+sign*s*width*.83-UP*droop*.72
        mid = p.lerp(tip,.54)
        pts = [p,mid-s*width*.24,mid+UP*.027,mid+s*width*.24,tip]
        g.solid(pts,[(0,2,1),(1,2,4),(0,3,2),(2,3,4)],['fir','pine','pine','lightneedle'])


def pine(g):
    rng = Random(1931)
    path = [(-.098,.012,.025,.093),(-.068,.012,.32,.081),(-.060,-.015,.62,.067),
            (.015,.011,.91,.056),(.077,.018,1.20,.044),(.084,.007,1.44,.030),
            (.117,.025,1.68,.019),(.103,.038,1.89,.005)]
    limb(g,path,8,'cork')
    for i in range(5):
        a = i*tau/5
        limb(g,[(-.09,0,.18,.037),(-.09+.10*cos(a),.10*sin(a),.047,.031),
                (-.09+.195*cos(a+.12),.20*sin(a+.12),.018,.013)],5,'umber')
    for tier,(x,y,z,reach,width,count) in enumerate(((-.063,-.010,.72,.58,.18,7),
              (.016,.010,1.01,.52,.147,6),(.073,.016,1.27,.411,.128,6),
              (.092,.014,1.49,.300,.113,5),(.110,.030,1.69,.19,.085,4))):
        for i in range(count):
            a = tier*1.82 + tau*i/count + rng.uniform(-.105,.105)
            root = Vector((x,y,z+rng.uniform(-.05,.05)))
            f = Vector((cos(a),sin(a),0))
            span = reach*rng.uniform(.86,1.10)
            elbow = root+f*span*.42+UP*rng.uniform(.04,.085)
            g.stick(root,elbow,.041 if tier<2 else .027,'umber',end_width=.020,n=3)
            pine_fan(g,root.lerp(elbow,.44),a,span*.86,width,span*.24,rng)
    for i in range(3):
        pine_fan(g,Vector((.11,.03,1.78)),tau*i/3+.3,.085,.046,.007,rng)


def bed(g, rng, x,y,z, w,d,h, count, twist):
    base = [(cos(twist+i*tau/count)*w*rng.uniform(.87,1.08),
             sin(twist+i*tau/count)*d*rng.uniform(.88,1.06)) for i in range(count)]
    rings = []
    for t,scale in ((0,.84),(.18,1),(.46,.99),(.49,.97),(.77,.89),(.84,.87),(1,.66)):
        rings.append([(x+px*scale+.069*t,y+py*scale+.02*t,z+h*t+
                       (px*.33+py*.19)*min(t*3,1)) for px,py in base])
    stripes = ('bedrock','fracture','mica','granite','fracture','weathering')
    g.rings(rings,['bedrock']+[c for c in stripes for _ in base]+['granite'])


def crystal(g, p, height, width, lean, phase, sides):
    direction = Vector((cos(phase)*lean,sin(phase)*lean,1)).normalized()
    u = direction.cross(Vector((0,1,0))).normalized()
    v = direction.cross(u)
    rings = []
    for t,scale in ((0,.75),(.25,1),(.75,.91)):
        rings.append([p+direction*height*(t+.045*sin(phase+i)*t)+
                      width*scale*(cos(phase+i*tau/sides)*u+sin(phase+i*tau/sides)*v)
                      for i in range(sides)])
    tip = p+direction*height+u*width*.18
    faces = []
    colours = []
    for k in range(2):
        for i in range(sides):
            j = (i+1)%sides
            faces.append((k*sides+i,k*sides+j,(k+1)*sides+j,(k+1)*sides+i))
            colours.append('honeygold' if (i+1)%3==0 else 'bullion')
    faces.extend([(2*sides+i,2*sides+(i+1)%sides,3*sides) for i in range(sides)])
    colours.extend(['electrum' if i%3 else 'bullion' for i in range(sides)])
    g.solid(rings[0]+rings[1]+rings[2]+[tip],faces,colours)


def gold(g):
    rng = Random(5930)
    for row in ((-.155,.122,0,.38,.26,.44,8,.27),(.20,.077,.008,.255,.235,.37,7,.35),
                (-.256,-.15,0,.233,.139,.18,7,.94),(.175,-.23,0,.24,.141,.18,6,.55)):
        bed(g,rng,*row)
    # Crystal bouquets follow one diagonal seam; secondary points fan out from each mother crystal.
    groups = [(-.30,-.083,.208,.224),(-.15,-.054,.304,.301),(.002,-.053,.358,.335),
              (.145,.042,.338,.301),(.275,.058,.335,.213),(-.26,-.233,.145,.153)]
    for j,(x,y,z,h) in enumerate(groups):
        for k in range(4):
            a = .76+j*.91+k*2.13
            offset = .033 if k else 0
            p = Vector((x+offset*cos(a),y+offset*sin(a),z-.022*k))
            crystal(g,p,h*(1-.14*k),h*(.195 if k==0 else .12),.25+.26*k,a,5)
    # Exposed timber sill and posts disappear under the lip of the outcrop.
    for a,b,width in (((.08,-.311,0),(.091,-.269,.201),.047),
                      ((.37,-.278,0),(.348,-.253,.173),.052),
                      ((.052,-.286,.179),(.384,-.262,.154),.057)):
        g.stick(a,b,width,'timber',n=6)
    for x,y in ((.093,-.269),(.349,-.25)):
        g.stick((x-.012,y-.004,.159),(x+.012,y-.002,.157),.071,'hemp',n=6)
    for i in range(12):
        a = i*.73+.16
        r = rng.uniform(.31,.47)
        x,y = r*cos(a),r*.87*sin(a)
        w = rng.uniform(.027,.050)
        if i%3 == 0:
            crystal(g,Vector((x,y,.004)),w*1.45,w*.82,.82,a,4)
        else:
            g.rings([[(x+w*scale*cos(a+j*tau/5),y+w*scale*.73*sin(a+j*tau/5),z)
                      for j in range(5)] for z,scale in ((0,.86),(.016,1),(.048,.55))],'dust')


def build_ecology(path, name, sculpt, span, colors=COLORS, profiles=PROFILE):
    from pbr_craft import finish_pbr
    reset_scene()
    g = Joinery()
    sculpt(g)
    lo,hi = [Vector([fn(v[i] for v in g.verts) for i in range(3)]) for fn in (min,max)]
    offset = Vector(((hi.x+lo.x)*.5,(hi.y+lo.y)*.5,lo.z))
    scale = span/max(hi.x-lo.x,hi.y-lo.y)
    g.verts = [(v-offset)*scale for v in g.verts]
    obj = g.object(name,palette(colors),ao=True)
    finish_pbr(obj,[profiles[tag] for tag in g.materials])
    export_glb(str(path),export_vertex_color='ACTIVE',export_tangents=True)


def build_oak_tree(path):
    build_ecology(path,'Veteran oak',oak,1.38)


def build_pine_tree(path):
    build_ecology(path,'Highland spruce',pine,1.32)


def build_gold_mine(path):
    build_ecology(path,'Gold-bearing granite',gold,1.16)
