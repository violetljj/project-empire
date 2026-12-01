"""A downland ewe in the bind pose of the v2 quadruped rig."""

from math import atan2, cos, exp, sin, tau

from mathutils import Vector

from gen_wave4_animals import AnimalMesh, transverse, tube


SHEEP_ID = "v2_sheep"
SHEEP_PIGMENTS = {
    "fleece": ("d7c4a0", "fleece"),
    "sunlit": ("e4d4b2", "fleece"),
    "undercoat": ("bfa886", "fleece"),
    "mottle": ("cdb794", "fleece"),
    "face": ("665044", "fur"),
    "cheek": ("806554", "fur"),
    "lips": ("4a3730", "skin"),
    "ear": ("84574c", "skin"),
    "hoof": ("40362e", "leather"),
    "iris": ("ad8050", "skin"),
    "eyelid": ("362b26", "skin"),
    "cord": ("8d4f39", "cloth"),
    "bell": ("baa06c", "bronze"),
}

# Y station, transverse radius, sternum, sectional center and back height.
# The ribs are deep, the flank is tucked and the rump has its own wool mass.
BODY = (
    (-.243,.074,.257,.394,.475), (-.213,.118,.212,.378,.519),
    (-.157,.174,.165,.369,.552), (-.092,.212,.157,.360,.562),
    (-.006,.219,.149,.353,.557), (.094,.214,.153,.350,.549),
    (.168,.198,.179,.356,.554), (.231,.164,.199,.363,.540),
    (.293,.121,.227,.364,.495), (.328,.051,.288,.374,.433),
)
NECK_PIVOT = (0,-.153,.321)
HEAD_PIVOT = (0,-.274,.518)
LEGS = {
    "ForeL": (-.124,-.155,.296,-.172,.163,-.150,.043),
    "ForeR": (.129,-.158,.296,-.175,.163,-.153,.043),
    "HindL": (-.127,.203,.304,.146,.171,.211,.043),
    "HindR": (.126,.198,.304,.141,.171,.206,.043),
}


def contour(stations, y):
    row = next(i for i in range(len(stations)-1) if y <= stations[i+1][0]+1e-9)
    a, b = stations[row:row+2]
    t = (y-a[0])/(b[0]-a[0])
    p, q = stations[max(0,row-1)], stations[min(len(stations)-1,row+2)]
    return [(2*t**3-3*t*t+1)*a[i] + (-2*t**3+3*t*t)*b[i]
            + (t**3-2*t*t+t)*(b[i]-p[i])*.5 + (t**3-t*t)*(q[i]-a[i])*.5
            for i in range(1,5)]


def fleece(brush):
    # Sculpt low, directional folds directly into the pelt so its silhouette
    # stays continuous at RTS scale. The fine crimp is in the PBR texture.
    tufts = [(-.207+.065*j+.014*sin(k+2*j), (k+.54*(j%2))*tau/8+.11*sin(j+3*k),
               .041+.008*cos(k+2*j), .046+.008*sin(2*k+j))
              for j in range(8) for k in range(8)]
    rows, sides = 26, 34
    rings = []
    for j in range(rows):
        y = BODY[0][0]+(BODY[-1][0]-BODY[0][0])*j/(rows-1)
        width, belly, center, back = contour(BODY,y)
        points = []
        for k in range(sides):
            angle = (k+.13*sin(j*.61))*tau/sides
            up = sin(angle)
            contour_rise = back-center if up >= 0 else center-belly
            ridge = 0.0
            for cy, root, axial, across in tufts:
                u = (y-cy)/axial
                if abs(u) > 2.1:
                    continue
                v = .18*atan2(sin(angle-root),cos(angle-root))/across
                uv = (u-.23*v)**2+(v+.23*sin(u*1.7))**2
                if uv < 4.2:
                    ridge += .024*exp(-uv*1.15)-.004*exp(-((uv-1.45)/.62)**2)
            ridge *= min(1,j/3,(rows-1-j)/4)
            points.append(((width+ridge)*cos(angle),y,center+(contour_rise+ridge)*up))
        rings.append(points)
    base = len(brush.mesh.faces)
    brush.sections(rings,"fleece")
    for row in range(rows-1):
        for index in range(sides):
            lift = sin((index+.5)*tau/sides)
            shade = lift+.13*sin(row*.51+index*2.1)
            if shade > .48:
                tag = "sunlit"
            elif shade < -.68:
                tag = "undercoat"
            elif shade < -.27:
                tag = "mottle"
            else:
                continue
            brush.mesh.face_materials[base+1+row*sides+index] = tag


