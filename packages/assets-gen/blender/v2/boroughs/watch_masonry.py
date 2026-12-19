"""Foundations and access matched to each tower's wall construction."""
from watch_frontier import archway, beam, block, course, side


def threshold(k, r, frame):
    # Ground floor projects past the set-back wall. Keep the door face
    # beyond the batter down to the first step.
    k.door(0., -r-.066, .085, .222, .399)
    k.box((0.,-r-.096,.079),(.329,.142,.074),'sill')
    for s in (-1,1):
        k.box((s*.131,-r-.068,.278),(.047,.091,.421),frame)
    k.box((0.,-r-.073,.512),(.352,.126,.069),frame)


def spur(k, i, offset, r, base, h, stone):
    """Chamfered pier and a sloping capstone on the exposed shoulder."""
    def ring(w,d,z):
        return [side(i,offset+u*w,r+v*d,z) for u,v in
                [(-.5,1.),(.5,1.),(.5,-.27),(-.5,-.27)]]
    a = ring(.129,base,.034)
    b = ring(.107,base*.779,h*.82)
    c = ring(.106,.013,h)
    k.join(a,b,stone)
    k.join(b,c,'quarry')
    k.panel(c,'quarry')
    block(k,i,offset,r+base*.51,.136,.154,base+.04,.133,'sill')


def entrance(k, style, r, cut, top, frame):
    if style == 'steppe_nomad':
        # Stone heart bundled in radiating timber splints. The double
        # hoop ties them just below the firing deck.
        threshold(k,r,'tar')
        for i in range(4):
            for s in (-1,1):
                beam(k,i,(s*.242,.306,.118),(s*.176,.249,top+.051),.061,.069,'oak')
                block(k,i,s*.235,.31,.213,.079,.081,.063,'cut')
        for h in (.589,1.348,1.423):
            width = .331 if h < 1 else .312
            course(k,width,width,h,.043,'tar',cut)
        k.roof((0.,-.33,.522),.388,.228,.127,'felt','cut',hip=.073)
    elif style == 'east_asia':
        # Battered rampart and a portico with glazed tile shoulders.
        course(k,.438,.319,.068,.653,'stone',.093)
        course(k,.451,.451,.059,.112,'sill',.102)
        k.box((0.,-.407,.313),(.334,.067,.482),'oxblood')
        k.box((0.,-.442,.327),(.017,.025,.492),'tar')
        for s in (-1,1):
            k.box((s*.189,-.386,.323),(.078,.147,.506),'quarry')
            k.box((s*.189,-.384,.546),(.098,.161,.109),'oxblood')
            k.box((s*.094,-.447,.319),(.056,.026,.043),'gold')
        k.roof((0.,-.354,.582),.553,.223,.088,'jade','oxblood',hip=.093,sweep=.054)
        k.box((0.,-.451,.082),(.407,.085,.068),'quarry')
    elif style == 'nordic_viking':
        threshold(k,r,'oak')
        for i in range(4):
            for s in (-1,1):
                beam(k,i,(s*.247,.331,.24),(s*.239,.294,top+.033),.083,.074,'tar')
                if i:
                    beam(k,i,(s*.239,.316,.437),(0,.312,.833),.058,.061,'oak')
            block(k,i,0.,.321,1.21,.613,.077,.099,'tar')
        k.roof((0.,-r-.041,.558),.444,.261,.241,'reed','cut',axis='y')
        k.sheet([(-.204,-.444,.549),(.204,-.444,.549),(0,-.444,.792)],'tar')
    elif style == 'desert_oasis':
        archway(k, r+.033, 'fossil')
        for i in range(4):
            spur(k,i,.225,r,.121,1.248,'sand')
            spur(k,i,-.225,r,.121,1.248,'sand')
            block(k,i,0.,r+.021,1.207,.341,.031,.047,'turquoise')
            for x in (-.155,.155):
                block(k,i,x,r+.053,1.662,.042,.129,.043,'cut')
    elif style == 'west_europe':
        archway(k,r+.047,'chalk')
        for i in range(4):
            for s in (-1,1):
                spur(k,i,s*.225,r-.032,.117,1.132,'stone')
    elif style == 'byzantine_med':
        archway(k,r+.045,'brick')
        for h in (.509,.572,1.251,1.533):
            course(k,r+.015,r+.015,h,.037,'brick',cut)
        for i in (1,2,3):
            block(k,i,0.,r+.027,.428,.128,.046,.227,'brick')
            k.beam(side(i,-.068,r+.051,.434),side(i,.068,r+.051,.434),.036,.029,'chalk')
            block(k,i,0.,r+.052,.429,.036,.034,.182,'chalk')
    else:
        threshold(k,r,'iron')
        for i in range(4):
            for s in (-1,1):
                beam(k,i,(s*.252,.401,.194),(s*.248,.317,.681),.094,.102,'iron')
