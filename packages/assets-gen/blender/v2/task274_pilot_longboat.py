"""An open, shallow Nordic raid boat with clinker strakes and a sewn square sail."""
from math import pi, sin

from mesh import mesh, plain
from task264_galleon import DECK, IRON, OAK, bar, board, canvas, spar
from task264_west_fleet import helm, planked_body
from task271_fleet_forms import sweeps
from task274_pilot_buildings import shield


def prow():
    oak=plain("Pitch dark carving",(.082,.057,.035),.68)
    edge=plain("Carved ochre eye and jaw",(.49,.253,.076),.65)
    # Cut the open jaw in side profile. The tapered extrusion is carved
    # wood, with a negative space at the mouth rather than a painted slash.
    sides=[(-1.11,.30),(-1.25,.38),(-1.36,.60),(-1.36,.83),(-1.41,1.02),
           (-1.45,1.14),(-1.53,1.25),(-1.58,1.075),(-1.76,1.055),(-1.86,.971),
           (-1.85,.894),(-1.68,.910),(-1.75,.855),(-1.86,.827),(-1.79,.754),
           (-1.59,.794),(-1.49,.735),(-1.47,.53),(-1.38,.39),(-1.20,.28)]
    verts=[(sign*(.048+.016*(z<.73)),y,z) for sign in (-1,1) for y,z in sides]
    n=len(sides)
    faces=[tuple(range(n)),tuple(range(n,2*n))[::-1]]
    faces.extend((i,n+i,n+(i+1)%n,(i+1)%n) for i in range(n))
    mesh("Open jaw dragon on curled oak stem",verts,faces,oak)
    for s in (-1,1):
        mesh("Ochre eye and notch",[(s*.050,y,z) for y,z in
             ((-1.67,.974),(-1.59,1.012),(-1.545,.963),(-1.59,.936))],
             [tuple(range(4))[::s]],edge)
        bar("Incised warm stem edge",(s*.065,-1.34,.479),(s*.054,-1.50,.831),.023,.019,edge)


def square_sail():
    y=.095
    spar("Single stout lifting mast",(0,y,.16),(0,y,1.36),.036,.020,DECK,8)
    board("Oak mast step",(0,y,.186),(.19,.257,.101),OAK)
    rows=[]
    for j in range(8):
        v=j/7
        points=[]
        for i in range(11):
            u=i/10
            xx=(u-.5)*(1.63-.13*v)
            billow=sin(pi*u)*sin(pi*v)
            points.append((xx,y+.28*xx-.217*billow,.55+.75*v+.086*(1-v)*(u-.5)**2))
        rows.append(points)
    sail=canvas("Sewn wool square sail, dyed wide gores",
                rows,[i in (1,2,4,5,7,8,9) for j in range(7) for i in range(10)])
    yard=spar("Tapered sail yard",(-.79,y-.223,1.318),(.79,y+.223,1.318),.025,.014,DECK,8)
    brace=spar("Low rolled sail line",rows[0][0],rows[0][-1],.010,.009,DECK,6)
    for side in (-1,1):
        spar("Tarred mast stay",(.26*side,y+.54,.22),(0,y,1.294),.007,.006,DECK,5)
    return ("Sail",(0,y,1.30),[sail,yard,brace])


def longboat():
    stations=[(-1.28,.045,.445),(-1.08,.191,.302),(-.76,.350,.225),
              (-.37,.437,.191),(.10,.465,.182),(.55,.425,.196),
              (.95,.289,.268),(1.23,.053,.408),(1.38,.024,.515)]
    planked_body(stations,.120)
    prow()
    from mesh import tube
    tube("High scarfed rising stern",( (0,1.21,.367),(0,1.35,.532),(0,1.45,.713),
                                      (0,1.43,.930),(0,1.35,1.002)),.046,DECK,sides=9)
    for side in (-1,1):
        for i in range(4):
            yy=-.627+.361*i
            shield(side*(.405+.01*sin(3*i)),yy,.245,.164,side*pi/2,DECK,IRON)
    for j in range(5):
        y=-.60+.31*j
        board("Thin thwart across open hull",(0,y,.174),(.68,.104,.032),DECK)
    bar("Treenailed inside keelson",(0,-.90,.106),(0,.99,.106),.064,.051,OAK)
    return [square_sail(),helm(1.08,.36),*sweeps(4,-.61,.70,.445)]