def eye(brush, sign):
    pos = Vector((sign*.072,-.342,.511))
    normal = Vector((sign*.91,-.38,.13)).normalized()
    side = Vector((sign*.39,.92,0)).normalized()
    up = normal.cross(side).normalized()*sign
    for width, height, depth, tag in (
        (.022,.014,0,"face"),(.0185,.0105,.003,"eyelid"),
        (.0125,.008,.006,"iris"),(.0105,.0031,.008,"eyelid"),
    ):
        rim = [pos+normal*depth+side*width*cos(tau*i/10)+up*height*sin(tau*i/10)
               for i in range(10)]
        brush.solid(rim+[pos+normal*(depth+.004)],[(i,(i+1)%10,10) for i in range(10)],tag)


def ear(model, sign, side):
    root = (sign*.070,-.281,.523)
    name = f"Ear{side}"
    model.bone(name,root,"Head")
    shell = model.brush(name)
    outer = [Vector((sign*x,y,z)) for x,y,z in (
        (.066,-.281,.530),(.114,-.326,.547),(.165,-.320,.538),(.224,-.278,.510),
        (.236,-.245,.490),(.178,-.225,.480),(.114,-.244,.493),(.070,-.271,.501),
    )]
    shell.plate(outer,(0,.015,.009),"face")
    center = sum(outer,Vector())/len(outer)
    inset = [center+(p-center)*.72+Vector((0,-.010,.004)) for p in outer]
    shell.solid(inset+[center+Vector((0,-.013,.005))],[(i,(i+1)%8,8) for i in range(8)],"ear")


def wool_rings(brush, centers, sides, depth):
    """Raise low locks along the direction the wool grows around a bend."""
    first = len(brush.mesh.vertices)
    tube(brush,centers,"fleece",sides=sides)
    for row, center in enumerate(centers):
        taper = min(1,.42+.33*row,1.24-.12*row)
        origin = Vector(center[:3])
        for i in range(sides):
            vertex = brush.mesh.vertices[first+row*sides+i]
            radial = (vertex-origin).normalized()
            angle = tau*i/sides
            wave = .5+.5*cos(8*angle-.76*row+.43*sin(3*angle+.6*row))
            vertex += radial*depth*taper*(wave**2-.35)


def leg(model, name, stance):
    x, hip, hip_z, knee, knee_z, ankle, ankle_z = stance
    model.bone(name,(x,hip,hip_z),"Torso")
    model.bone(name+"Shin",(x,knee,knee_z),name)
    model.bone(name+"Hoof",(x,ankle,ankle_z),name+"Shin")
    tube(model.brush(name),[
        (x*.87,hip,hip_z+.046,.037,.044),
        (x*.96,hip-.008,hip_z+.009,.037,.038),
        (x,(hip+knee)/2,(hip_z+knee_z)/2,.027,.032),
        (x,knee,knee_z+.013,.025,.029), (x,knee,knee_z-.018,.023,.025),
        (x,(knee+ankle)/2,(knee_z+ankle_z)/2,.018,.022),
        (x,ankle+.005,ankle_z+.026,.019,.021), (x,ankle,ankle_z-.013,.020,.022),
    ],"face",sides=9)
    proximal, distal = model.groups[name], model.groups.setdefault(name+"Shin",[])
    for vertex in list(proximal):
        height = model.vertices[vertex].z
        weight = max(0,min(1,(knee_z+.045-height)/.09))
        if weight == 1:
            proximal.remove(vertex)
            distal.append(vertex)
        elif weight:
            model.blended[vertex] = name+"Shin",weight
    model.brush(name).loft([
        (x,(hip+knee)/2,knee_z+.047,.025,.032),
        (x,hip-.008,hip_z-.033,.045,.052),
        (x*.93,hip,hip_z+.009,.053,.057),
        (x*.88,hip+.002,hip_z+.067,.053,.052),
    ],"mottle",sides=11)
    # Each hoof has two tapered cloven toes and a common pastern.
    hoof = model.brush(name+"Hoof")
    for sign in (-1,1):
        toe = x+sign*.0115
        hoof.loft([(toe,ankle-.013,0,.011,.028),(toe,ankle-.013,.010,.012,.030),
                   (toe,ankle-.005,.032,.011,.023),(x+sign*.008,ankle,.046,.009,.017)],
                  "hoof",sides=6)


