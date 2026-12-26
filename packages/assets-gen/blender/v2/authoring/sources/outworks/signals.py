"""Two signals: carved hip rafters carry a siege drum; clinker ribs cradle a coast fire."""
from math import pi, sin, cos, tau
from beacon_jade_ceramic import hall_tiles
from joinery import BOTH, shift


def bracket(k,x,y,z,s):
    for i in range(3):
        out=.068*i
        w=.192+.052*i
        k.box((x,y+s*out,z+.04*i),(w,.065,.046),'oxblood')
        k.box((x,y+s*(out+.026),z+.042*i+.023),(.047,.198,.037),'cut')
        for sign in BOTH:
            k.box((x+sign*(w/2-.008),y+s*out,z+.04*i+.027),(.051,.075,.037),'gold')


def drum_skin(k):
    # Two stretched hides on a lacquered barrel with staggered bronze tacks.
    x,y,z=0.,.018,1.35
    k.lathe((x,y-.241,z),(x,y+.241,z),[(0,.181),(.013,.213),(.052,.223),
            (.125,.218),(.35,.245),(.65,.245),(.875,.218),(.948,.223),(.987,.213),(1,.181)],
            ['linen','bronze','madder','oxblood','madder','oxblood','madder','bronze','linen'],36)
    for s in BOTH:
        for i in range(24):
            a=i*tau/24
            u,v=.194*cos(a),.194*sin(a)
            k.rod((u,y+s*.231,z+v),(u,y+s*.251,z+v),.008,'gold',6,.006)
            k.rod((.223*cos(a),y+s*.121,z+.223*sin(a)),
                  (.246*cos(a),y,z+.246*sin(a)),.006,'gold',5)
        k.loop(0,y+s*.243,z,.163,.163,.005,'honey',n=36)
        k.rod((0,y+s*.242,z),(0,y+s*.244,z),.049,'bronze',24)
        k.rod((0,y+s*.244,z),(0,y+s*.248,z),.036,'oxblood',24)
        k.beam((.1*s,-.263,1.086),(.244*s,-.263,1.345),.038,.041,'oak',True)
        k.beam((.106*s,.275,1.086),(.254*s,.275,1.344),.038,.041,'oak',True)
        k.rod((.225*s,-.282,1.317),(.225*s,.295,1.317),.019,'gold')
        k.rod((.355*s,-.314,1.087),(.109*s,-.305,1.249),.013,'cut')
        k.rod((.145*s,-.305,1.226),(.088*s,-.305,1.261),.029,'madder')


def ward_drum(k):
    for i in range(3):
        k.stone_step(0,0,.025+i*.073,1.702-i*.159,1.699-i*.16,.07,'stone')
    for x in (-.51,.51):
        for y in (-.483,.483):
            k.lathe((x,y,.229),(x,y,1.793),[(0,.098),(.041,.093),(.065,.069),(.11,.062),
                    (.3,.058),(.534,.054),(.55,.061),(.95,.048),(1,.061)],
                    ['quarry','gold','oxblood','madder','oxblood','gold','madder','gold'],14)
            bracket(k,x,y,.583,1 if y>0 else -1)
            bracket(k,x,y,1.664,1 if y>0 else -1)
    k.box((0,0,.456),(.652,.844,.433),'oxblood')
    k.door(0,-.436,.242,.387,.396)
    for s in BOTH:
        for y in (-.27,0,.27):
            i=len(k.verts)
            k.window(0,0,.341,.182,.203,'cut')
            shift(k,i,.33*s,y,angle=s*pi/2)
        k.flag(s*.494,-.578,.616,.175,.326)
    for i in range(7):
        k.box(((i-3)*.082,.435,.452),(.075,.049,.401),'oak')
    k.beam((-.302,.473,.258),(.3,.473,.628),.037,.044,'gold')
    for z, w, rise, mat in ((.729,1.796,.305,'slate'),(1.814,1.605,.343,'jade')):
        hall_tiles(k,(0,0,z),w,w*.919,rise,.091,mat,2,.36)
        for a in range(4):
            first=len(k.verts)
            k.beam((-.67,-.535,z-.077),(.67,-.535,z-.077),.076,.058,'oxblood',True)
            for j in range(-5,6):
                k.beam((j*.109,-.473,z-.081),(j*.132,-.399*w,z-.04+.022*(j/5)**2),.034,.026,'oak')
            # Bronze ear bell seated below each of the four lifted corners.
            x,y = w*.468, -w*.42
            k.lathe((x,y,z-.092),(x,y,z+.044),[(0,.041),(.12,.043),(.35,.025),(.68,.02),(.77,.006),(1,.006)],
                    ['bronze','gold','bronze','gold','tar'],12)
            k.rod((x,y,z-.112),(x,y,z-.088),.014,'gold')
            shift(k,first,angle=a*pi/2)
    # The upper floor rests on a closed casing instead of four floating posts.
    k.box((0,0,.969),(1.09,1.038,.218),'oxblood')
    k.box((0,0,1.058),(1.362,1.29,.073),'oak')
    for s in BOTH:
        k.box((0,.642*s,1.068),(1.371,.035,.019),'gold')
        k.box((.67*s,0,1.068),(.03,1.306,.019),'gold')
        k.flag(s*.503,.576,1.76,.164,.358,angle=pi)
        k.flag(s*.503,-.576,1.76,.164,.384)
        for d in BOTH:
            k.beam((.496*s,.51*d,1.585),(.496*s,.208*d,1.74),.042,.057,'oxblood')
    for x in BOTH:
        k.rod((x*.66,0,1.085),(x*.66,0,1.211),.017,'oxblood')
        k.beam((x*.655,-.62,1.207),(x*.655,.62,1.207),.031,.032,'cut')
        for j in range(-4,5):
            k.rod((x*.651,j*.142,1.084),(x*.651,j*.142,1.205),.014,'oxblood')
    first=len(k.verts)
    drum_skin(k)
    shift(k,first,y=-.324)
    k.lathe((0,0,2.144),(0,0,2.335),[(0,.069),(.25,.042),(.38,.067),(.68,.051),(1,.007)],
            ['bronze','gold','gold','bronze'],18)


