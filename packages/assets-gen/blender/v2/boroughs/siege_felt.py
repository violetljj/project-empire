"""The moving siege train: felt and horsehair behind a slinging frame.

Two packs of tent cloth meet at the rain valley; all four corner guys
and the central winch can be unpinned when the column marches.
"""
from bastion_standards import standard
from siege_fittings import axle, carriage, coil, wheel
from steppe_nomad import _fly, _guy, _tug


def _shelter(k):
    # The centre points are shared by both webs, so no daylight at the valley.
    left=[(-1.248,-.096,1.585),(-.112,-.094,1.629),
          (-.136,1.241,1.401),(-1.132,1.217,1.37)]
    right=[left[1],(1.181,-.252,1.683),(1.234,1.188,1.494),left[2]]
    for x,y,z in left[:1]+left[2:]+right[1:3]:
        _guy(k,(x,y,z),.022,stake=abs(x)>.3)
    for roof,peak,edge in [(left,(-.694,.507,2.),1),(right,(.413,.517,2.102),3)]:
        _fly(k,peak,roof,inner=(edge,),simple=True)
        x,y,z=peak
        k.beam((x-.008,y,.024),(x,y,z),.089,.087,'oak')
    _tug(k,-.694,.507,2.037,.823)
    k.beam((-.546,.504,2.449),(-.539,.451,2.244),.026,.021,'reed')
    # A rope, not a mid-post, carries the front valley above the wheeled bed.
    k.beam((-.12,-.094,1.63),(-.118,-.094,1.457),.039,.051,'tar')
    for j in (0,2):
        for roof in (left,right):
            a,b=roof[j:j+2]
            k.beam((*a[:2],a[2]-.162),(*b[:2],b[2]-.162),.108,.095,'tar')
    # Lattice windbreaks filed back at the knees to leave room for the wheels.
    for i in range(8):
        u = -1.249+i*.299
        k.beam((u,1.221,.146),(u+.314,1.237,1.123),.046,.054,'cut')
        k.beam((u+.322,1.217,.146),(u,1.247,1.117),.054,.061,'oak')
    for z in (.192,1.099):
        k.box((-.022,1.227,z),(2.602,.105,.098),'tar')

    for x,y in [(-1.225,.24),(1.187,.286)]:
        k.box((x,y,.766),(.138,.13,1.481),'oak')
        k.box((x,y,.163),(.169,.17,.206),'tar')
        k.box((x,y+.062,1.317),(.117,.98,.094),'cut')
        k.beam((x,y,.144),(x-.035,y+.757,1.18),.064,.067,'cut')
    standard(k,'steppe_nomad',(-1.373,.274,1.294),.571,.766,(0.,-1.))
    standard(k,'steppe_nomad',(-.411,-.248,1.438),.429,.634)


def _winch(k):
    for u in (-1.197,-.551):
        k.box((u,-.698,.107),(.174,.991,.149),'tar')
        for s in (-1,1):
            k.beam((u,-.751+s*.351,.143),(u,-.771,.648),.091,.096,'oak')
        k.box((u,-.771,.619),(.181,.197,.147),'cut')
    axle(k,-.897,-.771,.637,.948,.049)
    coil(k,-.904,-.771,.637,.384,.155)
    wheel(k,-1.34,-.771,.636,.445,tyre='tar')
    for y in (-.294,-1.119):
        k.box((-.879,y,.075),(.914,.118,.092),'oak')


def _mangonel(k):
    x=.361
    z = carriage(k,x,-.364,1.006,.942,.254,wood='oak',tyre='tar')
    for s in (-1,1):
        for v in (-.937,.184):
            k.beam((x+s*.355,v,z-.069),(x+s*.206,-.363,1.139),.111,.119,'cut')
        k.box((x+s*.211,-.364,1.093),(.159,.178,.148),'tar')
        axle(k,x+s*.276,-.362,1.102,.097,.113,'gold')
        k.box((x+s*.281,.062,z+.084),(.137,.159,.227),'tar')
    axle(k,x,-.362,1.102,.718,.066,'tar')
    k.beam((x,.06,.547),(x,-1.229,2.436),.146,.148,'oak',True)
    for v in (-.111,-.557,-1.113):
        h=.547+(.06-v)*1.466
        k.beam((x,v+.029,h-.042),(x,v-.029,h+.042),.171,.179,'reed')
    axle(k,x,-1.203,2.396,.432,.055,'cut')
    # A slack rawhide pouch hangs from the two far ends; this is the service position.
    for s in (-1,1):
        for side in (-1,1):
            k.beam((x+s*.162,-1.203,2.396),(x+s*.176,-1.207+side*.119,1.693),
                   .026,.025,'linen')
        k.beam((x+s*.171,-1.337,1.691),(x+s*.171,-1.078,1.691),.036,.041,'reed')
    for i in range(6):
        a,b=i/3.-1.,(i+1)/3.-1.
        def pouch(t,d):
            return (x+t*.182,-1.207+d*.118,1.521+.172*t*t)
        k.sheet([pouch(a,-1),pouch(b,-1),pouch(b,1),pouch(a,1)],'loam')
        for s in (-1,1):
            k.sheet([pouch(a,s),pouch(b,s),(*pouch(b,s)[:2],1.716),(*pouch(a,s)[:2],1.716)],
                    'madder' if i in (0,5) else 'oak')
    for s in (-1,1):
        k.beam((x+s*.051,.043,.591),(x+s*.287,-.823,z+.077),.031,.032,'reed')
        for t in (0,1):
            k.drum((x+s*.179,-.419+t*.249,z-.015),.099,.11,.136,7,'stone')
            k.dome((x+s*.179,-.419+t*.249,z+.114),.11,.088,7,'chalk',2)
    k.box((x,-.819,z+.067),(.701,.113,.149),'cut')


def build(k):
    _shelter(k)
    _mangonel(k)
    _winch(k)
    k.crate(.815,.825,.028,.425,.489,.344)
    k.crate(-.443,.883,.028,.413,.392,.313)
    # A spare pair of axle blanks, secured for travel.
    for s in (-1,1):
        k.box((1.151,-.809+s*.303,.094),(.299,.081,.132),'tar')
        k.box((1.151+s*.071,-.821,.218),(.122,.884,.139),'cut')
        k.box((1.151,-.824+s*.313,.284),(.306,.047,.044),'reed')
