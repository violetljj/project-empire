"""L-shaped cottages: an inhabited lane facade on the far side, too."""
from random import Random
from ford_botany import crown
from ford_homes_parts import jetty, pots
from aegis_dyers_craft import window


def rear(k,kind):
    workshop=kind in ('malt','flax')
    deep=kind in ('malt','potter')
    s=1 if deep else -1
    x=s*(.358 if workshop else .434)
    back=.81 if workshop else .699
    side=.842 if workshop else .942
    y=back+(.068 if workshop else .211)
    top=1.793 if deep else 1.355
    w=.786 if workshop else .902
    span=.726 if workshop else 1.051
    face=y+span*.5
    # The return is a jettied drying loft over an open wood store or a
    # glazed oriel. The roof intersects the main roof behind its peak.
    jetty(k,x,y,w,span,.593 if deep else .544,1.122 if deep else .877,top,
          'plaster' if deep else 'lime','slate' if kind=='potter' else
          'moss_tile' if deep else 'umber_tile',wing=.084,bow=.065)
    for u in (-1,1):
        a=x+u*(w*.5-.068)
        k.box((a,face-.091,.303),(.091,.104,.606),'oak')
        k.box((a,face-.091,.064),(.145,.164,.128),'stone')
        k.beam((a,face-.088,.261),(a-.163*u,face-.043,.539),.052,.062,'cut')
        window(k,x+u*w*.5,face-.226,.807 if deep else .711,.219,.211,
               True if u>0 else 'left')
    window(k,x,face+.011,.871 if deep else .719,.32,.307 if deep else .197,'back',True)
    if deep:
        window(k,x,face+.012,1.311,.194,.176,'back')
    for j in range(4):
        k.box((x+.013*(j%2),face-.218,.072+.093*j),(.461,.278,.079),'cut' if j%2 else 'oak')
    # The other half of the back has a lattice shaded by the vine.
    a=-.477*s
    window(k,a,back,.508,.331,.352,'back',True)
    for u in (-1,1):
        t=a+u*.317
        k.box((t,back+.312,.441),(.052,.056,.882),'oak')
        k.beam((t,back+.313,.784),(t,back-.025,.933),.06,.046,'cut')
        k.box((u*side,back-.067,.387),(.094,.098,.774),'oak')
    for j in range(4):
        k.box((a,back+j*.105,.924-.036*j),(.782,.047,.042),'cut')
    rng=Random(121 if deep else 78)
    for j in range(16):
        crown(k,rng,(a+rng.uniform(-.351,.359),back+rng.uniform(.111,.356),
              .84+rng.uniform(-.083,.081)-.13*max(0,j-12)),.157,.182,4 if j%3 else 6)
    pots(k,side+.037,-.193,.357,.479,6,True)
    if workshop:
        for u in (-1,1):
            k.beam((u*side,-.521,.197),(u*side,-.088,.681),.072,.064,'cut')
            window(k,u*(.707 if deep else .847),-.181,.976,.216,.246,
                   True if u>0 else 'left')
    else:
        window(k,.955,-.189,.613,.331,.393,True,True)