def collar(model):
    neck = model.brush("Neck")
    path = [Vector((.109*cos(tau*i/22),-.214+.070*sin(tau*i/22),.434+.056*sin(tau*i/22)))
            for i in range(23)]
    tube(neck,[(*p,.007,.007) for p in path],"cord",sides=5,caps=(False,False))
    model.bone("Bell",(0,-.292,.390),"Neck")
    bell = model.brush("Bell")
    bell.loft([(0,-.299,.350,.027,.021),(0,-.298,.356,.025,.020),
               (0,-.297,.377,.016,.014),(0,-.292,.389,.009,.009)],"bell",sides=12)
    bell.jewel((0,-.299,.346),(.009,.009,.011),"hoof")


def sheep_mesh(identity):
    model = AnimalMesh(identity)
    model.blended = {}
    model.bone("Torso",(0,.014,.336))
    fleece(model.brush("Torso"))
    model.bone("Tail",(0,.272,.399),"Torso")
    tube(model.brush("Tail"),[(0,.260,.412,.054,.057),(0,.317,.397,.055,.057),
                             (0,.350,.361,.043,.044),(0,.342,.307,.028,.029),
                             (0,.328,.285,.012,.015)],"mottle",sides=11)
    model.bone("Neck",NECK_PIVOT,"Torso")
    wool_rings(model.brush("Neck"),[(0,-.118,.330,.123,.113),(0,-.163,.378,.124,.115),
                                  (0,-.197,.429,.111,.104),(0,-.233,.478,.101,.090),
                                  (0,-.274,.520,.080,.073)],22,.011)
    model.bone("Head",HEAD_PIVOT,"Neck")
    head = model.brush("Head")
    first_face = len(model.faces)
    head_sides = 17
    transverse(head,[(-.248,.507,.063,.055),(-.289,.512,.087,.066),
                     (-.323,.504,.079,.065),(-.361,.482,.066,.052),
                     (-.410,.447,.052,.037),(-.447,.432,.046,.025),
                     (-.457,.427,.032,.017)],"face",sides=head_sides)
    for row in (2,3,4):
        for column in range(head_sides):
            direction = tau*(column+.5)/head_sides
            if -.54 < sin(direction) < .14 and abs(cos(direction)) > .84:
                model.face_materials[first_face+1+row*head_sides+column] = "cheek"
    wool_rings(head,[(0,-.247,.549,.055,.042),(0,-.280,.563,.085,.044),
                    (0,-.315,.557,.081,.035),(0,-.344,.551,.060,.027),
                    (0,-.359,.546,.036,.018)],16,.014)
    transverse(head,[(-.432,.431,.048,.024),(-.455,.429,.045,.021),
                     (-.467,.426,.032,.016)],"lips",sides=12)
    model.bone("Jaw",(0,-.322,.441),"Head")
    transverse(model.brush("Jaw"),[(-.315,.447,.056,.028),(-.360,.424,.059,.021),
                                   (-.412,.407,.049,.014),(-.454,.410,.034,.011)],"face",sides=12)
    for sign,side in ((-1,"L"),(1,"R")):
        eye(head,sign)
        head.jewel((sign*.023,-.464,.433),(.011,.004,.007),"eyelid")
        ear(model,sign,side)
    for name,stance in LEGS.items():
        leg(model,name,stance)
    collar(model)
    return model
