"""Retarget the civilian jog on each immutable human rig; keep hand/gear acting from its own walk."""

from math import cos, pi, sin, sqrt, tau

import numpy as np
from mathutils import Matrix, Vector

from regiment_rig import node_matrices, quaternion, source_keys, xyzw


DURATION = 20/30
STANCE = .30
UP = Vector((0, 1, 0))
FORWARD = Vector((0, 0, 1))
SIDES = ("L", "R")


def stride(phase, speed):
    travel = DURATION*speed
    half = .5*travel*STANCE
    if phase <= STANCE:
        return half-travel*phase, 0.
    swing = (phase-STANCE)/(1-STANCE)
    arch = max(0., sin(pi*swing))
    roll = travel*(1-STANCE)*sin(tau*swing)/tau*(1-arch)**4
    return -half*cos(pi*swing)-roll, .078*arch**.88


def clip_duration(glb, clip):
    action = next(a for a in glb.document["animations"] if a["name"] == clip)
    return max(float(glb.array(s["input"])[-1, 0]) for s in action["samplers"])


class Skin:
    """Original sole material points, evaluated with the shipped glTF bindings."""
    def __init__(self, glb):
        doc = glb.document
        self.glb = glb
        self.joints = doc["skins"][0]["joints"]
        self.names = {doc["nodes"][i]["name"]: i for i in self.joints}
        self.names_by_id = {i: n for n, i in self.names.items()}
        self.parents = node_matrices(doc)[1]
        accessor = glb.source_accessors[doc["skins"][0]["inverseBindMatrices"]]
        self.inverse = np.frombuffer(glb.view(accessor["bufferView"]), dtype="<f4",
                                     count=len(self.joints)*16, offset=accessor.get("byteOffset",0)).reshape(-1,4,4).transpose(0,2,1)
        self.bind = {j: Matrix(np.linalg.inv(m)) for j,m in zip(self.joints,self.inverse,strict=True)}
        part, = doc["meshes"][0]["primitives"]
        attrs = part["attributes"]
        n = part["extras"]["empireFrontVertices"]
        xyz = glb.array(attrs["POSITION"])[:n]
        ids = glb.array(attrs["JOINTS_0"])[:n]
        weights = glb.array(attrs["WEIGHTS_0"])[:n]
        weights = weights/weights.sum(1)[:,None]
        names = np.array([self.names_by_id[j] for j in self.joints])[ids[np.arange(n), weights.argmax(1)]]
        staff = xyz[names=="WorkTool"]
        self.staff = np.c_[staff,np.ones(len(staff))] @ self.inverse[self.joints.index(self.names["WorkTool"])].T
        self.soles = {}
        for side in SIDES:
            sole, = np.where(np.isin(names, [f"Toes.{side}", f"Foot.{side}", f"Shin.{side}"]) & (xyz[:,1]<.080))
            points, where = np.unique(xyz[sole],axis=0,return_index=True)
            ids_, weights_ = ids[sole[where]], weights[sole[where]]
            patch = points[:,1] < min(points[:,1])+.012
            hom = np.c_[points,np.ones(len(points))]
            local = np.einsum("pvij,pj->pvi", self.inverse[ids_], hom)*weights_[:,:,None]
            self.soles[side] = (local, ids_, patch, points[patch].mean(0))

    def sample(self, pose, side):
        local, ids, patch, _ = self.soles[side]
        mats = np.array([pose.world[i] for i in self.joints])
        xyz = np.einsum("pvij,pvj->pi", mats[ids], local)
        return float(xyz[:,1].min()), xyz[patch].mean(0)

    def home(self, name):
        return self.bind[self.names[name]]


