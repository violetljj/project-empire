# Derive authoring controls and matched game bind positions from Form Study V2.
# Never modify the input prototypes or their test actions.
from pathlib import Path
import json
import os

import bpy
from mathutils import Matrix, Vector

source = Path(os.environ["FORM_OUT"]).resolve()
dest = Path(os.environ["RIG_OUT"]).resolve()
assert dest != source
dest.mkdir(parents=True, exist_ok=True)
bpy.context.preferences.filepaths.save_version = 0
header = "// Form Study V2 · game_rig.py. Rest landmarks in metres, +Y up, +Z forward.\n"
report = {}


def derive(sex):
    bpy.ops.wm.open_mainfile(filepath=str(source / (sex + ".blend")))
    rig = bpy.data.objects[sex + ".Rig"]
    scene = bpy.context.scene
    scene.frame_set(1)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    original = {b.name: b.matrix_local.copy() for b in rig.data.bones}
    controls = []
    bpy.ops.object.mode_set(mode="EDIT")
    bones = rig.data.edit_bones
    for side in ("l", "r"):
        for effector, link, end in (("plant", "calf", "foot"), ("reach", "lowerarm", "hand")):
            joint = bones[link + "_" + side]
            control = bones.new(effector + "_" + side)
            control.head = joint.tail
            control.tail = joint.tail + Vector((0, -0.118, 0))
            control.parent = bones["Root"]
            control.use_deform = False
            controls.append((control.name, joint.name, end + "_" + side))
    bpy.ops.object.mode_set(mode="POSE")
    collection = rig.data.collections.new("Motion · IK")
    for name, link, end in controls:
        control = rig.pose.bones[name]
        collection.assign(control.bone)
        control.bone.color.palette = "THEME04" if "plant" in name else "THEME03"
        eff = rig.pose.bones[link]
        constraint = eff.constraints.new("IK")
        constraint.name = "Contact · " + name
        constraint.target, constraint.subtarget = rig, name
        constraint.chain_count = 2
        constraint.use_stretch = False
        constraint.iterations = 96
        control["ik"] = 0.0
        control.id_properties_ui("ik").update(min=0., max=1., description="0 保留原动作 / 1 关节跟随目标")
        driver = constraint.driver_add("influence").driver
        driver.type = "AVERAGE"
        ref = driver.variables.new().targets[0]
        ref.id = rig
        ref.data_path = control.path_from_id('["ik"]')
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    # Exercise FK -> IK -> FK without inserting any keys into the source.
    errors = {}
    for name, link, _ in controls:
        control, eff = rig.pose.bones[name], rig.pose.bones[link]
        saved = control.matrix_basis.copy()
        goal = eff.tail + Vector((0, -0.056, 0.070 if name.startswith("plant") else 0.045))
        control.matrix = Matrix.Translation(goal - control.head) @ control.matrix
        control["ik"] = 1.
        rig.update_tag()
        bpy.context.view_layer.update()
        errors[name] = round((eff.tail - control.head).length * 1000, 3)
        assert eff.constraints[-1].influence > 0.99 and errors[name] < 5, errors
        control["ik"] = 0.
        control.matrix_basis = saved
        rig.update_tag()
        bpy.context.view_layer.update()
    for key, matrix in original.items():
        assert all((a-b).length < 1e-5 for a,b in zip(matrix, rig.data.bones[key].matrix_local))
    for socket in ("prop_l", "prop_r", "pack", "belt", "crown"):
        assert socket in rig.data.bones
    report[sex] = dict(original=len(original), joints=len(rig.data.bones), contact_mm=errors)
    guide = bpy.data.texts.new("00 · 动作控制")
    guide.write("姿态模式 → Motion · IK。plant 左右脚、reach 左右手，G 移动控制骨。控制骨自定义属性 ik：0 播放原动作，1 启用双节逆解；从 0 到 1 可打关键帧。挂件随 prop_l / prop_r / pack。")
    bpy.ops.wm.save_as_mainfile(filepath=str(dest / (sex + "-Motion.blend")), compress=True)
    text = "pub(super) const " + sex + ": Bind = Bind {\n"
    for key in ("pelvis", "spine_02", "neck_01", "upperarm_l", "lowerarm_l", "hand_l", "thigh_l", "calf_l", "foot_l", "ball_l"):
        x, y, z = rig.data.bones[key].head_local
        text += f"    {key}: Vec3::new({x:.6f}, {z:.6f}, {-y:.6f}),\n"
    return text + "};\n"


rust = header + "use super::{Bind, Vec3};\n\n" + "\n".join(derive(k) for k in ("M", "F"))
(dest / "rest.rs").write_text(rust, "utf8", newline="\n")
(dest / "Controls.json").write_text(json.dumps(report, indent=2), "utf8")
print(report)