def dragon(k,s,y):
    # A curled ship knee cut from six sided sections, visible even at tactical zoom.
    path=[(.43,1.275),(.63,1.343),(.758,1.471),(.751,1.605),
          (.725,1.703),(.775,1.761),(.837,1.736),(.898,1.696)]
    k.cord([(x*s,y,z) for x,z in path],.058,'oak',9)
    for w in BOTH:
        k.cord([(x*s,y+.05*w,z+.017) for x,z in path],.014,'cut',6)
        k.rod((.804*s,y+w*.052,1.762),(.804*s,y+w*.067,1.762),.017,'gold')
    k.rod((.74*s,y,1.762),(.677*s,y,1.914),.04,'bronze',8,.006)
    k.rod((.882*s,y,1.699),(.952*s,y,1.705),.054,'bronze',8,.038)
    k.rod((.924*s,y,1.685),(.93*s,y,1.626),.012,'linen',6,.004)


def watchfire(k):
    k.lathe((0,0,1.312),(0,0,1.66),[(0,.149),(.13,.161),(.24,.131),(.31,.203),
            (.88,.326),(.94,.344),(1,.345)],['iron','bronze','iron','soot','iron','bronze'],32)
    for j in range(24):
        a=tau*j/24
        def p(r,z):
            return r*cos(a),r*sin(a),z
        k.rod(p(.2,1.412),p(.342,1.64),.018,'iron',7)
        k.rod(p(.318,1.644),p(.351,1.644),.013,'gold',7)
        x,y,z=p(.22*(.79+.16*sin(4*a)),1.656)
        h=.145+.069*cos(7*a)
        k.rod((x,y,z),p(.217,1.66+h),.048,'soot' if j%3 else 'oak',8,.036)
        if not j%3:
            k.rod(p(.216,1.643+h),p(.217,1.672+h),.039,'banked_coal',8,.033)
            k.rod(p(.216,1.668+h),p(.217,1.68+h),.032,'live_coal',8,.023)
    k.dome((0,0,1.651),.273,.119,28,'banked_coal')
    for i in range(9):
        a=tau*i/9
        k.drum((.112*cos(a),.112*sin(a),1.715),.057,.009,.113+.072*sin(3*a),7,'live_coal' if i%2 else 'banked_coal')


def fjord_beacon(k):
    for side in BOTH:
        for back in BOTH:
            x,y=side*.622,back*.616
            k.stone_step(x,y,.012,.301,.292,.169,'stone')
            k.beam((x,y,.132),(.405*side,.394*back,1.395),.114,.111,'oak',True)
            for z in (.196,.269,.951,1.07):
                k.box((x*(1-.28*(z-.11)),y*(1-.29*(z-.11)),z),(.14,.145,.039),'iron')
    for i in range(4):
        start=len(k.verts)
        for s in BOTH:
            k.beam((s*.586,-.541,.286),(-s*.476,-.434+s*.037,1.093),.067,.072,'cut',True)
        k.box((0,-.531,.516),(1.096,.092,.082),'tar')
        for j in range(-7,8):
            if not i and abs(j)<2:
                continue
            k.box((j*.066,-.516,.28),(.063,.06,.462+.025*cos(j)),'oak')
        for z in (.16,.384):
            if i:
                k.box((0,-.557,z),(1.164,.037,.043),'iron')
            else:
                for side in BOTH:
                    k.box((side*.36,-.557,z),(.424,.037,.033),'iron')
        k.beam((-.654,-.62,1.153),(.654,-.62,1.153),.087,.076,'tar',True)
        for a in range(-5,6):
            k.beam((a*.114,-.6,1.164),(a*.112,-.63,1.441),.043,.043,'oak',True)
        k.beam((-.662,-.624,1.417),(.662,-.624,1.417),.065,.065,'cut',True)
        k.lathe((.623,-.624,1.373),(.623,-.624,1.512),
                [(0,.051),(.59,.063),(.75,.051),(1,.018)],['iron','bronze','gold'],8)
        k.box((.621,-.62,1.191),(.104,.103,.034),'bronze')
        if i!=2:
            k.flag(0,-.662,1.36,.261,.438,mark='peak')
        shift(k,start,angle=i*pi/2)
    k.door(0,-.504,.047,.251,.454)
    for j in range(-6,7):
        k.box((j*.095,0,1.171),(.092,1.267,.062),'oak')
    for j in range(-4,5):
        k.box((j*.105,0,.49),(.1,1.078,.067),'cut')
    for s in BOTH:
        for y in (-.451,.451):
            dragon(k,s,y)
        k.rod((s*.104,.851,.042),(s*.104,.615,1.444),.021,'cut')
    for j in range(14):
        v=.855-j*.016
        k.rod((-.12,v,.1+j*.092),(.12,v,.1+j*.092),.018,'oak')
    for j in range(4):
        k.rod((-.464,-.813,.093+.063*j),(-.17,-.768,.09+.063*j),.043,'oak')
    k.box((0,0,1.262),(.591,.59,.119),'iron')
    watchfire(k)
