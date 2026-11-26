"""Six animated field units for the western Dark/Feudal art set. Blender -Y is forward."""

import os
import sys
from math import sin, pi

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from unit_mesh import UnitMesh
from unit_motion import animate_unit

CAVALRY = {"scout_cavalry", "knight"}
UNITS = ("villager", "militia", "spearman", "archer", "scout_cavalry", "knight")
OPEN = (False, False)  # Ends buried in adjoining solids.


def human_head(mesh, kind, height):
    head = mesh.brush("Head", height)
    # A planar cheek half a shade lighter than the hood reads at map scale.
    if kind != "knight":
        head.loft([(0,-.010,.526,.049,.051), (0,-.016,.559,.076,.072),
                   (0,-.005,.638,.086,.076), (0,.005,.660,.068,.059)], "skin", 7, OPEN)
        head.jewel((0,-.080,.592), (.023,.029,.028), "skin")
        for side in (-1,1):
            x = side*.040
            head.plate([(x-.013,-.075,.611), (x+.013,-.075,.611),
                        (x+.012,-.077,.619), (x-.012,-.077,.620)], (0,.003,0), "ink")
    if kind == "villager":
        head.loft([(0,.002,.631,.124,.113), (0,.002,.642,.130,.118),
                   (0,.006,.664,.083,.079), (0,.015,.702,.061,.055)], "buff", 9)
        head.loft([(0,.006,.656,.088,.081), (0,.010,.672,.080,.071)], "umber", 8, OPEN)
    elif kind == "archer":
        # The hood frames the face and falls into a long, pointed liripipe.
        head.loft([(0,.011,.619,.096,.079), (0,.012,.660,.099,.089),
                   (0,.035,.720,.046,.051), (0,.065,.733,.014,.017)], "sage", 7)
        head.plate([(-.077,.005,.640), (-.084,.045,.550), (0,.101,.516),
                    (.084,.045,.550), (.077,.005,.640)], (0,.014,.003), "sage")
    elif kind == "knight":
        head.loft([(0,-.004,.536,.075,.070), (0,-.010,.577,.092,.080),
                   (0,0,.679,.099,.084), (0,.013,.710,.079,.066)], "steel", 8)
        for side in (-1,1):
            head.plate([(side*.014,-.089,.625), (side*.075,-.060,.634),
                        (side*.075,-.058,.645), (side*.014,-.090,.644)], (0,.005,0), "ink")
        head.plate([(-.010,-.089,.564), (.010,-.089,.564), (.012,-.094,.672),
                    (-.012,-.094,.672)], (0,.006,0), "brass")
        head.loft([(0,.012,.693,.039,.037), (0,.025,.767,.049,.060),
                   (0,.076,.793,.036,.058), (0,.122,.766,.009,.015)], "team", 6)
    else:
        # Kettle brim for the levy; the spear guard and scout wear a nasal helm.
        if kind == "militia":
            head.loft([(0,0,.617,.127,.105), (0,0,.634,.120,.106),
                       (0,.002,.648,.088,.078), (0,.010,.699,.047,.047)], "iron", 8)
        else:
            head.loft([(0,.004,.624,.094,.083), (0,.004,.653,.094,.082),
                       (0,.012,.697,.068,.063), (0,.014,.731,.019,.021)], "steel", 8)
            head.plate([(-.012,-.083,.589), (.012,-.083,.589), (.015,-.084,.644),
                        (-.015,-.084,.644)], (0,.008,0), "brass")
        if kind != "militia":
            head.loft([(0,.003,.629,.096,.084), (0,.004,.643,.096,.084)], "umber", 8, OPEN)


def shield(brush, x, round_shield):
    # Scaled concentric contours form a dark leather rim, brass bead, dyed field and boss.
    y, z = -.122, .421
    if round_shield:
        shape = [(sin(i*pi/4)*.101, sin(i*pi/4+pi/2)*.101) for i in range(8)]
    else:
        shape = [(-.091,.108), (0,.125), (.091,.108), (.085,.004),
                 (.054,-.062), (0,-.119), (-.054,-.062), (-.085,.004)]
    for scale, depth, mat in [(1,.008,"umber"), (.965,.019,"brass"), (.858,.025,"team")]:
        contour = [(x + u*scale, y + .46*u*scale - depth, z + v*scale) for u,v in shape]
        brush.plate(contour, (.002,.008,0), mat)
    if round_shield:
        brush.jewel((x,y-.034,z), (.035,.028,.037), "steel")
    else:
        brush.plate([(x,y-.047,z+.081), (x+.027,y-.034,z+.021), (x,y-.047,z-.041),
                     (x-.027,y-.059,z+.021)], (0,.007,0), "linen")


