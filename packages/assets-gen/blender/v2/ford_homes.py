"""The east-bank households. build(k, kind) fills a single local civic Kit."""
from math import sin, cos, pi
from ford_homes_parts import undercroft, jetty, pots, chimney, sign, canopy
from ford_botany import card
from aegis_dyers_craft import pennon,vat,window
from ford_spur_wood import bow


def weaver(k):
    # One tall, plastered guild loft beside a low open airing house. Its
    # cloth hangs across the street front, not behind the projecting roof.
    undercroft(k,-.421,"lime")
    jetty(k,-.281,-.057,1.359,1.676,1.025,2.009,2.915,"plaster","moss_tile",frame="oxblood")
    window(k,-.278,-.904,1.587,.527,.452,shutters=True)
    window(k,-.278,-.93,2.232,.262,.243)
    window(k,.402,-.418,1.664,.299,.311,True)
    window(k,.402,.461,1.678,.319,.349,True)
    window(k,-.29,.792,1.516,.308,.37,"back")
    pots(k,-.277,-.997,1.324,.585,6)
    chimney(k,-.689,.24,2.849,.188,False)
    for y in (-.711,.026,.638):
        k.box((.892,y,1.206),(.063,.067,.463),"oak")
        k.beam((.896,y,1.229),(.41,y,1.756),.058,.054,"tar")
        k.beam((.389,y,1.866),(1.13,y,1.401),.065,.072,"oak")
    for a,b in zip([-.868,-.32,.18],[-.32,.18,.789]):
        k.panel([(1.153,a,1.437),(1.153,b,1.437),(.383,b,1.922),(.383,a,1.922)],"umber_tile")
        k.panel([(.383,a,1.884),(.383,b,1.884),(1.153,b,1.403),(1.153,a,1.403)],"tar")
    k.box((1.143,-.04,1.405),(.056,1.693,.069),"cut")
    for x in (-.02,1.026):
        k.box((x,-1.036,.567),(.059,.064,1.129),"tar")
        k.beam((x,-1.036,.758),(x,-.708,1.066),.041,.048,"cut")
    k.beam((-.07,-1.051,1.082),(1.076,-1.051,1.082),.04,.038,"oak")
    for i,key in enumerate(("bluecloth","team","linen","bluecloth","madder")):
        pennon(k,.082+.207*i,-1.064,1.079,.182,.488+.118*sin(1.78*i),key)
    vat(k,1.039,-.636,.162,.378,"indigo")
    vat(k,1.032,-.237,.125,.279,"madder")
    sign(k,-.858,1.226,"bluecloth","weaver")
    for dx in (-.704,.164):
        k.beam((dx,-.897,1.173),(dx,-.737,.697),.068,.082,"oak")


def baker(k):
    # A broader transverse gable exposes the chimney to the street.
    undercroft(k,.465,"honey")
    jetty(k,0.,-.039,1.642,1.978,.993,1.696,2.532,"honey","umber_tile",
          turn=True,wing=.16,bow=.129)
    chimney(k,.48,.18,3.075,.347)
    # Flue cap, second pot and an oxidised hood above the bread hatch.
    chimney(k,.139,.21,2.719,.178)
    window(k,.988,-.06,1.335,.381,.359,True,True)
    window(k,.994,-.047,1.93,.274,.249,True)
    window(k,-.988,.19,1.364,.38,.353,"left")
    for x in (-.578,.461):
        window(k,x,-.867,1.355,.386,.322,shutters=True)
    pots(k,-.578,-.946,1.177,.539,7)
    k.box((-.357,-.738,.601),(.843,.056,.576),"tar")
    k.box((-.357,-.879,.242),(.931,.354,.443),"oak")
    k.box((-.357,-.911,.47),(.97,.414,.073),"cut")
    for x in (-.813,.107):
        k.box((x,-1.099,.437),(.064,.066,.874),"oak")
    canopy(k,-.351,1.116,-.731,-1.168,1.086,.237,
           ("madder","linen","madder","linen","madder","linen","madder"))
    for j in range(2):
        for i in range(4):
            x=-.7+.215*i+.047*j
            y=-1.024+.177*j
            profile=[(x+.092*cos(a*pi/4),y,.526+.061*sin(a*pi/4)) for a in range(8)]
            k.extrude(profile,(0,-.107,0),"straw" if i%2 else "cut")
    # Stone-domed bake oven at the side, seam bands and a little wood pile.
    k.box((1.014,.272,.248),(.31,.639,.479),"stone")
    for j in range(3):
        k.box((1.002,.272,.535+j*.109),(.323-.067*j,.664-.106*j,.115),"lime")
    k.box((1.176,.27,.303),(.02,.34,.258),"shade")
    sign(k,.791,.864,"team","baker")


