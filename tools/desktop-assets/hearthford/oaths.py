"""The two oaths: author the village in camera-relative tiles, not screen pixels.

After reach.py: Blender 5.3 -b --factory-startup -P packages/assets-gen/blender/v2/ford_bake.py -- all
Then python tools/desktop-assets/hearthford/oaths.py and open 风磨渡·四阶双誓.cmd.
"""
from pathlib import Path
import json
import math
import random
import subprocess

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'dist/hearthford'
SITE=OUT/'harbour/assets/patina'
TITLES={'I':'Ⅰ 钟下乡约','II':'Ⅱ 诸庄联契','III-Spur':'Ⅲ 马刺誓约','III-Elm':'Ⅲ 白榆誓约',
        'IV-Spur':'Ⅳ 王驿长街','IV-Elm':'Ⅳ 千檐济院'}
N,H=96,48
R=math.sqrt(.5)
SLOPE=14


def turn(x,y,deg):
    a=math.radians(deg)
    return x*math.cos(a)-y*math.sin(a),y*math.cos(a)+x*math.sin(a)


def world(u,v,z=0):
    return [H+(u-v)*R,.75+z,H-(u+v)*R]


def shore(u,v):
    # Sheltered quay at the inside of a long bend.
    l=u+14.6+.54*math.sin(.48*v)
    b=v+9.25+.25*math.sin(.66*u)-max(0.,u-5.)*.19
    return min(l,b,(u+v+17.15)*R)


def lane(v):
    return min(0.,(v+1.75)*1.22)+.23*math.sin(v*1.05)


def landscape():
    scene=json.loads((OUT/'ford.json').read_text('utf8'))
    terrain,levels,plots=[],[],[]
    rng=random.Random(427)
    for z in range(N):
        for x in range(N):
            u,v=(x-z)*R,(2*H-x-z-1)*R
            d=shore(u,v)
            border=-4.4+.6*math.sin(u*.31+v*.23)
            if border<d<0:
                ground='shallow_water' if min(d-border,-d)<1.1 else 'deep_water'
                h=0
            else:
                ground='grass' if math.sin(u*.49)+math.sin(v*.6)+rng.random()<.8 else 'meadow'
                h=1
                if abs(u-lane(v)-.18*math.sin(1.66*v))<.73 and -8<v<11:
                    ground='dirt'
                if (-.1<d<.62 or border-.7<d<border) and rng.random()<.48:
                    ground='sand'
                if v>12 or u>17 or d<border-1:
                    rise=max(v-12,u-17,border-d-1)+.95*math.sin(u*.51+v*.21)
                    h+=min(3,max(0,int(rise/3)))
                if (d<border-.5 or v>13 or u>17) and abs(u)<30 and abs(v)<29:
                    density=.17+.14*math.sin(.54*u)*math.cos(.44*v)
                    if (-22<v<-10 or (u>8 and v<18) or (v>11 and u>1 and v<20)):
                        density=0.
                    if rng.random()<density and not (u<0 and abs(u-v)<3.7):
                        plots.append(dict(defId='pine_tree' if v>16 and rng.random()<.6 else 'oak_tree',
                                          tileX=x,tileY=z,ownerId=-1))
            terrain.append(ground)
            levels.append(h)
    assert len(terrain)==len(levels)==N*N
    m=scene['map']
    m.update(id='hearthford_oaths',name='圣盾 · 风磨渡',terrain=terrain,width=N,height=N,
             elevation=levels,placements=plots,bridges=[])
    # Only parked traders on the far edge. Auto-starting units on a fully
    # revealed map would put an enemy scout in view and cue tension music.
    m['playerStarts']=[]
    for seat,t in zip(scene['players'],(9,83,16)):
        plots.append(dict(defId='trade_cart',ownerId=seat['playerId'],tileX=t,tileY=t))
    scene['startingAge']='dark'
    (OUT/'oaths.json').write_text(json.dumps(scene,ensure_ascii=False),encoding='utf8')