class Pose:
    def __init__(self, skin, keys):
        self.skin, self.keys = skin, keys
        self.update()

    def update(self):
        self.world, _ = node_matrices(self.skin.glb.document,self.keys)

    def at(self, name):
        return self.world[self.skin.names[name]]

    def orient(self, name, world_q):
        node = self.skin.names[name]
        parent = self.skin.parents[node]
        self.keys[node]["rotation"] = xyzw(self.world[parent].to_quaternion().inverted() @ world_q)
        self.update()

    def delta(self, name, shift):
        node = self.skin.names[name]
        parent = self.skin.parents[node]
        actual = Vector(self.keys[node]["translation"])
        self.keys[node]["translation"] = tuple(actual+self.world[parent].to_3x3().inverted()@shift)
        self.update()

    def raise_carried_staff(self, height):
        # Flex the arm around its existing elbow plane. Both palm orientation and
        # the separate WorkTool grip are preserved, not slid along the pole.
        arm, fore, hand = "Arm.R", "Fore.R", "Hand.R"
        shoulder, elbow, grip = [self.at(n).translation for n in (arm,fore,hand)]
        wrist = self.at(hand).to_quaternion()
        target = grip+UP*height
        upper,lower = elbow-shoulder,grip-elbow
        a,b = upper.length,lower.length
        ray = (target-shoulder).normalized()
        span = min((target-shoulder).length,a+b-.0001)
        reach = (a*a+span*span-b*b)/(2*span)
        pole = (upper-ray*upper.dot(ray)).normalized()
        bend = ray*reach+pole*sqrt(max(0.,a*a-reach*reach))
        self.orient(arm,upper.rotation_difference(bend)@self.at(arm).to_quaternion())
        old = self.at(hand).translation-self.at(fore).translation
        self.orient(fore,old.rotation_difference(ray*span-bend)@self.at(fore).to_quaternion())
        self.orient(hand,wrist)

    def leg(self, side, target):
        thigh, shin, foot, toes = [f"{joint}.{side}" for joint in ("Thigh","Shin","Foot","Toes")]
        hip, knee, ankle = [self.at(n).translation for n in (thigh,shin,foot)]
        upper, lower = knee-hip, ankle-knee
        a, b = upper.length, lower.length
        ray = (target-hip).normalized()
        span = max(abs(a-b)+.0001,min(a+b-.0001,(target-hip).length))
        reach = (a*a + span*span - b*b)/(2*span)
        pole = (FORWARD-ray*ray.dot(FORWARD)).normalized()
        new_upper = ray*reach + pole*sqrt(max(0., a*a-reach*reach))
        self.orient(thigh, upper.rotation_difference(new_upper)@self.at(thigh).to_quaternion())
        old_lower = self.at(foot).translation-self.at(shin).translation
        self.orient(shin, old_lower.rotation_difference(ray*span-new_upper)@self.at(shin).to_quaternion())
        for n in (foot,toes):
            self.orient(n,self.skin.home(n).to_quaternion())


def jog_frames(glb, donor, speed, ticks, *, carries_standard):
    skin = Skin(glb)
    native = clip_duration(glb, "walk")
    village = donor is not None
    source_names = ({n["name"]:i for i,n in enumerate(donor.document["nodes"])} if village else {})
    donor_duration = clip_duration(donor,"walk") if village else None
    rows = []
    for seconds in ticks:
        phase = float(seconds)/DURATION
        if abs(phase-1) < 1e-5:
            phase = 0.
        keys = source_keys(glb, "walk", phase*native)
        # Worker and standard bearer genuinely inherit their matched villager's new
        # pelvic turn, torso carriage and limb phases. Keep the original animated
        # shoulder/tool chain so the carried pick and staff stay seated in the palms.
        if village:
            src = source_keys(donor,"walk",phase*donor_duration)
            for name in ("Pelvis","Spine","Chest",*(f"{j}.{s}" for s in SIDES for j in ("Thigh","Shin","Foot","Toes"))):
                keys[skin.names[name]]["rotation"] = src[source_names[name]]["rotation"]
        pose = Pose(skin,keys)
        aims, limits = {}, []
        for side in SIDES:
            foot = f"Foot.{side}"
            thigh, shin = [f"{j}.{side}" for j in ("Thigh","Shin")]
            back, lift = stride((phase+(.5 if side=="L" else 0))%1, speed)
            target = skin.home(foot).translation + FORWARD*back + UP*lift
            aims[side] = (target,back,lift)
            hip = pose.at(thigh).translation
            d = hip-target
            reach = ((pose.at(shin).translation-hip).length
                     +(pose.at(foot).translation-pose.at(shin).translation).length-.004)
            limits.append(pose.at("Root").translation.y + sqrt(max(0.,reach*reach-d.x*d.x-d.z*d.z))-d.y)
        bob = .006*(1-cos(2*tau*(phase-STANCE/2)))
        rows.append((pose,aims,min(limits),bob))
    base = min(limit-bob for _,_,limit,bob in rows)
    for pose, aims, _, bob in rows:
        pose.delta("Root", UP*(base+bob-pose.at("Root").translation.y))
        for side, (target,back,lift) in aims.items():
            foot = f"Foot.{side}"
            pose.leg(side,target)
            # Solve for *skinned sole points*, not the ankle pivot. The folded boot
            # mixes in shin weights; adjust height and contact-center drift in XYZ.
            for _ in range(3):
                floor, center = skin.sample(pose, side)
                rest = skin.soles[side][3]
                error = Vector((rest[0]-center[0], lift-floor, rest[2]+back-center[2]))
                pose.leg(side,pose.at(foot).translation+error)
    clearance = 0.
    if carries_standard:
        floor = min(float((skin.staff @ np.asarray(pose.at("WorkTool")).T)[:,1].min()) for pose,_,_,_ in rows)
        clearance = max(0.,.012-floor)
    for pose,_,_,_ in rows:
        if clearance:
            pose.raise_carried_staff(clearance)
        yield pose.keys
