"""Two imperial treasuries: war stores behind glazed red screens; a stepped
limestone vault between the two carved wings of the eagle of the sun.
"""
from arsenal_works import arms, chocks, gate, mark, powder
from bastion_battery import Front
from bastion_standards import standard
import east_asia_roofs as roof
import meso_sun_stone as sun


def imperial(k):
    x,y=0.,.392
    roof.plinth(k,x,y,2.553,1.808,.281)
    k.box((x,y,.427),(2.287,1.564,.326),'stone')
    k.box((x,y,.581),(2.359,1.596,.061),'chalk')
    k.box((x,y,1.074),(2.209,1.45,.959),'oxblood')
    for s in (-1,1):
        for j in range(3):
            t=y+.679*(j-1)
            roof.post(k,s*1.111,t,.298,1.624)
        for t in (-1,1):
            roof.screen(k,s*1.114,y+t*.337,.704,.452,.539,side=s,
                        paper='tar',wood='cut')
            roof.post(k,s*.561,y+t*.738,.281,1.618,ornate=t<0)
        roof.screen(k,s*.819,y-.746,.692,.342,.632,paper='tar',wood='cut')
        start=len(k.verts)
        roof.screen(k,s*.788,y-.736,.694,.341,.609,paper='tar',wood='oak')
        for j in range(start,len(k.verts)):
            u,v,h=k.verts[j]
            k.verts[j]=(-u,2*y-v,h)
        k.box((s*1.12,y,1.364),(.103,1.573,.099),'oak')
        k.box((s*1.127,y,1.431),(.141,1.63,.048),'cut')
    k.box((0.,y,1.542),(2.486,1.75,.184),'oxblood')
    # Low charcoal eaves shelter the stores; raised, narrower jade crown above.
    roof.tiles(k,(0.,y,1.638),2.821,1.992,.442,.124,'coal',detail=1,gilt=True)
    k.box((0.,y,2.114),(1.633,1.082,.562),'oxblood')
    for s in (-1,1):
        for j in (-1,0,1):
            u=j*.476
            k.box((u,y+s*.544,2.156),(.373,.043,.213),'tar')
            for r in (-1,0,1):
                k.box((u+r*.099,y+s*.575,2.147),(.029,.037,.234),'cut')
        k.box((s*.825,y,2.153),(.046,.864,.194),'shade')
        for j in range(-2,3):
            k.box((s*.855,y+j*.114,2.154),(.041,.029,.196),'cut')
    k.box((0.,y,2.363),(1.778,1.171,.101),'oak')
    roof.tiles(k,(0.,y,2.423),2.206,1.528,.566,.142,'jade',detail=1,gilt=True)
    gate(k,0.,-.396,.289,1.016,1.184,'oxblood',iron='iron',trim='cut',frame='tar')
    sun.stairs(k,0.,-1.136,.039,.839,.617,.252,4,.077)
    k.box((0.,-.533,1.462),(1.394,.364,.162),'oxblood')
    for s in (-1,1):
        k.beam((s*.553,-.467,1.078),(s*.559,-.712,1.522),.078,.091,'cut')
        standard(k,'east_asia',(s*.836,-.517,1.392),.387,.717)
        roof.lamp(k,s*1.227,-.473,1.627,.453)
    mark(k,0.,-.741,1.493,.973,'indigo')
    standard(k,'east_asia',(0.,y+.831,1.454),.501,.753,(-1.,0.))
    arms(k,Front((-1.317,-.816),(-.613,-1.012)),n=4,pitch=.162)
    chocks(k,Front((.614,-.962),(1.321,-.802)),r=.164)


def wing(k,s):
    """Folding stone 'feathers'. The high apertures are let into a dark back wall."""
    x=s*.991
    sun.taper(k,x,.472,.379,.76,1.619,.882,'lime',.092,.105)
    sun.taper(k,x,.463,1.235,.687,1.623,.118,'fossil',.012,.073)
    for i in range(3):
        y=-.061+i*.498
        sun.taper(k,x+s*.102,y,1.347,.465,.422,.348,'sand',.027,.056)
        k.box((x+s*.308,y,1.503),(.049,.168,.172),'shade')
        k.box((x+s*.334,y,1.613),(.081,.218,.042),'copper')
        k.beam((s*1.344,y,.409),(s*1.267,y,1.233),.181,.177,'sand')
        k.box((s*1.299,y,1.107),(.182,.185,.086),'madder')
    sun.taper(k,x,.478,1.681,.793,1.664,.104,'fossil',.011,.083)
    sun.palapa(k,x,.478,1.788,.713,1.599,.326,.256)
    standard(k,'meso_sun',(x,-.418,1.596),.462,.839)