class Page:
    def __init__(self,stage,pivots):
        self.items=[]
        self.mounts=pivots
        self.stage=stage
        self.rank=len(stage.split('-')[0]) if not stage.startswith('IV') else 4
        self.elm=stage.endswith('Elm')

    def add(self,name,u,v,z=0,yaw=0,scale=1,role='',motion=(0,0,0),team=6):
        sx,sy,sz=(scale,)*3 if isinstance(scale,(int,float)) else scale
        if name in self.mounts:
            px,py,pz,_=self.mounts[name]
            a,b=turn(px*sx,py*sy,yaw)
            u,v,z=u+a,v+b,z+pz*sz
            path='patina/assets/models/'+name+'.glb'
        elif name.startswith('@'):
            path='@v2_'+name[1:]
        elif name.startswith('prop_'):
            path='models/props/'+name+'.glb'
        else:
            # Existing card-reduced oak is enough for the small courtyard trees.
            if name.startswith('oak_tree') and sx<1.45:
                name+='_lod1'
            path='models/v2/v2_'+name+'.glb'
        if not path.startswith('@') and not (SITE.parent/path).is_file():
            raise FileNotFoundError(path)
        self.items.append([path,[round(n,5) for n in world(u,v,z)],[sx,sz,sy],
                           round(math.radians(45+yaw),6),role,motion,team])

    def structures(self):
        s,n=self.stage,self.rank
        if n<3:
            self.add('hall-'+s,-3.2,8.4,yaw=4,scale=1.16,role='yard' if n==1 else 'market')
        else:
            self.add('bell-court' if n==4 else 'bell-market',-1.95,8.41,0,4,1.,role='town_center')
        if n>=2:
            self.add('warehouse-'+s,0,0,yaw=SLOPE,scale=(1.,1.,1.164 if n>=3 else 1.))
        if n>=3:
            self.add('deck-'+s,0,0,2.6*1.164,SLOPE)
            self.add('court-'+s,11.74,6.67,0,-7,1.)
            self.add('way-cloister' if s=='IV-Elm' else 'way-west',0,0,scale=(1.,1.,1.164))
            self.add('way-infirmary' if s=='IV-Elm' else 'way-east',0,0,scale=(1.,1.,1.164))
            a,b=turn(0,-1.237,21)
            self.add('mill-house',6.15,10.31,0,21,.872)
            self.add('sails',6.15+a*.872,10.31+b*.872,2.32*.872,21,.872,
                     motion=(-1,-.426,-self.mounts['sails'][2]*.872))
        wood=n==1
        if wood:
            self.add('prop_bridge_wood',-10.4,-10.05,-.57,37,(4.1,2.18,1.72))
        else:
            self.add('bell-bridge',-10.36,-10.29,0,32)
            if n==2:
                self.add('fair-row',1.89,5.93,0,-13,.78)
        if n>=3:
            self.add('apothecary' if self.elm else 'stalls',9.52,-.06,0,11,.87)
            self.add('apothecary' if self.elm else 'oven-row',-5.46,5.67,0,25,.737)
        self.add('wharf-'+s,-3.78,-8.98,-.046)
        mill='mill-'+(s if n<=2 else 'III-Spur')
        self.add(mill,-9.68,-6.29,-.02,5,role='mill')
        self.hearth(-9.68,-6.29,5,1.,(-.962,.561,3.354) if not wood else (.846,.496,2.346))
        if not wood:
            a,b=turn(-.66,-1.16,5)
            self.add('wheel',-9.68+a,-6.29+b,.45,5,motion=(-1,.52,-self.mounts['wheel'][2]))

    def hearth(self,u,v,a,s,stack):
        x,y=turn(stack[0]*s,stack[1]*s,a)
        self.items.append(['~hearth',world(u+x,v+y,stack[2]*s-.02),[1]*3,0,'',[0]*3,0])

    def walk(self,actor,route,speed,offset,scale=.79,team=6):
        """Distance parametrized polylines. The bridge keeps its actual camber."""
        path=[world(*p) for p in route]
        length=sum(math.dist(a,b) for a,b in zip(path,path[1:]))
        motion=[round(n,5) for n in (length,speed,offset,*[v for p in path[1:] for v in p])]
        self.add(actor,*route[0],scale=scale,role='walk' if actor.startswith('@') else '',motion=motion,team=team)

    def town(self):
        n=self.rank
        # Inherited plots. A loft is built over the workshop, not on a
        # random empty site. Angled frontages leave a lane from the quay.
        low=[
            ('baker',-8.18,8.46,23,.914),('grower',1.77,11.48,-16,.87),
            ('inn',8.65,-1.45,-19,.954),('weaver',4.39,-4.75,11,.863),
            ('baker',1.17,-5.38,-17,.834),('weaver',11.86,-1.68,3,.907)]
        middle=[
            ('inn',-10.97,5.98,-6,.92),('weaver',-9.47,3.89,35,.953),
            ('grower',4.23,8.63,-17,.814),('potter',-4.68,-5.27,24,.889)]
        high=[
            ('weaver',-13.47,.54,15,.778),('baker',-7.63,4.05,24,.855),
            ('grower',-6.61,10.94,14,.811),('weaver',-1.89,11.36,15,.896),
            ('baker',4.08,11.86,-27,.854),('inn',-9.32,11.3,6,.91),
            ('house_west_europe_v3',4.22,6.24,-23,.942),
            ('lot-malt',2.97,-3.69,6,.82),('baker',7.07,-4.04,-21,.846),
            ('grower',-6.43,-5.62,28,.791),
            ('grower',9.24,-3.03,21,.805),('house_west_europe',-11.32,8.65,28,.916)]
        grand=[
            ('weaver',-12.66,3.76,19,.787),('inn',-4.17,12.18,-7,.841),
            ('baker',14.11,-1.26,-21,.958),('house_west_europe',-9.34,.92,4,.933),
            ('lot-flax',5.57,-2.91,26,.712),('weaver',-8.3,13.35,18,.83),
            ('grower',-11.72,11.21,14,.92),('house_west_europe_v3',-2.67,14.12,12,.883),
            ('house_west_europe_v2',.28,13.96,-21,.98)]
        rng=random.Random(492)
        for group in [low,middle,high,grand][:n]:
            for i,(kind,u,v,angle,scale) in enumerate(group):
                if self.stage=='IV-Elm' and u==-6.43:
                    continue
                if n==1 or (n==2 and kind not in ('baker','weaver')):
                    kind=('croft','thatcher','thatcher','croft','potter','thatcher')[i]
                self.add(kind,u,v,0,angle,scale,'yard',team=(6,0,5,1)[i%4])
                if kind=='baker' or (n==1 and u<0):
                    self.hearth(u,v,angle,scale,(.48,.18,3.075) if kind=='baker' else (.639,.289,2.11))
        trees=[(-12.5,-4.35),(-13,5.7),(-7.65,6.48),(5.87,-4.24),(15.4,1.2),(-12,11.2),(-6,13.6),
               (-10.64,2.48),(2,13),(4.14,11.65),(-.85,13.81),(-8.01,-3.34),(-2.76,-6.71),(15.94,10.5)]
        if n<3:
            trees.extend([(-5.99,9.26),(-4.5,11.6),(6.1,5.9),(-11.8,-.65)])
        if n==1:
            self.add('oak_tree_v3',-6.27,-.62,0,20,(1.77,1.74,1.44))
        for i,(u,v) in enumerate(trees):
            self.add('oak_tree'+['','_v2','_v3'][i%3],u,v,0,i*107,rng.uniform(.525,.792))

        # Porters' square, grazing banks, sheaves and washing yards.
        if n>=2:
            self.add('cartway',0,0)
            self.add('well',-2.35,5.91,0,13,.822)
        self.add('clothline',2.66,-6.59,0,12,.686)
        self.add('clothline',-8.69,2.51,0,32,.653)
        if n==1:
            self.add('clothline',10.31,-3.29,0,-16,.815)
        if n>=3:
            self.add('oven-row',-3.26,-3.61,0,17,.826)
            self.add('fish-row',-.608,-7.699,0,11,.776)
            self.add('fair-row',-6.83,6.53,0,29,.756)
            self.add('apothecary',-.54,6.98,0,-7,.913)
        for x,y,a,w in [(1.39,-9.25,-8,.83),(6.59,-9.,13,.69),(12.73,-7.876,12,.98),
                        (16.58,-7.018,21,.66),(-13.76,-3.54,55,.69),(-14.65,2.23,86,.88),
                        (-15.11,7.95,79,1.08),(-11.39,-8.18,31,.537),(-12.14,-12.2,18,.39),
                        (-4.07,-13.7,-6,.83),(2.64,-13.03,9,.673),(10.08,-12.94,-5,.86)]:
            self.add('shoal',x,y,-.458,a,(w,.863,1.228))
        for x,y,a,w in [(.69,-8.36,7,.64),(7.09,-8.09,12,.63),(13.05,-6.75,8,.72),
                        (-14.09,6.26,88,.828),(-12.85,-3.21,57,.639),
                        (1.79,-14.02,-6,1.22),(-5.06,-14.38,-14,1.13),
                        (13.84,-12.98,17,1.022),(8.46,-13.34,-1,.91),
                        (9.65,11.28,-27,.86),(5.92,6.21,-26,.613),(15.98,1.05,52,.826),
                        (-9.44,10.14,8,.873),(-4.01,13.47,14,.912)]:
            self.add('brake',x,y,-.062,a,(w,1.082,1.27))
        for x,y,a,w in [(-8.65,-15.04,15,1.028),(5.51,-14.9,17,.884),
                        (16.72,-12.99,32,1.31),(-14.7,11.97,81,1.06),(17.32,3.16,74,.98)]:
            self.add('oak_tree_v2',x,y,0,a,(w*1.34,w*1.29,w*.87))
        for x,y,a in [(12.12,-5.87,11),(13.25,-4.62,7),(14.08,-4.21,11),
                      (7.92,13.35,14),(11.34,13.87,15)]:
            self.add('stooks',x,y,0,a,.88)
        for x,y,a,w,h in [(11.91,-5.39,-29,1.039,.801),(16.03,-3.59,-35,.842,.793),
                          (6.38,13.77,-39,.91,.64),(10,15.07,-39,1.1,.9),
                          (14.37,15.69,-39,1.1,1.25),(17.5,8.46,-24,.74,1.473)]:
            self.add('rye',x,y,0,a,(w,h,.9))
        if n<3:
            self.add('rye',14.06,2.29,0,-28,(1.27,.961,1.04))
            self.add('thatcher',12.96,9.68,0,28,.94,'house')
        self.add('herbs' if self.elm or n>2 else 'rye',7.59,-6.19,0,-24,(.642,.571,.76))
        if self.elm:
            self.add('herbs',4.29,-7.098,0,-8,(.596,.522,1.12))
        for x,y,a,w in [(-1.73,10.51,-15,1.),(12,-2.91,11,.72),(9.93,-7.49,18,.611),
                         (6.32,-7.81,4,.76),(-7.47,3.15,17,.76),(-8.47,6.08,26,.77),
                         (.68,-8.24,9,.57),(4.14,11.08,41,.56),(3.46,-7.45,2,.61),
                         (5.81,3.93,-29,.55),(15.39,-.61,54,.46),(-12.98,8.23,86,.88)]:
            self.add('hedge',x,y,0,a,(w,1,1.13))
        if n<3:
            for x,y,a in [(7,8.4,33),(10.03,4.3,9),(-5.4,-2.73,22),(4.4,2.95,-15)]:
                self.add('hedge',x,y,0,a,.92)

        for x,y,a in [(1.48,-8.22,5),(6.32,-7.93,7),(11.47,-7.15,16),(16.05,-6.21,3),
                      (-13.38,3.64,83),(-13.52,-.81,96),(-11.47,-4.44,51),
                      (-10.86,9.27,47),(-6.9,10.19,-11),(4.11,8.,25),
                      (-10.93,-14.55,-11),(-.54,-14.77,-2),(13.16,-13.42,18)]:
            self.add('meadow',x,y,0,a,(1.,1.17,1.47))
        if n<3:
            for x,y,a in [(-6.04,-1.73,13),(-7.31,.72,6),(-3.97,3.68,-17),
                          (7.3,4.24,21),(10.62,8.18,18),(3.1,-3.41,-19),(13.54,-.676,39)]:
                self.add('meadow',x,y,0,a,1.13)

    def cast(self):
        n=self.rank
        def unit(u,v,a=0,z=0,clip='idle',name='villager_west_europe',size=.77,motion=(0,0,0)):
            dye=(0,6,5,1,6,3)[int(abs(u*21+v*37))%6] if name.startswith('villager') else 0
            self.add('@'+name,u,v,z,a,size,clip,motion,dye)
        for x,y,a in [(-3.24,6.1,65),(-2.27,5.09,-40),(-1.57,6.5,-60),(-2.71,6.71,-15),
                       (-7.35,-7.3,47),(-6.68,-7.5,-31),(.068,-6.77,60),(3.53,-6.15,90)]:
            unit(x,y,a)
        worker='@villager_west_europe'
        self.walk(worker,[(-.91,1.38),(-1.18,3.53),(-1.65,5.36)],.586,.34,.83,5)
        self.walk(worker,[(-6.73,-7.96),(-4.66,-7.38),(-2.06,-5.55),(-.65,-3.56)],.613,.96,.82,1)
        if n>1:
            # A loaded punt turns in the wider reach beyond the millstream.
            self.walk('skiff',[(-1.61,-11.92,-.461),(1.6,-11.51,-.461),(5.78,-11.37,-.461),
                               (9.43,-10.53,-.461),(13.43,-9.99,-.461)],.577,.371,.97)
        if n>=3:
            self.walk('skiff',[(-15.96,-3.82,-.46),(-16.61,.52,-.46),(-17.21,4.17,-.46),
                              (-16.63,8.52,-.46),(-16.45,12.57,-.46)],.48,.71,.88)
        for x,y,a in [(2.85,-7.04,32),(5.61,-6.48,-25),(-7.11,-7.84,148)]:
            unit(x,y,a,0,'gather')
        unit(8.77,-5.24,15,0,'gather')
        for x,y in [(10,7),(12,8),(9,7.4),(10.5,6.3),(11,6.9)] if n<3 else [(12.71,11.14),(10.7,11.32)]:
            unit(x,y,67*x,0,'gather','sheep',1.)
        if n>1:
            for u,v,a in [(1.31,-2.7,-45),(1.941,-3.83,16),(-4.61,-3.68,170),(-2.22,-3.98,172),
                          (1.36,5.24,-50),(2.11,5.31,100),(-3.55,-8.4,32),(5.7,-2,167)]:
                unit(u,v,a)
            bridge=[]
            for i in range(25):
                t=i*.35-4.2
                u,v=turn(t,-.207,32)
                bridge.append((-10.36+u,-10.29+v,.024+.69*math.cos(t*math.pi/8.4)))
            self.walk(worker,bridge,.68,.237,.8,0)
            for t,a in [(-1.01,108),(-.39,65)]:
                x,y=turn(t,.181,32)
                unit(-10.36+x,-10.29+y,a,.024+.69*math.cos(t*math.pi/8.4))
            self.walk('@trade_cart_west_europe',[(-5.41,-7.22),(-2.14,-4.57),(-.72,-3.52),(.03,-2.16),
                        (.22,-1.12),(.02,.38),(-.34,1.93),(-.37,3.3),(.01,5.04)],.72,.58,.743)
        if n>=3:
            for u,v,a in [(4.4,5.8,110),(-3.4,-7.7,170),(2.87,-5.02,96),
                          (-10.8,2.55,22),(1,4.6,12),(9.33,-.76,166),(10.15,-.54,76),(-5.26,4.93,159)]:
                unit(u,v,a)
            for i,(x,y) in enumerate([(-4.14,6.83),(-4.65,6.1),(-.3,6.73),(2.65,6.64),(1.58,6.29),
                                       (-2.94,4.36),(3.14,4.77),
                                       (-2.95,-8.03),(1.83,-5.74)]):
                unit(x,y,(i*141)%360,0,'idle' if i%4 else 'gather')
            self.walk(worker,[(-3.31,-4.57),(-2.09,-3.83),(-1.13,-3.04),(-.73,-1.74)],.514,.736,.768,1)
            self.walk(worker,[(-1.34,-7.12),(-2.45,-6.39),(-3.27,-6.32),(-4.39,-6.73)],.568,.227,.797,0)
            self.walk(worker,[(-4.85,5.46),(-2.19,4.72),(-.73,5.57),(1.26,5.87),(2.66,5.11)],.636,.326,.807,0)
            self.walk(worker,[(1.27,-3.64),(.78,-2.28),(.66,-.92),(.69,1.28),(1.6,3.63),(2.48,5.5)],.59,.812,.843,6)
            self.walk(worker,[(1.19,-7.08),(3.37,-6.99),(4.8,-5.84),(6.07,-5.36),(8.48,-4.41)],.69,.598,.75,3)
            for x in [-6.95,-4.99,-3.03,-1.07]:
                u,v=turn(x,0,SLOPE)
                unit(u,v,90+SLOPE,2.6*1.164+.01,'walk','monk_west_europe' if self.elm else 'knight_west_europe',
                     .81,(7.94,.51 if self.elm else 1.017,.224))
            if self.elm:
                unit(10.17,6.77,58,.116,'idle','monk_west_europe')
                unit(11.82,4.89,163,.116,'idle','monk_west_europe')
            if not self.elm:
                self.walk(worker,[(10.39,5.33,.055),(11.29,4.82,.055),(12.96,5.17,.055)],.424,.61,.819,5)
                for u,v,a in [(10.82,5.75,-10),(12.12,6.71,88),(12.84,5.38,238)]:
                    unit(u,v,a,.05,'gather','wild_horse_chestnut',.89)


def assemble():
    pivots=json.loads((SITE/'assets/pivots.json').read_text())
    pages=[]
    for stage,title in TITLES.items():
        page=Page(stage,pivots)
        page.structures()
        page.town()
        page.cast()
        pages.append((title,page.items))
    (SITE/'town.json').write_text(json.dumps(pages,ensure_ascii=False),encoding='utf8')
    landscape()


if __name__=='__main__':
    subprocess.run(['node','tools/job-lock/cli.mjs','run','--name','ford-art','--',
        'pnpm','assets:validate','--public-dir',str(SITE)],cwd=ROOT,check=True)
    assemble()
