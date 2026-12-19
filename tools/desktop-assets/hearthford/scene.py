"""Hearthford — a playable, noncompetitive Aegis vignette for the desktop client."""
from pathlib import Path
import random, json, math
OUT=Path(__file__).resolve().parents[3]/'dist/hearthford'
OUT.mkdir(exist_ok=True,parents=True)
N=64
H=25
rng=random.Random(1207)
def seat(i,name,civ):
    return dict(playerId=i,name=name,civId=civ,team=i+1,colorIndex=i,isAI=False)
def start(i,t):
    return dict(playerIndex=i,tileX=t,tileY=t)
def place(kind,x,y,owner=0,facing=0):
    plots.append(dict(defId=kind,ownerId=owner,tileX=H+x,tileY=H+y,facingMilliDeg=facing*1000))
def grove(x,y,r,n):
    for i in range(n):
        u,v=round(rng.gauss(x,r)),round(rng.gauss(y,r))
        if (u,v) in used or abs(u)>21 or abs(v)>21 or near(u)<=v<=near(u)+6: continue
        used.add((u,v))
        place(rng.choice(['oak_tree','oak_tree','pine_tree']),u,v,-1,rng.randrange(360))
def near(x):
    return 10+round(1.5*math.sin((x-3)*.32)) if x<1 else 10 if x<=6 else 10-round(0.63*(x-6)+.9*math.sin((x-6)*.45))
def ground(x,y):
    d=y-near(x)
    if 1<=d<=5: return ('shallow_water' if d in (1,5) else 'deep_water',0)
    if d in (0,6) and not 1<=x<=5: return ('sand' if rng.random()<.71 else 'grass',1)
    if (x==3 and -2<=y<=19) or (y==4 and -9<=x<=11): return ('dirt',1)
    return ('meadow' if math.cos(x*.63)+math.sin(y*.45)+rng.random()>.9 else 'grass',1)
plots=[]
used=set()
land=[ground(i%N-H,i//N-H) for i in range(N*N)]
for k,x,y in [
    ('market',-6,2),('mill',-3,7),('granary',0,7),
    ('house',-6,-2),('house',-9,1),('house',-10,4),('house',-5,-6),
    ('house',5,1),('house',9,1),('house',9,-3),('house',5,-4),
    ('house',-2,-8),('house',-7,-4),('house',1,-8),('stable',7,-8),
    ('lumber_camp',-11,-3),('watch_tower',-9,-6),
    ('farm',5,6),('farm',8,4),('farm',11,2),('farm',13,-1),
    ('farm',-7,6),('farm',-11,8),
    ('market',2,19),('house',6,18),('house',8,16),('watch_tower',0,17),
]:
    place(k,x,y,2 if k=='house' and (x<0 or y<0 or y>12) else 0,90 if k in ['mill','market'] else 0)
for k,x,y in [('oak_tree',-7,0),
              ('oak_tree',12,0),('oak_tree',-8,6),('oak_tree',-3,-5),
              ('pine_tree',-10,-1),('pine_tree',4,-7),('berry_bush',-7,4),('berry_bush',0,9),
              ('berry_bush',4,9),('berry_bush',8,3),('berry_bush',-10,5)]:
    place(k,x,y,-1)
for x,y,r,n in [(-15,-7,2.5,95),(-9,-11,2,65),(-1,-13,2.3,62),(9,-12,2,72),(15,-6,2.4,60),
                (-15,3,1.8,36),(-12,19,2.2,80),(-6,19,1.5,23),(15,13,2,49),(22,3,2.6,55)]:
    grove(x,y,r,n)
for x,y in [(-2,5),(-4,5),(-6,5),(2,6),(5,4),(7,4),(4,7),(1,6),(-3,4),(-8,3),(4,2),(8,3)]:
    place('villager',x,y)
for x,y in [(3,9),(3,8),(3,7),(3,6)]:place('knight',x,y,0,90)
for x,y in [(-8,-2),(-8,-3),(-7,-2)]:place('sheep',x,y,-1)
bridge=dict(id='ford',style='stone',startTileX=H+3,startTileY=H+10,endTileX=H+3,endTileY=H+16,widthTiles=3,deckHeightOffset=.2)
doc=dict(formatVersion=1,id='hearthford',name='圣盾 · 风磨渡',templateId='blackwood_pass',seed=1207,width=N,height=N,
    elevation=[h for _,h in land],terrain=[t for t,_ in land],playerStarts=[start(0,H),start(1,54),start(2,10)],placements=plots,bridges=[bridge],triggers=[])
scene=dict(seed=1207,map=doc,players=[seat(0,'风磨渡','aegis_kingdom'),seat(1,'林外','steppe_khanate'),dict(seat(2,'石桥行会','aegis_kingdom'),team=1,colorIndex=6)],ruleset='desktop_v1',
           startingAge='castle',revealMode='visible',startingResourcesMode='high',seasonsEnabled=False)
(OUT/'ford.json').write_text(json.dumps(scene,ensure_ascii=False),encoding='utf8')

# A fully revealed map shows distant hostile units and calls up the tension score.
# Keep the overview as it was, but use normal scouting for the two listening scenes.
patrol = dict(scene, revealMode='normal')
(OUT/'patrol.json').write_text(json.dumps(patrol, ensure_ascii=False), encoding='utf8')
east = dict(patrol, players=[dict(scene['players'][0], civId='xuanyao_dynasty'), *scene['players'][1:]],
            map=dict(doc, name='玄曜 · 清晨开市'))
(OUT/'east.json').write_text(json.dumps(east, ensure_ascii=False), encoding='utf8')
