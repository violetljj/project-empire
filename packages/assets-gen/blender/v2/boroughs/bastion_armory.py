"""Pivoting rampart engine and its field kit. Yaw is measured from due south."""
from math import cos, sin, tau


def scorpion(k, x, y, z, turn, s=1.):
    """Twin torsion springs, bent stave, travelling claw and windlass, at rest."""
    a, b = cos(turn), sin(turn)

    def p(u, v, h):
        return x+s*(a*u-b*v), y+s*(b*u+a*v), z+s*h

    def beam(start, end, w, d, mat):
        k.beam(p(*start), p(*end), w*s, d*s, mat)

    for j in range(3):
        t = tau*j/3
        beam((.339*cos(t), .339*sin(t), .044), (0,0,.388), .113,.104,'oak')
    k.drum((x,y,z), .218*s, .136*s, .373*s, 8, 'tar')
    k.drum(p(0,0,.327), .237*s, .222*s, .094*s, 8, 'iron')
    k.drum(p(0,0,.412), .192*s, .151*s, .129*s, 8, 'cut')
    # The rail rises at the parapet. Clear the near merlon and the spanning cord.
    beam((0,-.664,.693), (0,.642,.451), .186,.145,'oak')
    beam((0,-.668,.765), (0,.591,.537), .049,.018,'shade')
    beam((-.362,-.40,.604), (.362,-.40,.604), .16,.09,'tar')
    beam((-.374,-.40,.872), (.374,-.40,.872), .16,.078,'cut')
    for hand in (-1,1):
        u = hand*.254
        k.drum(p(u,-.40,.617), .082*s, .074*s, .262*s, 7, 'linen')
        for h in (.553,.894):
            k.drum(p(u,-.40,h), .105*s, .092*s, .051*s, 8, 'iron')
        beam((hand*.212,-.40,.732), (hand*.72,-.206,.731), .088,.066,'cut')
        beam((hand*.716,-.209,.731), (hand*.808,-.093,.714), .057,.052,'oak')
        beam((hand*.809,-.094,.713), (0,.347,.609), .014,.014,'linen')
        beam((hand*.152,.411,.502), (hand*.152,.582,.65), .062,.068,'tar')
    beam((-.177,.436,.519), (.177,.436,.519), .076,.091,'oak')
    beam((-.245,.511,.63), (.245,.511,.63), .077,.072,'iron')
    beam((-.226,.453,.55), (-.226,.602,.756), .044,.035,'cut')
    beam((0,.354,.610), (0,-.757,.809), .027,.028,'reed')
    tip = p(0,-.917,.838)
    ring = [p(.048*cos(i*tau/4), -.733, .804+.048*sin(i*tau/4)) for i in range(4)]
    k.panel(ring[::-1], 'iron')
    for i in range(4):
        k.panel([ring[i-1], ring[i], tip], 'iron')


def rack(k, x, y, z, count=5):
    """An open stand; the spare bolts lean against a notched headrail."""
    w = count*.076+.046
    for s in (-1,1):
        k.box((x+s*w*.5,y,z+.211),(.054,.111,.427),'tar')
    k.box((x,y,z+.357), (w+.066,.072,.064),'cut')
    k.box((x,y-.059,z+.063), (w,.216,.123),'oak')
    for i in range(count):
        u = x+(i-(count-1)*.5)*.076
        h = z+.503+.107*sin(i*1.2)
        k.beam((u,y-.084,z+.09), (u,y-.049,h), .022,.022,'cut')
        k.drum((u,y-.049,h-.013), .033, 0., .099, 4, 'iron')


def shield(k, f, along, out, z, r, mat):
    """Planked buckler hanging from a nail in the outer stockade."""
    def ring(t, y):
        return [f(along+r*t*cos(a*tau/10), out+y, z+r*t*sin(a*tau/10)) for a in range(10)]
    low = ring(.955, 0.)
    for a,b,m in [(1.,.027,'tar'),(.84,.038,'cut'),(.33,.054,mat),(.219,.089,'iron')]:
        high = ring(a, b)
        k.join(low, high, m)
        low = high
    k.panel(low, 'gold')
