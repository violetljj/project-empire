"""Ironforge: the glaziers' high north lights and a half-leaded copper lantern."""
from math import cos, sin, pi, tau

from bastion_standards import standard
from guild_bench import bench, dividers, slats
from siege_fittings import turn


def _clerestory(k):
    # Glazed strip under a folded cap. The patinated slope turns down towards
    # the street, separate from the brick wall and dark window reveals.
    for s in (-1,1):
        u=s*1.245
        k.extrude([(u-.037,v,z) for v,z in
                   ((-.116,1.368),(1.309,1.368),(.914,2.304),(.486,2.229))],
                  (.074,0.,0.),'oak')
        k.box((u,.566,1.429),(.172,1.732,.112),'tar')
        k.beam((u,.112,1.519),(u,.684,2.202),.088,.136,'cut')
        k.beam((u,1.243,1.429),(u,.604,2.169),.097,.136,'iron')
    for x in (-1.401,1.401):
        k.box((x,.596,1.491),(.068,1.699,.11),'iron')
    # Two pitches interrupted by a vertical, leaded daylight slot.
    for v,w,a,b,m in [(-.26,.507,1.455,1.902,'copper'),
                      (.411,.879,2.256,2.316,'smoke'),(.864,1.427,2.307,1.472,'copper')]:
        k.extrude([(-1.407,v,a),(1.407,v,a),(1.407,w,b),(-1.407,w,b)],
                  (0.,0.,.049),m)
        for j in range(11):
            u=-1.359+j*.272
            seam=.038 if m=='copper' else .046
            k.beam((u,v,a+.051),(u,w,b+.051),seam,.058,'sill' if m=='copper' else 'iron')
        k.box((0.,v,a+.007),(2.876,.061,.087),'iron')
    k.box((0.,.451,2.063),(2.711,.117,.371),'tar')
    for j in range(10):
        u=-1.18+j*.262
        k.box((u,.382,2.066),(.229,.043,.233),'smoke' if j%4 else 'amber')
        k.box((u,.348,2.154),(.212,.031,.043),'chalk')
    for v,z in ((.384,1.954),(.367,2.206)):
        k.box((0.,v,z),(2.78,.079,.06),'iron')


def _hall(k):
    k.box((0.,.627,.201),(2.576,1.31,.361),'stone')
    k.box((0.,.627,.346),(2.657,1.372,.073),'sill')
    k.box((0.,1.198,.91),(2.533,.145,1.067),'brick')
    for s in (-1,1):
        u=s*1.196
        k.box((u,.643,.915),(.143,1.212,1.071),'brick')
        for v in (.037,1.203):
            k.box((u,v,.885),(.158,.17,1.243),'iron')
            k.box((u,v,1.263),(.188,.189,.064),'gold')
        k.box((u+s*.071,.614,.946),(.069,.813,.63),'iron')
        for i in range(4):
            for j in range(3):
                k.box((u+s*.108,.341+i*.186,.768+.186*j),
                      (.04,.163,.151),'amber' if (i+j)%3 else 'smoke')
        k.box((u+s*.11,.614,.631),(.135,.905,.069),'cut')
        start=len(k.verts)
        slats(k,0.,0.,.544,.647,.092,.544)
        turn(k,start,s*.62,1.262,pi)
        k.beam((u,.043,1.065),(u-s*.289,.043,1.469),.095,.089,'cut')
    k.box((0.,.022,1.386),(2.712,.164,.168),'oak')
    k.box((-.026,.064,.924),(.102,.13,1.186),'tar')
    k.door(.018,1.114,.355,.559,.89)
    k.box((0.,.01,.254),(1.284,.481,.252),'quarry')
    k.box((0.,-.16,.112),(1.329,.356,.164),'sill')
    _clerestory(k)
    standard(k,'ironforge_guild',(-1.416,.431,1.423),.452,.674,(0.,-1.))
    standard(k,'ironforge_guild',(.079,-.159,1.374),.492,.705)
    dividers(k,-.626,-.093,1.377,.541)


def _lantern(k,x,y,z):
    # The temporary jig holds one panel up to the light. Empty cells alternate
    # with a fully leaded face; the separate copper skeleton also works in silhouette.
    def p(i,r,h):
        a=(i+.5)*tau/8
        return x+r*cos(a),y+r*sin(a),z+h
    for r,t,h,a,m in ((.402,.439,.098,0.,'iron'),(.438,.447,.076,.089,'gold'),
                      (.467,.473,.067,.913,'gold'),(.475,.411,.052,.971,'iron')):
        k.drum((x,y,z+a),r,t,h,8,m)
    for i in range(8):
        k.beam(p(i,.395,.14),p(i,.435,.951),.046,.053,'iron')
        k.beam(p(i,.449,.984),p(i,.25,1.218),.034,.046,'copper')
        k.beam(p(i,.25,1.218),p(i,.071,1.303),.037,.041,'gold')
        if i in (0,4):
            continue
        lo,hi=.167,.942
        corners=(p(i,.39,lo),p(i+1,.39,lo),p(i+1,.422,hi),p(i,.422,hi))
        mids=[tuple((a+b)*.5 for a,b in zip(corners[j-1],corners[j])) for j in range(4)]
        for j in range(4):
            k.sheet([mids[j],corners[j],mids[(j+1)%4]],'copper' if i%3 else 'smoke')
            k.beam(mids[j],mids[(j+1)%4],.022,.024,'iron')
        k.sheet(mids,'amber' if i%2 else 'honey')
    k.drum((x,y,z+1.275),.127,.084,.084,8,'iron')
    k.drum((x,y,z+1.353),.061,.051,.101,7,'gold')


def leaded_glass(k):
    _hall(k)
    z=bench(k,.437,-.799,1.276,.827,.509,tool=False)
    _lantern(k,.399,-.799,z-.001)
    k.beam((.928,-1.036,z+.029),(.903,-.639,z+.028),.044,.043,'iron')
    k.beam((.928,-1.042,z+.037),(.923,-.913,z+.032),.064,.067,'cut')
    k.beam((.904,-.671,z+.041),(.871,-.563,z+.111),.049,.046,'copper')
    # Stacked panes and offcuts on the smaller cutting bench.
    a=bench(k,-.844,-.717,.693,.468,.482,tool=False)
    for s in (-1,1):
        k.box((-.878+s*.193,-.711,a+.319),(.039,.226,.671),'oak')
    for i in range(4):
        v=-.851+i*.091
        k.box((-.878,v,a+.267+i*.058),(.347,.049,.562+i*.093),
              ('turquoise','spice','linen','smoke')[i])
    k.box((-.878,-.873,a+.182),(.496,.084,.077),'cut')
    for s in (-1,1):
        k.beam((-.877+s*.163,-.883,a+.216),(-.882,-.883,a+.547),.026,.029,'iron')
    k.box((-.859,-1.127,.119),(.537,.261,.189),'oak')
    for j in range(4):
        k.box((-.909,-1.119,.229+j*.039),(.409-j*.042,.214-j*.011,.041),
              'smoke' if j%2 else 'copper')