def axe(brush, hand_x):
    x = hand_x
    brush.rod((x,-.080,.339), (x,-.220,.639), .013,.011,"umber",6)
    brush.plate([(x,-.209,.600), (x,-.221,.641), (x,-.257,.645),
                 (x,-.310,.673), (x,-.322,.591), (x,-.284,.568),
                 (x,-.258,.602)], (.029,0,0), "iron")
    brush.plate([(x,-.313,.672), (x,-.321,.593), (x,-.300,.582),
                 (x,-.294,.658)], (.031,0,0), "steel")


def spear(brush, x, mounted):
    # The pennon is widened and forked so it remains visible from above.
    upper = .920 if mounted else .942
    y_top = -.345 if mounted else -.242
    brush.rod((x,-.007,.141), (x,y_top,upper), .014,.012,"leather",6)
    brush.jewel((x,y_top-.008,upper+.046), (.031,.026,.091), "steel")
    if mounted:
        brush.plate([(x,y_top+.008,upper-.015), (x+.060,y_top+.100,upper-.019),
                     (x+.100,y_top+.180,upper-.056), (x+.076,y_top+.112,upper-.071),
                     (x+.115,y_top+.178,upper-.120), (x+.037,y_top+.043,upper-.116)],
                    (.005,.002,0), "team")


def sword(brush, x):
    brush.rod((x,-.091,.364), (x,-.138,.464), .016,.015,"umber",5)
    brush.jewel((x,-.087,.360), (.026,.022,.024), "brass")
    brush.rod((x-.054,-.14,.460), (x+.054,-.14,.460), .012,.012,"brass",5)
    brush.plate([(x-.020,-.142,.46), (x+.020,-.142,.46), (x+.018,-.254,.698),
                 (x,-.274,.741), (x-.018,-.254,.698)], (0,.016,.004), "steel")


def bow_and_quiver(mesh, height):
    bow = mesh.brush("Fore.L", height)
    # Bow bends toward the archer. A separate cord spans both tips.
    x = .169
    points = [(x,-.115,.141), (x,-.158,.210), (x,-.195,.307), (x,-.213,.425),
              (x,-.195,.536), (x,-.159,.643), (x,-.115,.710)]
    radii = [.006,.011,.015,.017,.014,.010,.006]
    for i in range(len(points)-1):
        bow.rod(points[i], points[i+1], radii[i],radii[i+1], "buff", 4, (i==0,i==len(points)-2))
    nock = (x,-.115,.425)
    for joint, tip in [("UpperString",points[-1]),("LowerString",points[0])]:
        mesh.bone(joint,(tip[0],tip[1],tip[2]+height),"Fore.L")
        mesh.brush(joint,height).rod(tip,nock,.003,.003,"linen",4)
    bow.rod((x,-.213,.395),(x,-.213,.453),.018,.017,"umber",5)
    quiver = mesh.brush("Chest", height)
    quiver.rod((-.038,.085,.314),(-.105,.099,.575),.041,.060,"leather",6)
    quiver.rod((-.099,.099,.554),(-.106,.100,.578),.062,.062,"brass",6)
    for i in range(3):
        x = -.134 + i*.032
        tip_z = .666 + (.020 if i == 1 else 0)
        quiver.rod((x+.025,.099,.556),(x,.105,tip_z),.006,.005,"buff",4)
        quiver.plate([(x,.105,tip_z-.050), (x-.018,.105,tip_z-.022),
                      (x-.018,.105,tip_z+.006), (x,.105,tip_z-.011)], (0,.005,0), "linen")


