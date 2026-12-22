from pathlib import Path
import numpy as np
import mujoco
import mujoco.viewer

REPO_ROOT = Path(__file__).resolve().parent.parent
URDF_PATH = REPO_ROOT / "robotic_arm_scaled" / "urdf" / "generated" / "mujoco_arm_on_base.urdf"

WHEEL_BODIES = [
    "front_left_wheel",
    "front_right_wheel",
    "rear_left_wheel",
    "rear_right_wheel",
]
FINGER_BODIES = ["gripper_left_finger", "gripper_right_finger"]

# (nazwa, (low, high), effort_limit, kp, kv) — effort ściśle z URDF
ACTUATED_JOINTS = [
    ("base_x_joint",   (-10.0, 10.0),      50.0, 200.0, 30.0),
    ("base_y_joint",   (-10.0, 10.0),      50.0, 200.0, 30.0),
    ("base_yaw_joint", (-np.pi, np.pi),    20.0,  80.0, 12.0),
    ("arm_joint1",     (-1.5708, 0.7854),   0.8,  60.0,  6.0),
    ("arm_joint2",     (0.1745, 2.3562),    3.0, 160.0, 16.0),
    ("arm_joint3",     (-2.9671, 0.0),      0.85, 80.0,  8.0),
    ("arm_joint4",     (-1.5708, 1.5708),   0.15, 12.0,  1.2),
    ("arm_joint5",     (-1.5708, 1.5708),   0.4,  30.0,  3.0),
    ("arm_joint6",     (-1.5708, 1.5708),   0.3,  20.0,  2.0),
    ("gripper_joint",  (-0.1309, 0.6109),   0.3,  30.0,  2.5),
]

HOME_POSE = {
    "base_x_joint": 0.0,
    "base_y_joint": 0.0,
    "base_yaw_joint": 0.0,
    "arm_joint1": 0.0,
    "arm_joint2": 1.2,
    "arm_joint3": -1.5,
    "arm_joint4": 0.0,
    "arm_joint5": -0.8,
    "arm_joint6": 0.0,
    "gripper_joint": 0.4,
}


