// Form Study V2 · game_rig.py. Rest landmarks in metres, +Y up, +Z forward.
use super::{Bind, Vec3};

pub(super) const M: Bind = Bind {
    pelvis: Vec3::new(0.000000, 0.961098, 0.005826),
    spine_02: Vec3::new(0.000000, 1.119377, -0.016841),
    neck_01: Vec3::new(0.000000, 1.520872, 0.012133),
    upperarm_l: Vec3::new(0.193878, 1.427859, 0.020064),
    lowerarm_l: Vec3::new(0.364788, 1.231919, 0.019062),
    hand_l: Vec3::new(0.500151, 1.102969, 0.210862),
    thigh_l: Vec3::new(0.111510, 0.954271, -0.004761),
    calf_l: Vec3::new(0.154026, 0.516615, 0.029883),
    foot_l: Vec3::new(0.199867, 0.073506, 0.015811),
    ball_l: Vec3::new(0.203031, 0.008268, 0.145982),
};

pub(super) const F: Bind = Bind {
    pelvis: Vec3::new(0.000000, 0.877004, 0.023097),
    spine_02: Vec3::new(0.000000, 1.011974, -0.000687),
    neck_01: Vec3::new(0.000000, 1.409049, -0.001123),
    upperarm_l: Vec3::new(0.160086, 1.326235, 0.020866),
    lowerarm_l: Vec3::new(0.325632, 1.144834, 0.023869),
    hand_l: Vec3::new(0.440986, 1.020448, 0.169151),
    thigh_l: Vec3::new(0.098031, 0.862059, 0.019302),
    calf_l: Vec3::new(0.140300, 0.468732, 0.049396),
    foot_l: Vec3::new(0.172342, 0.071391, 0.027034),
    ball_l: Vec3::new(0.178852, 0.011201, 0.139395),
};