def human(mesh, kind, height):
    mounted = kind in CAVALRY
    parent = "Withers" if mounted else "Root"
    def joint(name, x,y,z, parent):
        mesh.bone(name, (x,y,z+height), parent)
    joint("Chest",0,0,.295,parent)
    joint("Head",0,0,.530,"Chest")
    chest = mesh.brush("Chest", height)
    chest.loft([(0,.008,.246,.122,.101),(0,.006,.353,.097,.075),
                (0,.002,.474,.131,.088),(0,0,.515,.100,.065)],
               "iron" if kind == "knight" else "sage" if kind == "archer" else "linen", 8)
    chest.loft([(0,.006,.339,.106,.087),(0,.006,.362,.104,.085)],"umber",8,OPEN)
    chest.jewel((0,-.076,.351),(.023,.011,.016),"brass")
    chest.loft([(0,.004,.456,.161,.106),(0,.006,.485,.147,.104),
                (0,.006,.533,.075,.067)],"team",8)
    chest.jewel((-.058,-.082,.479),(.021,.010,.022),"brass")
    if kind == "villager":
        chest.loft([(0,.109,.280,.071,.047),(0,.124,.405,.102,.066),
                    (0,.113,.441,.095,.063)],"leather",7)
        for z, rx, ry in [(.303,.082,.053),(.377,.100,.064),(.426,.102,.067)]:
            chest.loft([(0,.119,z,rx,ry),(0,.119,z+.011,rx,ry)],"buff",7,OPEN)
    human_head(mesh,kind,height)

    for sign, suffix in [(-1,"R"), (1,"L")]:
        arm_x = sign*.133
        hand_x = sign*.169
        reach = -.195 if kind == "archer" and sign == 1 else -.105
        joint("Arm."+suffix, arm_x,0,.470,"Chest")
        joint("Fore."+suffix, sign*.153,-.034,.397,"Arm."+suffix)
        arm = mesh.brush("Arm."+suffix,height)
        arm.rod((arm_x,0,.471),(sign*.153,-.035,.391),.053,.042,
                "steel" if kind == "knight" else "linen", 6, (False,True))
        fore = mesh.brush("Fore."+suffix,height)
        if kind == "archer" and sign == -1:
            hand_x, reach = .060, -.125
        fore.rod((sign*.153,-.032,.394),(hand_x,reach,.419),.037,.023,"leather",5,OPEN)
        fore.jewel((hand_x,reach,.426),(.035,.034,.034),"skin")
        hip_x = sign*(.099 if mounted else .063)
        knee_x = sign*(.163 if mounted else .070)
        foot_x = sign*(.174 if mounted else .073)
        joint("Thigh."+suffix, hip_x,0,.295,parent)
        joint("Shin."+suffix,knee_x,-.022,.151,"Thigh."+suffix)
        thigh, shin = mesh.brush("Thigh."+suffix,height), mesh.brush("Shin."+suffix,height)
        thigh.rod((hip_x,0,.303),(knee_x,-.028,.144),.062,.042,"umber",5,(False,True))
        shin.loft([(foot_x,-.029,.005,.051,.078),(foot_x,-.035,.041,.055,.078),
                   (foot_x,.009,.066,.042,.044),(knee_x,-.026,.156,.050,.048)],"leather",6)
        if mounted:
            shin.rod((foot_x-.043,-.045,.013),(foot_x+.043,-.045,.013),.012,.012,"brass",4)

    weapon = mesh.brush("Fore.R",height)
    if kind == "villager":
        axe(weapon, -.169)
    elif kind in {"militia","knight"}:
        sword(weapon, -.169)
    elif kind == "archer":
        bow_and_quiver(mesh,height)
    else:
        spear(weapon, -.169, mounted)
    if kind in {"militia","spearman","knight","scout_cavalry"}:
        shield(mesh.brush("Fore.L",height),.178,kind in {"militia","scout_cavalry"})