def build_model() -> tuple[mujoco.MjModel, mujoco.MjData]:
    if not URDF_PATH.exists():
        raise FileNotFoundError(f"Nie znaleziono URDF: {URDF_PATH}")

    spec = mujoco.MjSpec.from_file(str(URDF_PATH))
    spec.option.timestep = 0.002
    spec.option.integrator = mujoco.mjtIntegrator.mjINT_IMPLICITFAST
    spec.option.cone = mujoco.mjtCone.mjCONE_ELLIPTIC
    spec.option.impratio = 10.0
    spec.option.iterations = 20
    spec.option.ls_iterations = 20

    # 1. Wyłączenie kontaktu kół z podłogą (jazda na x, y, yaw)
    for wname in WHEEL_BODIES:
        for g in spec.body(wname).geoms:
            g.contype = 0
            g.conaffinity = 0

    # 2. Podwyższone tarcie na kolizjach palców chwytaka
    for fname in FINGER_BODIES:
        for g in spec.body(fname).geoms:
            if g.contype != 0 or g.conaffinity != 0:
                g.condim = 6
                g.friction = [1.5, 0.02, 0.005]

    # 3. Scena: światło, podłoga, stół (blat na z=0.30 m), kostka
    spec.worldbody.add_light(
        pos=[0.5, 0.0, 2.5],
        dir=[0.0, 0.0, -1.0],
        type=mujoco.mjtLightType.mjLIGHT_DIRECTIONAL,
    )
    spec.worldbody.add_geom(
        name="floor",
        type=mujoco.mjtGeom.mjGEOM_PLANE,
        size=[2.0, 2.0, 0.05],
        rgba=[0.82, 0.84, 0.86, 1.0],
    )
    spec.worldbody.add_geom(
        name="table",
        type=mujoco.mjtGeom.mjGEOM_BOX,
        pos=[0.52, 0.0, 0.15],
        size=[0.17, 0.30, 0.15],
        rgba=[0.72, 0.55, 0.38, 1.0],
    )

    cube = spec.worldbody.add_body(name="cube", pos=[0.44, 0.06, 0.32])
    cube.add_freejoint(name="cube_freejoint")
    cube.add_geom(
        name="cube_geom",
        type=mujoco.mjtGeom.mjGEOM_BOX,
        size=[0.02, 0.02, 0.02],
        mass=0.03,
        condim=6,
        friction=[1.5, 0.02, 0.005],
        rgba=[0.90, 0.20, 0.15, 1.0],
    )

    # 4. Kamery (MuJoCo: oś patrzenia to lokalne -Z)
    spec.body("arm_link6").add_camera(
        name="wrist_cam",
        pos=[-0.04, 0.0, 0.07],
        xyaxes=[0.0, -1.0, 0.0, 0.405, 0.0, 0.914],
        fovy=60.0,
    )
    spec.worldbody.add_camera(
        name="overview_cam",
        pos=[0.95, -0.65, 0.85],
        xyaxes=[0.810, 0.586, 0.0, -0.331, 0.458, 0.824],
        fovy=55.0,
    )

    # 5. Siłowniki pozycyjne z limitami effort z URDF
    for jname, ctrl_range, effort, kp, kv in ACTUATED_JOINTS:
        act = spec.add_actuator(
            name=jname,
            target=jname,
            trntype=mujoco.mjtTrn.mjTRN_JOINT,
        )
        act.gaintype = mujoco.mjtGain.mjGAIN_FIXED
        act.biastype = mujoco.mjtBias.mjBIAS_AFFINE
        act.gainprm[0] = kp
        act.biasprm[1] = -kp
        act.biasprm[2] = -kv
        act.forcelimited = True
        act.forcerange = [-effort, effort]
        act.ctrllimited = True
        act.ctrlrange = [ctrl_range[0], ctrl_range[1]]

    # 6. Weryfikacja / ewentualne dodanie ograniczenia mimic dla palców
    has_mimic = any(
        e.type == mujoco.mjtEq.mjEQ_JOINT
        and {e.name1, e.name2} == {"gripper_mimic_joint", "gripper_joint"}
        for e in spec.equalities
    )
    if not has_mimic:
        print("Brak equality z URDF — dodaję ręcznie.")
        eq = spec.add_equality(
            type=mujoco.mjtEq.mjEQ_JOINT,
            name1="gripper_mimic_joint",
            name2="gripper_joint",
        )
        eq.data[:5] = [0.0, 1.0, 0.0, 0.0, 0.0]

    model = spec.compile()

    # Twardsze sprzężenie mimic oraz stabilniejszy kontakt chwytak-kostka
    for i in range(model.neq):
        if model.eq_type[i] == mujoco.mjtEq.mjEQ_JOINT:
            model.eq_solref[i] = [0.005, 1.0]

    grasp_body_ids = {model.body(n).id for n in (*FINGER_BODIES, "cube")}
    for gid in range(model.ngeom):
        if model.geom_bodyid[gid] in grasp_body_ids and (
            model.geom_contype[gid] != 0 or model.geom_conaffinity[gid] != 0
        ):
            model.geom_solref[gid] = [0.01, 1.0]

    data = mujoco.MjData(model)

    # 7. Ustawienie pozy startowej
    for jname, val in HOME_POSE.items():
        qpos_adr = model.joint(jname).qposadr[0]
        act_id = model.actuator(jname).id
        data.qpos[qpos_adr] = val
        data.ctrl[act_id] = val
    data.qpos[model.joint("gripper_mimic_joint").qposadr[0]] = HOME_POSE["gripper_joint"]
    mujoco.mj_forward(model, data)

    print(f"model.nu = {model.nu} | model.nq = {model.nq} | model.neq = {model.neq}")
    for i in range(model.neq):
        if model.eq_type[i] == mujoco.mjtEq.mjEQ_JOINT:
            j1 = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_JOINT, model.eq_obj1id[i])
            j2 = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_JOINT, model.eq_obj2id[i])
            print(f"  equality[{i}]: {j1} <-> {j2} | polycoef={model.eq_data[i, :5]}")

    return model, data


if __name__ == "__main__":
    model, data = build_model()
    mujoco.viewer.launch(model, data)
