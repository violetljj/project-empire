"""Chestnut destrier, tournament harness and piped heraldic horse cloth."""

from math import cos, sin, tau

from hero_figures import OPEN, braid, drape


def trunk(b, sections, pigment, n):
    b.sections([[(w*cos(i*tau/n),y,z+h*sin(i*tau/n)) for i in range(n)]
                for y,z,w,h in sections],pigment)


def rosette(b,x,y,z,side):
    points=[(x+side*.003,y,z)]
    for i in range(12):
        r=.039 if i%2==0 else .015
        points.append((x,y+r*cos(tau*i/12),z+r*sin(tau*i/12)))
    b.solid(points,[(0,i+1,(i+1)%12+1) for i in range(12)],'gilt')
    b.jewel((x+side*.005,y,z),(.004,.009,.009),'madder')


def barding(body):
    for s in (-1,1):
        rows=[[] for _ in range(5)]
        for i in range(13):
            t=i/12
            y=-.270+t*.589
            top=.650-.074*(2*t-1)**2
            edge=.330+.061*(2*t-1)**2+.017*cos(6*t*tau)
            flank=.182-.071*(2*t-1)**2
            fold=.013*cos(6*t*tau)
            for row,(width,z) in zip(rows,((.035,top),(flank*.74,top-.037),
                                         (flank+.004,top-.095),(flank+.015+fold,edge+.034),
                                         (flank+.023+fold,edge))):
                row.append((s*width,y,z))
        drape(body,rows,'team')
        drape(body,[[ (x+s*.001,y,z+.001) for x,y,z in rows[-2]],rows[-1]],'ochre')
        for i in (2,10):
            x,y,_=rows[2][i]
            rosette(body,x+s*.014,y,.456,s)
        for i in (2,6,10):
            x,y,z=rows[-1][i]
            body.loft([(x,y,z-.034,.008,.010),(x,y,z-.016,.012,.015),
                       (x,y,z+.001,.005,.009)],'gilt',5,(True,False))
    body.loft([(0,-.010,.601,.158,.187),(0,-.006,.635,.153,.167),
               (0,.008,.655,.117,.134)],'welt',12,(False,True))
    for y in (-.14,.14):
        body.loft([(0,y,.614,.115,.038),(0,y,.674,.093,.027),
                   (0,y,.687,.072,.020)],'hide',8,(False,True))


def horse_head(b):
    b.loft([(0,-.19,.461,.132,.141),(0,-.213,.519,.141,.132),
            (0,-.241,.589,.122,.133),(0,-.270,.669,.102,.116),
            (0,-.302,.740,.089,.106),(0,-.319,.797,.074,.079),
            (0,-.325,.827,.062,.058)],'chestnut',10,OPEN)
    trunk(b,[(-.558,.665,.038,.040),(-.550,.675,.059,.048),(-.518,.690,.071,.054),
             (-.463,.724,.063,.050),(-.419,.756,.070,.074),(-.378,.796,.087,.090),
             (-.339,.806,.078,.079),(-.303,.798,.063,.054)],'chestnut',10)
    for s in (-1,1):
        b.loft([(s*.053,-.325,.858,.032,.038),(s*.059,-.322,.883,.031,.038),
                (s*.070,-.307,.933,.018,.020),(s*.074,-.300,.950,.004,.006)],'sorrel',7,(False,True))
        b.plate([(s*.052,-.353,.882),(s*.070,-.321,.930),(s*.075,-.341,.879)],(0,.003,0),'beard')
        b.jewel((s*.068,-.536,.685),(.009,.017,.011),'ebony')
        b.jewel((s*.077,-.408,.802),(.012,.018,.014),'ebony')
        b.jewel((s*.087,-.415,.807),(.004,.005,.004),'quill')
        braid(b,[(s*.070,-.361,.850),(s*.082,-.396,.806),(s*.068,-.469,.728),
                 (s*.067,-.508,.688)],.009,'welt')
        b.jewel((s*.070,-.502,.698),(.012,.015,.016),'gilt')
        b.plate([(s*.008,-.427,.850),(s*.060,-.405,.835),(s*.057,-.437,.782),
                 (s*.025,-.499,.741),(s*.007,-.509,.746)],(0,-.004,.005),'pewter')
        b.rod((s*.067,-.506,.690),(s*.138,-.283,.637),.007,.007,'welt',4,OPEN)
    b.loft([(0,-.518,.677,.068,.045),(0,-.511,.692,.074,.052)],'welt',10,OPEN)
    for i in range(7):
        t=i/6
        y=-.320+.151*t
        z=.864-.247*t**1.4
        b.loft([(.032,y+.055,z-.078,.014,.014),(.019,y+.026,z-.031,.039,.034),
                (.005,y,z,.043,.034),(-.006,y-.009,z+.016,.020,.020)],'mane',5)


