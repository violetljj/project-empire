"""Three playable starts using only ordinary MapDocument placements.
Run after reach.py and ford_bake.py -- all. No exhibit, road or prop data."""
import json
from reach import valley, H, OUT


def start(shape):
    match=valley()
    world=match['map']
    world['id']='hearthford_'+shape
    world['name']='风磨渡 · '+{'row':'沿街成市','court':'合院成坊','build':'自由营建'}[shape]
    match['startingAge']='castle'
    match['startingResourcesMode']='high'
    placements=world['placements']
    # Retain the landscape. Open space on both sides of the first hall.
    placements[:]=[p for p in placements if p['ownerId']==-1 and
                   (p['defId'] in ('oak_tree','pine_tree') and
                   (abs(p['tileX']-H)>14 or p['tileY']-H < -9 or p['tileY']-H > 12))]
    def put(name,u,v,angle=90,owner=0):
        placements.append(dict(defId=name,ownerId=owner,tileX=H+u,tileY=H+v,facingMilliDeg=angle*1000))
    for i in range(6):
        put('berry_bush',-12+i%3,7+i//3,90,-1)
    for name,x,z in [('gold_mine',-11,-7),('stone_mine',11,-6),('gold_mine',10,21)]:
        put(name,x,z,90,-1)
    if shape=='row':
        for x in (-9,-6,-2,2,6,10):
            put('granary',x,5)
        for x,z in [(-6,0),(7,-2)]:put('market',x,z)
        for x,z in [(-11,-1),(-9,-2),(-7,-4),(-4,-4),(-1,-5),(1,-5),(4,-5),(7,-6),
                    (10,-3),(12,0),(12,3),(-9,1),(-5,-7),(-3,-7),(5,-8),(0,-8)]:
            put('house',x,z)
        for x,z in [(-13,3),(-3,8),(9,8),(12,5)]:put('farm',x,z)
        put('mill',12,-3)
    elif shape=='court':
        for x,s in [(-5,0),(5,180)]:
            for z in (-6,-2,2,6):put('granary',x,z,s)
        put('market',0,6)
        put('market',-1,-6)
        for x in [-12,-9,8,11]:
            for z in [-4,-1,2,5]:put('house',x,z,0 if x<0 else 180)
        for x,z in [(-9,-8),(4,-9),(9,-9),(9,8)]:put('farm',x,z)
        put('mill',-13,-7)
    for x,z in [(-2,3),(2,3),(3,1),(-3,-1),(3,-1),(-3,2),(3,2),(2,-1)]:
        put('villager',x,z)
    for x,z in [(-13,3),(-14,5),(13,-5),(-11,10),(13,9),(-12,-9),(-7,-9),(8,-8)]:
        if shape=='build' or abs(x)>13:put('oak_tree',x,z,110,-1)
    if shape!='build':
        for x,z in [(-14,-1),(-10,-5),(-7,-6),(-4,1),(6,4),(9,1),(14,1),(-3,-9),(1,-10)]:
            if not any(abs(p['tileX']-H-x)<2 and abs(p['tileY']-H-z)<2 for p in placements):
                put('oak_tree',x,z,121,-1)
    return match


if __name__=='__main__':
    for name in ('build','row','court'):
        (OUT/('ward-'+name+'.json')).write_text(json.dumps(start(name),ensure_ascii=False),'utf8')
