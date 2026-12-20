"""Low field stakes. +X is the spine, -Y is the nominal field side.

This is a *passable* 1x1 trap with a radial effect on mounts, not a wall.
Present a fork to either approach, moderate the height under a rider and
leave open air between the legs. Team dye belongs on the bindings.
"""
from math import sin
from typing import NamedTuple

from stake_earth import scars
from stake_stock import fastening, pole, spike


class Pattern(NamedTuple):
    stations: tuple
    height: float
    spread: float
    radius: float
    wood: tuple
    spine: str
    head: str
    trim: str
    pin: str = 'cut'
    lash: bool = False
    blade: float = 0.


PATTERNS = {
    # Paired cleft oak, on a single dogged crosspiece.
    'west_europe': Pattern((-.302,.009,.308),.682,.276,.057,('oak','tar','oak'),
                           'oak','cut','iron'),
    # Light enough to carry with a moving camp: a bound double pole.
    'steppe_nomad': Pattern((-.31,-.028,.287),.641,.306,.049,('oak','cut','oak'),
                            'tar','cut','reed',lash=True),
    # Narrower, iron-tipped points fitted to a red lacquer through-rail.
    'east_asia': Pattern((-.347,-.114,.121,.35),.676,.233,.041,('oak','tar','oak'),
                         'oxblood','iron','iron','gold',blade=1.04),
    'desert_oasis': Pattern((-.308,.018,.28),.647,.277,.052,('cut','oak','cut'),
                            'oak','cut','linen',lash=True),
    # Split pine left heavy at the throat and bedded in broad tarred shoes.
    'nordic_viking': Pattern((-.295,.027,.31),.718,.269,.064,('tar','oak','tar'),
                             'tar','cut','iron','copper'),
    'meso_sun': Pattern((-.32,-.013,.327),.626,.267,.055,('oak','oxblood','oak'),
                        'oxblood','obsidian','reed',lash=True,blade=1.36),
    # The two end tripods are each stayed by one outward-thrusting lance.
    'byzantine_med': Pattern((-.231,.239),.649,.298,.058,('oak','tar','oak'),
                             'oxblood','cut','iron','gold'),
    'ironforge_guild': Pattern((-.304,-.007,.31),.623,.32,.054,('tar','oak','tar'),
                               'iron','iron','iron','gold',blade=1.31),
}


def build(k, style, role):
    if role!='field_stakes':
        raise ValueError(role)
    stock=PATTERNS[style]
    height, r=stock.height,stock.radius
    z=height*.445+.028
    feet=[]
    for i,x in enumerate(stock.stations):
        for s in (-1,1):
            seed=i*2+(1 if s>0 else 0)
            # Offset paired timbers across the grain, so both bodies can
            # be mortised into the spindle instead of piercing each other.
            u=x+s*r*.9
            toe=stock.spread+.012*sin(3.*i+s*2.8)
            lean=.018*sin(seed*4.3+1.3)
            high=height+.034*sin(i*4.7+s*1.2)
            if style=='steppe_nomad':
                high+=.069 if i==1 else -.027
            elif style=='desert_oasis':
                # A fan of split palm with the outer points raked outward.
                lean=lean*.28+x*.183
                high+=.057 if i==1 else -.022
            elif style=='nordic_viking':
                # Tall near-vertical centre, the outer pairs low and wide.
                toe+=-.092 if i==1 else .052
                high+=.065 if i==1 else -.054
            ratio=(high-z)/(z-.052)
            toe=min(toe,.441/ratio)
            heel=(u-lean,-s*toe,.052)
            end=(u+lean*ratio,s*toe*ratio,high)
            feet.append(heel)
            band='team' if (s<0)==(i%2==0) else stock.trim
            spike(k,heel,end,r,seed,stock,band)
        fastening(k,x,z,stock)

    if style=='steppe_nomad':
        for s in (-1,1):
            pole(k,(-.467,s*.042,z-.009),(.467,s*.042,z-.009),.038,'tar','oak',6)
    else:
        pole(k,(-.479,0.,z),(.479,0.,z),.064,stock.spine,stock.trim)
    if style=='byzantine_med':
        for s in (-1,1):
            p=(.024*s,-.077*s,.052)
            feet.append(p)
            spike(k,p,(.466*s,.069*s,.606),.048,4+s,stock,'wine')
    elif style=='ironforge_guild':
        # Prevent the heavy steel bar rolling forward. Each end bears
        # against both central feet through a splayed iron stay.
        for s in (-1,1):
            for x in stock.stations[::2]:
                k.beam((x,0.,z-.022),(-.05*s,.208*s,.13),.034,.042,'iron',bevel=True)
    scars(k,feet,style=='desert_oasis')