def horse(mesh, armoured):
    coat = "dapple" if armoured else "bay"
    mesh.bone("Withers",(0,0,.474),"Root")
    mesh.bone("HorseHead",(0,-.218,.571),"Withers")
    mesh.bone("Tail",(0,.320,.502),"Withers")
    body, head, tail = (mesh.brush(name) for name in ("Withers","HorseHead","Tail"))
    rings = []
    for y,z,rx,rz in [(-.299,.468,.089,.094),(-.205,.480,.144,.152),
                       (.040,.477,.154,.152),(.215,.467,.149,.136),(.334,.469,.076,.076)]:
        rings.append([(rx*sin(t*pi/4), y, z+rz*sin(t*pi/4+pi/2)) for t in range(8)])
    body.sections(rings,coat)
    head.loft([(0,-.207,.479,.120,.109),(0,-.242,.598,.113,.120),
               (0,-.304,.711,.086,.107),(0,-.347,.799,.071,.077)],coat,7,OPEN)
    # The broad brow tapers into a softly squared muzzle.
    head.loft([(0,-.483,.627,.054,.053),(0,-.485,.657,.069,.069),
               (0,-.425,.717,.080,.095),(0,-.374,.790,.086,.087),
               (0,-.367,.825,.064,.057)],coat,7)
    for side in (-1,1):
        x = side*.056
        head.loft([(x,-.341,.795,.027,.032),(x+side*.009,-.339,.849,.022,.027),
                   (x+side*.017,-.326,.888,.004,.008)],coat,5,(False,True))
        head.jewel((side*.064,-.452,.748),(.020,.016,.017),"ink")
        head.jewel((side*.043,-.538,.657),(.014,.009,.011),"ink")
        head.rod((side*.076,-.414,.776),(side*.066,-.502,.665),.009,.008,"umber",4,OPEN)
        body.rod((side*.067,-.491,.676),(side*.144,-.337,.604),.007,.007,"umber",4,OPEN)
        body.rod((side*.144,-.337,.604),(side*.146,-.089,.801),.007,.007,"umber",4,OPEN)
    head.loft([(0,-.485,.658,.069,.069),(0,-.476,.680,.075,.076)],"umber",7,OPEN)
    head.plate([(0,-.172,.559),(0,-.181,.665),(0,-.290,.822),(0,-.360,.837),
                (0,-.400,.807),(0,-.306,.747),(0,-.273,.613)],(.067,0,0),"hair")
    if armoured:
        head.plate([(-.069,-.425,.773),(0,-.452,.792),(.069,-.425,.773),
                    (.044,-.505,.703),(0,-.533,.682),(-.044,-.505,.703)],(0,.010,.004),"steel")
        head.jewel((0,-.457,.775),(.019,.015,.025),"brass")
    tail.loft([(0,.422,.202,.035,.039),(0,.405,.282,.059,.056),
               (0,.379,.418,.049,.057),(0,.311,.509,.048,.057)],"hair",6,(True,False))

    for side, suffix in [(-1,"R"),(1,"L")]:
        x = side*.111
        for fore, station in [(True,"Front"), (False,"Hind")]:
            y = -.190 if fore else .194
            knee_y = y + (-.018 if fore else .082)
            fetlock_y = y + (.018 if fore else .042)
            leg = station+"."+suffix
            mesh.bone(leg,(x,y,.453),"Withers")
            mesh.bone(leg+".lower",(x,knee_y,.246),leg)
            upper, lower = mesh.brush(leg), mesh.brush(leg+".lower")
            upper.loft([(x,knee_y,.233,.041,.045),(x,y,.352,.057,.071),
                        (x,y,.479,.068,.079)],coat,5,(True,False))
            lower.loft([(x,fetlock_y,.066,.034,.039),(x,fetlock_y+.014,.086,.044,.044),
                        (x,knee_y,.246,.040,.043)],coat,5,OPEN)
            lower.loft([(x,fetlock_y-.022,0,.050,.065),(x,fetlock_y-.024,.034,.050,.064),
                        (x,fetlock_y,.074,.039,.039)],"hooves",5,(True,False))
    for side in (-1,1):
        # Swept scalloped saddlecloth lies outside the belly. Knight's covers the flanks.
        x = side*(.170 if armoured else .163)
        length = .259 if armoured else .152
        cloth = [(x,-length,.531),(x,-.105,.584),(x,.102,.578),(x,length,.506),
                 (x,length-.025,.381),(x,length*.5,.353),(x,0,.385),
                 (x,-length*.5,.350),(x,-length+.014,.380)]
        body.plate(cloth,(.012,0,0),"team")
        for y in (-length*.5,length*.5):
            body.plate([(x+side*.008,y,.420),(x+side*.008,y+.025,.389),
                        (x+side*.008,y,.365),(x+side*.008,y-.025,.389)],(.003,0,0),"buff")
    body.loft([(0,0,.585,.154,.181),(0,.005,.629,.146,.149),
               (0,.015,.653,.106,.121)],"umber",8,(False,True))


def build_unit(kind, out_dir):
    reset_scene()
    mesh = UnitMesh(kind)
    mesh.bone("Root",(0,0,0))
    hero = kind in {"villager", "archer", "knight"}
    if hero:
        from hero_figures import finish, human as sculpt_hero, pigments, ranger_tackle, work_axe
        from hero_figures_mount import destrier
        pigments(mesh)
        height = .395 if kind=="knight" else 0
        if kind=="knight":
            destrier(mesh)
        sculpt_hero(mesh,kind,height)
        if kind=="knight":
            sword(mesh.brush("Fore.R",height),-.169)
            shield(mesh.brush("Fore.L",height),.178,False)
        elif kind=="archer":
            ranger_tackle(mesh)
        else:
            work_axe(mesh.brush("Fore.R"))
    else:
        if kind in CAVALRY:
            horse(mesh, False)
        human(mesh,kind,.395 if kind in CAVALRY else 0)
    arm = mesh.assemble()
    if hero:
        finish(mesh, arm)
    animate_unit(arm,kind,kind in CAVALRY)
    surface_options = {"export_tangents": True, "export_vertex_color": "ACTIVE"} if hero else {}
    export_glb(os.path.join(out_dir, kind+".glb"), rigid_parts=True, export_animation_mode="ACTIONS",
               # Sample the fingers and string together so glTF reproduces their contact.
               export_skins=True, export_force_sampling=(kind == "archer"), **surface_options)


if __name__ == "__main__":
    out_dir, only = generator_args(default_directory=".")
    for unit in selected_assets(UNITS, only, key=str):
        build_unit(unit,out_dir)