def sun_disk(k):
    """Four rays fitted to a channel in the limestone comb, not a floating badge."""
    f=Front((-.74,-.162),(.74,-.162))
    k.box((0.,-.123,2.481),(.778,.182,.519),'oxblood')
    k.box((0.,-.111,2.653),(.938,.217,.111),'cut')
    for s in (-1,1):
        k.box((s*.384,-.18,2.474),(.111,.217,.371),'turquoise')
        k.box((s*.253,-.165,2.782),(.128,.147,.241),'lime')
    for i in (-1,0,1):
        k.box((i*.281,-.169,2.888-.073*abs(i)),(.201,.216,.126),'madder')
    for s in (-1,1):
        k.beam(f(.122*s,.103,2.347),f(.364*s,.103,2.642),.089,.092,'gold')
    k.box(f(0.,.142,2.475),(.366,.103,.334),'sand')
    k.box(f(0.,.196,2.456),(.231,.067,.226),'jade')
    k.box(f(0.,.238,2.46),(.112,.029,.102),'gold')


def obsidian(k):
    y=.344
    sun.taper(k,0.,y,.017,2.829,2.011,.174,'sand',.055,.138)
    sun.taper(k,0.,y,.187,2.691,1.936,.123,'lime',.025,.077)
    sun.taper(k,0.,y,.306,2.723,1.982,.097,'fossil',.014,.073)
    for s in (-1,1):
        wing(k,s)
        sun.pier(k,s*.598,-.463,.398,1.339,.177,'turquoise')
    sun.taper(k,0.,.431,.398,1.618,1.603,1.217,'lime',.086,.122)
    k.box((0.,-.347,1.014),(1.07,.17,1.221),'shade')
    gate(k,0.,-.408,.403,.866,1.028,'tar',iron='copper',trim='cut')
    sun.stairs(k,0.,-1.329,.036,.754,.723,.366,5,.119)
    sun.taper(k,0.,.356,1.616,1.647,1.737,.118,'madder',.008,.074)
    sun.taper(k,0.,.356,1.73,1.723,1.854,.143,'fossil',.006,.118)
    sun.taper(k,0.,.46,1.861,1.427,1.238,.379,'lime',.107,.063)
    sun.taper(k,0.,.46,2.219,1.371,1.184,.08,'turquoise',.007,.076)
    sun.taper(k,0.,.46,2.294,1.453,1.273,.12,'fossil',.012,.104)
    for i in range(-2,3):
        k.box((i*.244,1.041,2.041),(.104,.106,.241),'stone')
        k.box((i*.244,1.088,2.038),(.072,.06,.147),'shade')
        k.box((i*.246,1.193,1.306),(.162,.074,.242),'sand')
    for j in range(7):
        u=(j-3)*.311
        k.box((u,1.226,.794),(.224,.153,.535),'sand')
        k.box((u,1.305,.819),(.151,.049,.374),'sill')
        k.box((u,1.331,.821),(.089,.028,.292),'copper' if j%2 else 'brick')
        k.box((u,1.303,1.046),(.223,.076,.074),'fossil')
    for s in (-1,1):
        sun.coping(k,s*.522,.372,2.403,.291,.927,.124,2)
        k.box((s*.491,-.171,2.049),(.279,.246,.18),'copper')
        k.box((s*.501,-.166,2.144),(.322,.263,.071),'gold')
        k.beam((s*.461,-.317,1.759),(s*.213,-.24,2.094),.143,.148,'lime')
    sun_disk(k)
    standard(k,'meso_sun',(-1.408,.458,1.614),.396,.691,(0.,-1.))
    mark(k,0.,-.602,1.71,1.018,'turquoise')
    powder(k,Front((-.982,-1.274),(-.906,-.589)),n=2,r=.143)
    arms(k,Front((.566,-1.108),(1.295,-.887)),n=4,pitch=.164)