def legs(mesh):
    for s,side in ((-1,'R'),(1,'L')):
        for front,station in ((True,'Front'),(False,'Hind')):
            name=station+'.'+side
            x=s*.111
            y=-.190 if front else .194
            knee=y+(-.018 if front else .082)
            ankle=y+(.018 if front else .042)
            mesh.bone(name,(x,y,.453),'Withers')
            mesh.bone(name+'.lower',(x,knee,.246),name)
            upper,lower=mesh.brush(name),mesh.brush(name+'.lower')
            upper.loft([(x,knee,.224,.038,.041),(x,knee,.253,.048,.051),
                        (x,y+.010,.302,.049,.059),(x+s*.008,y-.009,.376,.068,.089),
                        (x,y-.007,.444,.075,.086),(x,y+.004,.493,.063,.071)],'chestnut',8,(True,False))
            lower.loft([(x,ankle-.001,.062,.029,.036),(x,ankle+.015,.096,.038,.048),
                        (x,ankle+.012,.128,.030,.034),(x,knee,.216,.032,.038),
                        (x,knee,.253,.041,.045)],'sorrel' if front else 'chestnut',7,OPEN)
            lower.loft([(x,ankle-.030,.000,.048,.067),(x,ankle-.031,.020,.050,.068),
                        (x,ankle-.022,.039,.047,.057),(x,ankle-.003,.072,.034,.038)],'welt',8,(True,False))
            if front:
                lower.loft([(x,ankle-.002,.064,.034,.040),(x,ankle+.014,.099,.040,.049),
                            (x,ankle+.011,.112,.035,.041)],'quill',8,OPEN)


def destrier(mesh):
    mesh.bone('Withers',(0,0,.474),'Root')
    mesh.bone('HorseHead',(0,-.218,.571),'Withers')
    mesh.bone('Tail',(0,.320,.502),'Withers')
    body=mesh.brush('Withers')
    trunk(body,[(-.315,.475,.081,.106),(-.28,.480,.138,.151),(-.207,.483,.163,.172),
                (-.123,.476,.171,.166),(-.034,.478,.168,.163),(.069,.486,.159,.148),
                (.135,.487,.156,.141),(.218,.484,.172,.152),(.277,.484,.155,.129),
                (.331,.486,.108,.094),(.353,.490,.062,.053)],'chestnut',12)
    horse_head(mesh.brush('HorseHead'))
    tail=mesh.brush('Tail')
    tail.loft([(0,.486,.192,.013,.024),(.012,.474,.222,.034,.044),
               (.012,.445,.284,.053,.054),(0,.414,.361,.064,.060),
               (-.008,.390,.439,.060,.063),(0,.342,.499,.045,.046),
               (0,.316,.523,.041,.036)],'mane',9)
    for s in (-1,1):
        body.rod((s*.138,-.283,.637),(s*.152,-.116,.773),.007,.007,'welt',4,OPEN)
    legs(mesh)
    barding(body)