def inn(k):
    # A taller hall carries the main ridge; a second narrow gable seats
    # the stair turret. The paired gables read as one house, never a row.
    undercroft(k,-.032,"lime")
    jetty(k,-.428,-.061,1.128,1.684,1.035,2.211,3.18,"plaster","slate",wing=.146,bow=.145)
    jetty(k,.537,.091,.932,1.466,1.052,2.053,2.785,"lime","moss_tile",
          frame="oxblood",wing=.144)
    chimney(k,-.763,.356,3.134,.224,False)
    window(k,-.428,-.911,1.724,.447,.546,shutters=True)
    window(k,-.428,-.937,2.453,.268,.262)
    window(k,.552,-.656,1.647,.39,.476)
    for y in (-.328,.389):
        window(k,1.008,y,1.565,.276,.437,True)
    window(k,-1.,-.226,1.641,.351,.482,"left")
    window(k,-.453,.786,1.661,.481,.466,"back")
    # The gallery returns round the lower stair turret.
    k.box((-.395,-1.029,1.154),(1.14,.271,.106),"oak")
    k.box((.554,-.749,1.159),(.869,.227,.089),"oak")
    for a,b,y in [(-.948,.164,-1.151),(.147,.978,-.824)]:
        k.beam((a,y,1.473),(b,y,1.473),.054,.057,"cut")
        for i in range(6):
            k.box((a+(b-a)*i/5,y,1.314),(.04,.047,.31),"oak")
    for x in (-.843,.813):
        k.box((x,-.948,.561),(.098,.101,1.087),"oak")
        k.box((x,-.948,.136),(.16,.159,.257),"stone")
    bow(k,(-.841,-.94,.601),(.82,-.94,.601),.422,.093,.091,trim="cut")
    for x in (-.56,.556):
        window(k,x,-.71,.594,.281,.324)
    sign(k,.658,1.364,"team","inn")
    for i in range(5):
        card(k,(-.76+i*.119,-1.164,1.18+.054*cos(i)),.317,.399,.21,6 if i%2 else 4)


def grower(k):
    # A shallow gallery and planting arbor catch the sun. The shed and
    # the cross gable have different heights and different roof materials.
    undercroft(k,-.436,"plaster")
    jetty(k,-.215,.322,1.069,1.504,1.004,1.844,2.563,
          "lime","moss_tile",turn=True,wing=.171,bow=.108)
    jetty(k,-.435,-.507,.939,.901,1.007,1.746,2.367,
          "honey","umber_tile",wing=.177,bow=.117)
    chimney(k,-.664,.392,2.855,.215,False)
    window(k,-.43,-.961,1.444,.401,.321,shutters=True)
    window(k,.54,.368,1.44,.433,.364,True)
    window(k,-.491,.862,1.406,.292,.361,"back")
    pots(k,-.409,-1.061,1.244,.588,6)
    pots(k,.641,.362,1.243,.48,7,True)
    k.box((.494,-.491,1.006),(.989,.548,.076),"oak")
    for x in (.148,.568,.973):
        k.box((x,-.83,.723),(.05,.06,1.433),"oak")
        k.beam((x,-.148,1.599),(x,-1.082,1.305),.057,.062,"cut")
    for i in range(6):
        y=-.992+.153*i
        z=1.362+.051*i
        k.beam((.054,y,z),(1.112,y,z),.049,.048,"oak")
        for j in range(4):
            x=.112+.248*j
            card(k,(x,y,z-.108),.336,.354,.2-.17*j,(4,6,4,7)[(i+j)%4],.028*sin(i+j))
            card(k,(x+.083,y-.038,z-.094),.367,.322,.91,(4,4,6,5)[(i+2*j)%4])
    for i in range(4):
        x=.113+.257*i
        k.box((x,-1.014,.134),(.226,.225,.268),"oxblood")
        for j in range(3):
            card(k,(x,-1.031+.052*j,.16),.324,.326+.09*j,.488*j,4 if j<2 else 6+i%2)
    for i in range(5):
        card(k,(.99,-.873,.269+i*.207),.408,.502,.187,6 if i%2 else 4)
    sign(k,-.859,.822,"team","grower")


def build(k,kind):
    {"weaver":weaver,"baker":baker,"inn":inn,"grower":grower}[kind](k)
