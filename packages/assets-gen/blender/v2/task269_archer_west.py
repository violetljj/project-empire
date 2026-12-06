"""Hooded Aegis field archer: long source-limbed bow, cross tabard and quiver."""
from math import radians

import bpy
from mathutils import Matrix, Vector

from task269_archer_livery import panel_face, quiver_flap, wool_swatch
from task269_core_archer import build_archer
from task269_militia import strip_belt_lining
from unit_mesh import UnitMesh
from villagers import aegis_infantry as clothing
from villagers.aegis_infantry_gear import palm, quiver
from villagers.body import GAME_SCALE, head_proportions, merge, shell
from villagers.mounted_workwear import reduce
from villagers.steppe_bow_source import fitted_bow
from villagers.textiles import assign_atlas, make_atlas
from villagers.workwear_parts import surface_tree


ID="v2_archer_west_europe"
ARROW_REST=Vector((-.008,.019,.071))


def bow_and_case(coat):
    grip=palm("L")
    bow=fitted_bow(grip)
    # Retain the source UVs, wrapping and handle. The longer western stave
    # is quieter in profile and canted into the plane of the original Aegis grip.
    fit=Matrix.Rotation(radians(22),3,"Z") @ Matrix.Diagonal(Vector((.91,.91,1.47)))
    for v in bow.data.vertices:
        v.co=grip+fit@(v.co-grip)
    bow.data.update()
    axis=Vector((.78,.63,.055)).normalized()
    upper=grip+fit@(.111*axis+Vector((0,0,.537)))
    lower=grip+fit@(.120*axis+Vector((0,0,-.503)))
    center=(upper+lower)*.5
    kit=UnitMesh("Aegis archer · field quiver and linen string")
    # Place the visible leather pad at the character-specific animation anchor.
    # The hooded bowman's extended wrist sits above the eastern hand's rest line.
    seat=grip+ARROW_REST/GAME_SCALE
    tip=seat-Vector((0,0,.011))
    root=surface_tree(bow).find_nearest(tip)[0]
    bracket=kit.brush("Hand.L")
    bracket.rod(root,tip,.013,.009,"hide",5)
    bracket.rod(root-Vector((0,0,.031)),tip,.010,.006,"hide",5,(False,False))
    for name,tip in (("UpperString",upper),("LowerString",lower)):
        kit.brush(name).rod(tip,center,.0052,.0046,"linen_edge",5)
    quiver(kit,coat)
    obj=shell(kit.name,kit.vertices,kit.faces)
    for name,indices in kit.groups.items():
        obj.vertex_groups.new(name=name).add(indices,1.,"REPLACE")
    mat,cells=make_atlas(kit.name,kit.face_materials)
    obj.data.materials.append(mat)
    assign_atlas(obj,kit.face_materials,None,"gear",cells,[v.co for v in obj.data.vertices])
    obj.data.set_sharp_from_angle(angle=.95)
    return [bow,obj]


def cowl_trim(cowl,coat):
    team,wool=wool_swatch(coat)
    trim=len(cowl.data.materials)
    cowl.data.materials.append(coat.data.materials[team])
    for f in cowl.data.polygons:
        x,y,z=f.center
        # Follow the folded rim below the jaw and the shoulder around the neck,
        # rather than colouring the crown and losing the brown hood silhouette.
        if z < 1.56 or (z < 1.615 and y < -.065 and abs(x)>.047):
            panel_face(cowl,f,trim,wool)


def dress(body,rig,identity,scratch):
    rig.data.pose_position="REST"
    for v in body.data.vertices:
        v.co=head_proportions(v.co)
    body.data.update()
    soldier=clothing.wardrobe("soldier-workwear.blend",("01 Gambeson","03 Surcoat","04 Trousers"),rig)
    village=clothing.wardrobe("aegis-villager-workwear.blend",("01 Hood","06 Boots"),rig)
    pads=soldier["01 Gambeson"]
    shirt=next(p for p in pads if "padded body" in p.name)
    coat,belt,crest=(next(p for p in soldier["03 Surcoat"] if part in p.name)
                     for part in ("slit dyed","waist strap","cross decal"))
    donor,chest,neck,rib=clothing.donor_stations(body,rig)
    old=surface_tree(coat)
    clothing.shortened(coat,.51,-.05)
    clothing.seat_sleeves(rig,donor,rib,[p for p in pads if p!=shirt],[])
    clothing.seat_coat(coat,donor,chest,neck,pads)
    clothing.fit_split_hem(coat,rig)
    clothing.cinch_belt(belt,old,surface_tree(coat))
    strip_belt_lining(belt)
    clothing.set_chest_cross(crest,coat)
    hood=village["01 Hood"][0]
    clothing.role_dye("archer",coat,[hood])
    team,wool=wool_swatch(coat)
    # Keep the neutral underquilt and hem, dye the whole fitted tabard front and
    # back. The source shoulder vents and square cross remain separate seams.
    for f in coat.data.polygons:
        if f.center.z>.937:
            panel_face(coat,f,team,wool)
    cowl_trim(hood,coat)
    clothing.pad_tone("archer",pads)
    clothing.prune_lining(shirt,[coat],1.45)
    hose=soldier["04 Trousers"]
    for p in hose:
        clothing.prune_lining(p,[coat],1.04 if "waist and seat" in p.name else .9)
    boots=village["06 Boots"]
    for boot in boots:
        reduce(boot,192)
    skin=clothing.visible_skin(body,"archer")
    props=bow_and_case(coat)
    clothing.attach_bowstring(rig)
    rig["arrow_rest_offset"]=tuple(ARROW_REST)
    rig["arrow_nock_rise"]=.062
    bpy.data.objects.remove(body,do_unlink=True)
    objects=[*pads,coat,belt,crest,*hose,hood,*boots,*props,skin]
    for obj in objects:
        obj.parent=rig
    model=merge(objects)
    clothing.use_team_material(model)
    rig.data.pose_position="POSE"
    return model


def west_livery(model,rig):
    flap=quiver_flap(model,rig,(-.201,.179,.725),(-.305,.202,1.277),.064)
    return [flap]


def build(raw_dir,threads=2):
    return build_archer(raw_dir,threads,ID,dress,west_livery,"Surcoat")
