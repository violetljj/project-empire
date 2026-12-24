"""Replace the shoulder disc and hood with a labourer's cut, kept in one rig."""
from math import sin,cos,tau

import numpy as np
from aegis_folk_cloth import normal


def workshirt(glb, beard=0, hat='straw', *, linen=False):
    mesh=glb.document["meshes"][0]["primitives"][0]
    attr=mesh['attributes']
    ns=[glb.document['nodes'][i]['name'] for i in glb.document['skins'][0]['joints']]
    tri=glb.array(mesh['indices']).reshape(-1,3)
    remove=np.zeros(5809,bool)
    remove[86:2795]=True
    remove[4256:4306]=True
    remove[5665:]=True
    pos=glb.array(attr["POSITION"])
    remove[4306:5665]=(pos[4306:5665,0]<-.11)

    clean=tri[~remove[tri].any(axis=1)]
    assert len(tri)-len(clean)==3129
    kept,remap=np.unique(clean,return_inverse=True)
    new={key:[] for key in attr}
    faces=[]
    seams=[]
    def vertex(p,uv,team,weights):
        i=len(new["POSITION"])
        new["POSITION"].append(np.array(p)*.001)
        new["JOINTS_0"].append([ns.index(j) for j in weights]+[0]*(4-len(weights)))
        new["WEIGHTS_0"].append(list(weights.values())+[0]*(4-len(weights)))
        new["TEXCOORD_0"].append(np.array(uv)/[800.,1728.])
        new["COLOR_0"].append([255 if team else 0,255,255,255])
        return i

    # Strips run from the crown downwards. Keep the UV seam at the back.
    def turn(rows,n,at):
        last=None
        for j,row in enumerate(rows):
            ring=[]
            for i in range(n+1):
                t=i/n
                ring.append(vertex(*at(row,(t-.5)*tau,t,j)))
            seams.append((ring[0],ring[-1]))
            if last:
                for k in range(n):
                    faces.extend(((last[k],ring[k],last[k+1]),(last[k+1],ring[k],ring[k+1])))
            last=ring

    def skin(row,a,t,j):
        y,rx,rz,z,head=row
        p=(-1+rx*sin(a),y,z+rz*cos(a))
        return p,(583,1528),False,{"Head":head,"Neck":1-head}
    if linen:
        from aegis_linen import PANELS, SLEEVES, body, rolled
        turn([(632,30,34,-4,.85),(601,26,31,-8,.44),(578,29,33,-8,.09),
              (544,45,47,-9,0)],12,skin)
    else:
        turn([(632,32,36,-4,.85),(601,31,36,-6,.70),(578,32,34,-8,.2),
              (549,47,42,-9,0)],12,skin)

    def hair(row,a,t,j):
        h,rx,rz=row
        # Short brown forelock, loose at the ears, ragged over the nape.
        hairline=38*max(0,cos(a))**.67+13*cos(a)+3*sin(3*a)
        y=h+(j/4)**1.3*hairline-6*sin(a)
        y+=j*(.8*cos(11*a)+.9*sin(7*a+1))
        ripple=2.6*sin(9*a+.4*j)+1.9*sin(13*a+j*.3)
        p=(-1+(rx+ripple)*sin(a),y,-9+(rz+ripple)*cos(a))
        return p,(20+133*t,974+j*28),False,{"Head":1.}
    if hat=='bare':
        # Sweep the parting sideways and break up the ends above the brow.
        def locks(row,a,t,j):
            h,rx,rz=row
            depth=(j/9)**2
            front=max(0,cos(a))
            u=a+.42*depth
            wave=sin(9*u+.61*j)+.5*cos(14*u+.31*j)
            r=wave*min(rx/8,1)*(2+1.1*depth)
            y=h+depth*(53*front**.55+9*cos(a)+6*sin(4*a)+5*wave+12*sin(a)**2)-6*sin(a)*min(rx/25,1)
            p=(-1-10*(1-j/9)+(rx+r)*sin(a),y,-8+(rz+r)*cos(a))
            return p,(18+134*t,974+12*j),False,{"Head":1.}
        turn([(708,.5,1),(706,17,23),(700,32,39),(690,42,51),(679,46,54),
              (665,47,55),(650,46,54),(638,44,51),(630,41,48),(623,37,44)],32,locks)
    else:
        turn([(693,32,40),(683,41,48),(666,45,53),(644,46,54),(630,38,48)],18 if linen else 20,hair)

    if beard:
        # Open at the ears. The beard follows the jaw, not the neck.
        for j,(rx,rz,mid) in enumerate(((37,49,619),(35,51,610),(28,45,603),(18,32,600))):
            line=[]
            for k in range(11):
                a=(k-5)*.314
                fall=beard*(j/3)**1.8*(cos(a)+.12*sin(8*a))
                y=mid+sin(a)**2*(25-2*j)-fall+1.4*sin(7*a+j*.6)
                pt=(-1+rx*sin(a),y,-2+rz*cos(a)+.25*fall)
                line.append(vertex(pt,(20+13*k,977+j*34),False,{"Head":1.}))
            if j:
                for k in range(10):
                    faces.extend(((prev[k],line[k],prev[k+1]),(prev[k+1],line[k],line[k+1])))
            prev=line

    # A shallow straw crown and a broad brim, cut back at one temple. The
    # underside comes back to the brow, so the hat can stay single-sided.
    def straw(row,a,t,j):
        h,r,v=row
        brim=max(0,(r-53)/43)
        kink=sin(3*a+.44)+.35*cos(6*a)
        radial=r+brim*(4.6*kink+2.1*sin(9*a)+1.6*cos(13*a))+min(r/25,1)*1.3*sin(4*a+.6)
        droop=brim*(8*kink-6*sin(a-.7)+8*cos(a)-3*cos(2*a))
        y=h+droop+min(r/35,1)*(4*cos(a)-4*sin(a))
        p=(-3+radial*sin(a),y,-8+(radial+5)*cos(a))
        return p,(364+198*t,1447+v),False,{"Head":1.}
    if hat=='straw':
        turn([(736,.9,4),(733,21,27),(724,38,50),(709,48,66),
              (689,52,94),(683,55,109),(677,74,133),(670,91,161),
              (667,94,167),(664,91,176),(672,74,205),(678,46,250)],20 if linen else 24,straw)
    elif hat=='wool':
        def wool(row,a,t,j):
            y,r,shift=row
            r+=min(1,r/30)*(1.7*sin(6*a+j*.52)+1.5*cos(4*a-j*.25))
            p=(shift+r*sin(a),y+min(r/39,1)*(7*cos(a)+3*sin(a)),-6+(r+5)*cos(a))
            return p,(364+198*t,1451+24*j),False,{"Head":1.}
        turn([(719,.5,-18),(718,19,-17),(711,38,-14),(701,51,-11),
              (688,58,-7),(676,57,-4),(674,52,-3),(678,55,-3),
              (669,56,-3),(661,54,-3),(663,45,-3)],24,wool)

    def binding(row,a,t,j):
        h,r=row
        r+=.8*cos(5*a+.4*j)
        p=(-3+r*sin(a),h+4*cos(a)-4*sin(a)+1.6*sin(4*a+j*.6),-8+(r+5)*cos(a))
        return p,(370+182*t,1524+9*j),True,{"Head":1.}
    if hat=='straw':
        turn([(696,52.5),(691,54),(683,56)],18 if linen else 20,binding)

    def blouse(row,a,t,j):
        h,rx,rz=row
        # Gathering at the belt runs into the lower panels.
        fold=sin(8*a+j*.46)+.45*cos(11*a-j*.25)+.53*sin(4*a-j)
        amp=4.1 if h<380 or 407<h<476 else 2.2
        x=(rx+amp*fold)*sin(a)
        z=-6+(rz+amp*fold)*cos(a)
        y=h+fold*amp*.76
        if h<343:
            y+=7*cos(a)+4*sin(4*a)+12*sin(a+.2)
        if h>=558:
            y-=max(0.,cos(a))**8*18
        if h>477:
            weights={"Chest":1.}
        elif h>=404:
            b=(h-404)/73
            weights={"Chest":b,"Spine":1-b}
        elif h>338:
            b=(h-338)/66
            weights={"Spine":b,"Pelvis":1-b}
        else:
            l=min(1,max(0,.5+x/85))
            b=(338-h)/120*.84
            weights={"Pelvis":1-b,"Thigh.L":l*b,"Thigh.R":(1-l)*b}
        return (x,y,z),(173+137*t,811+j*9.7),False,weights
    # Open throat, surplus cloth billowing over the belt. The uneven
    # shirt tail ends at the hips rather than hanging over the knees.
    turn(PANELS if linen else [(583,27,26),(577,40,39),(568,54,43),(552,87,52),
          (534,97,66),(510,94,66),(468,81,61),(439,80,62),(422,87,64),
          (413,80,59),(398,67,54),(380,78,60),(349,92,74),
          (315,99,81),(298,104,86)],22,body if linen else blouse)

    def breeches(row,a,t,j):
        h,x,z,w,d,b=row
        crease=sin(a*5+j*.62)+.61*sin(a*3-j*1.4)
        leg='Thigh.'+side
        blend={"Pelvis":b,leg:1-b} if h>237 else {leg:b,"Shin."+side:1-b}
        p=(sign*x+(w+2*crease)*sin(a),h+4*crease,z+(d+2.4*crease)*cos(a))
        return p,(623+160*t,1454+28*j),False,blend

    def sleeve(row,a,t,j):
        h,rx,rz,x,weight=row
        rip=2.1*sin(7*a+.51*j)+1.6*sin(3*a-.21*j)
        p=(sign*x+(rx+rip)*sin(a),h+sign*4*sin(a)+rip+sign*1.5,-13+(rz+rip)*cos(a))
        uv=(19+128*t,1272+j*13)
        owner={"Arm."+side:weight,"Chest":1-weight}
        if h<=457:
            owner={"Arm."+side:weight,"Fore."+side:1-weight}
        return p,uv,False,owner

    def forearm(row,a,t,j):
        h,x,r,z,weight=row
        p=(sign*x+r*sin(a),h+sign*6*sin(a),z+r*cos(a))
        return p,(583,1528),False,{"Fore."+side:weight,"Hand."+side:1-weight}

    for side,sign in (("L",1),("R",-1)):
        turn([(350,38,-7,40,45,.62),(302,41,-9,42,48,.35),
              (250,47,-13,42,49,0),(211,51,-14,37,39,.81),
              (188,54,-14,39,40,.48),(172,55,-16,36,33,.19),
              (147,57,-19,33,32,0),(128,58,-22,37,35,0),
              (111,58,-22,28,26,0),(97,58,-23,23,23,0)],11,breeches)
        turn(SLEEVES if linen else [(550,12,14,59,0),(544,26,35,73,.28),(528,35,39,86,.64),
              (505,33,36,102,1),(474,28,33,112,1),(461,32,34,118,1),
              (454,29,31,121,.71),(449,34,35,123,.71),(434,32,33,129,.17),
              (429,24,25,132,.15)],12,
             (lambda *args: rolled(*args,side,sign)) if linen else sleeve)
        z=-16 if side=="L" else -6
        turn([(456 if linen else 444,126,15,-13,1),(431,132,21,-12,1),(414,145,21,z,.98),
              (395,155,19,z+6,.88),(362,169,14,z+16,.12)],10,forearm)

    # A flash of indigo showing beneath the old leather belt.
    def sash(row,a,t,j):
        h,rx,rz=row
        p=((rx+1.6*sin(8*a))*sin(a),h+6*sin(a)+2.8*cos(3*a+.31*j),rz*cos(a))
        return p,(370+186*t,1530+13*j),True,{"Spine":.8,"Pelvis":.2}
    turn([(391,71,62),(384,83,76),(373,85,79),(370,82,73)],18,sash)
    # Thumb and four folded fingers enclose the handle instead of rotating
    # a flattened palm around it. The palm centre is the old grip socket.
    from mathutils import Vector, Quaternion
    grip=Vector((-.1739,.3451,.0149))*1000
    wrist=Quaternion((0,0,1),-.29)
    def hand(row,a,t,j):
        x,y,rx,rz=row
        pos=grip+wrist@Vector((x+rx*sin(a),y,rz*cos(a)))
        return pos,(583,1528),False,{"Hand.R":1.}
    turn([(-1,32,12,12),(-3,21,15,16),(-7,8,13,23),(-9,-6,11,23),
          (-9,-13,7,20)],12,hand)
    def curl(path,z):
        for i,(x,y,r) in enumerate(path):
            k=path[max(0,i-1)]
            l=path[min(i+1,len(path)-1)]
            dx,dy=l[0]-k[0],l[1]-k[1]
            norm=(dx*dx+dy*dy)**.5
            ring=[]
            for j in range(6):
                a=tau*j/6
                axis=Vector((x-r*dy*sin(a)/norm,y+r*dx*sin(a)/norm,z+r*cos(a)))
                ring.append(vertex(grip+wrist@axis,(583,1528),False,{"Hand.R":1.}))
            if i:
                for j in range(6):
                    k=(j+1)%6
                    faces.extend(((last[j],ring[j],last[k]),(last[k],ring[j],ring[k])))
            last=ring
    for z in (-15,-5,5,15):
        curl([(-12,-4,6),(-9,-13,5.9),(5,-14,5.2),(12,-6,5),(11,4,3.5),(8,7,.8)],z)
    curl([(0,17,8),(10,10,7.5),(16,4,6.5),(15,-3,4.5),(13,-5,1.)],11)
    # Double binding and a crossed linen tie. Put the facing on the height
    # of the old garment rather than asking another material to do the work.
    def edge(points,uv):
        last=None
        for x,y,z,w in points:
            row=[vertex((x+w*d,y,z+(1-abs(d))*1.8),uv,False,{"Chest":1.}) for d in (-1,0,1)]
            if last:
                for i in range(2):
                    faces.extend(((last[i],row[i],last[i+1]),(last[i+1],row[i],row[i+1])))
            last=row
    for sign in (1,-1):
        edge([(29*sign,577,24,4),(21*sign,565,35,5),(12*sign,548,49,5),
              (9*sign,538,64,4),(6*sign,514,65,5),(2*sign,492,62,3)],(84,1024))
        for height in (535,518):
            edge([(sign*12,height,68,2.6),(-sign*9,height-15,68,2.4)],(121,1343))
    edge([(0,552,56,11),(0,537,64,10),(0,514,65,7),(0,491,61,1)],(57,1064))
    # A diagonal worn strap leading to the existing left hip satchel.
    for zdir in (1,-1):
        last=None
        route=[(-53,572,1),(-55,555,53),(-40,532,68),(-20,504,72),
               (7,471,69),(30,441,68),(52,420,64),(65,396,57),(72,378,50)]
        if linen:
            route=[(-53,570,0),(-55,566,33),(-55,552,46),(-45,537,57),
                   (-30,514,65),(-9,487,70),(12,462,66),(29,444,65),
                   (46,426,68),(55,415,54),(63,398,39),(68,378,33)]
        for x,h,z in route:
            b=max(0,min(1,(h-404)/73))
            if (beard or hat!='straw') and zdir<0:
                z = {555:43,532:62,504:68,471:65,441:63,420:56,396:43,378:37}.get(h,z)
            strip=[vertex((x+u*7,h+u*5,-5+zdir*(z+1.2*(1-abs(u)))),
                          (602+u*4,1468+(567-h)*.75),False,
                          {"Chest":b,"Spine":1-b}) for u in (-1,0,1)]
            if last:
                for i in range(2):
                    faces.extend((f if zdir==1 else f[::-1]) for f in
                                 ((last[i],strip[i],last[i+1]),(last[i+1],strip[i],strip[i+1])))
            last=strip
    if len(clean)+len(faces)>5999:
        print("[art-review] mantle exceeds the original 5999 triangle reference")


    points=np.asarray(new["POSITION"])
    tris=np.asarray(faces)
    v0,v1,v2=points[tris].transpose(1,0,2)
    no=np.zeros_like(points)
    for index in tris.T:
        np.add.at(no,index,normal(np.cross(v1-v0,v2-v0)))
    for a,b in seams:
        no[a]=no[b]=no[a]+no[b]
    no=normal(no)
    tan=np.stack((points[:,2]+.009,np.zeros(len(points)),-points[:,0]),axis=1)
    tan=normal(tan-no*(no*tan).sum(axis=1)[:,None])
    new["NORMAL"]=no
    new["TANGENT"]=np.column_stack((tan,np.ones(len(no))))
    new["TEXCOORD_1"]=new["TEXCOORD_0"]
    indices=np.concatenate((remap.reshape(-1,3),tris+len(kept)))
    payload={}
    def record(idx,x):
        acc=glb.document["accessors"][idx]
        acc['count']=len(x)
        if 'min' in acc:
            acc.update(min=x.min(0).tolist(),max=x.max(0).tolist())
        payload[acc["bufferView"]]=x.tobytes()
    for label,i in attr.items():
        a=glb.source_accessors[i]
        if label=="COLOR_0":
            data=np.frombuffer(glb.view(a['bufferView']),np.uint8).reshape(-1,4).copy()
        else:
            data=glb.array(i)
        record(i,np.concatenate((data[kept],np.asarray(new[label],dtype=data.dtype))))
    record(mesh['indices'],indices.reshape(-1,1).astype(tri.dtype))
    mesh["extras"].update(empireFrontVertices=len(kept)+len(points),empireFrontTriangles=len(indices))
    glb.binary.clear()
    glb.document['bufferViews']=[]
    for i,view in enumerate(glb.source_views):
        props={k:v for k,v in view.items() if k not in ('buffer','byteOffset','byteLength')}
        glb.append(payload.get(i,glb.view(i)),**props)
