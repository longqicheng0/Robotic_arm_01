"""Play joint commands in MuJoCo and check the TCP against the firmware's FK.

From simulation/ run .venv/bin/python fk_test.py. Add --once for one pass
or --headless to check all the poses without opening a window.
"""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import mujoco
import numpy as np


# Edit these joint targets in degrees. Both shoulder servos share one angle.
POSES_DEG = np.array([
    # Base, Shoulder, Elbow, Gripper
    [    0,        0,    90,      35],
    [   45,        0,    90,      35],
    [   45,       30,    90,      35],
    [   45,       30,    45,      35],
    [  -45,       30,    45,      35],
], dtype=float)

MOVE_SECONDS = 1.6
HOLD_SECONDS = 1.5
TOLERANCE_MM = 0.001
SIM_DIR = Path(__file__).resolve().parent
JOINTS = ("base_joint", "shoulder_joint", "elbow_joint", "gripper_joint")


def set_pose(model, data, degrees):
    """Set the four joint angles and return the world-space TCP in millimetres."""
    for name, radians in zip(JOINTS, np.deg2rad(degrees)):
        data.joint(name).qpos[0] = radians
    # Update the kinematic chain without letting gravity advance the simulation.
    mujoco.mj_forward(model, data)
    return data.site("TCP").xpos * 1000


def check_pose(index, xyz, expected):
    error = np.linalg.norm(xyz - expected)
    passed = error <= TOLERANCE_MM
    result = f"{'PASS' if passed else 'FAIL'}    FK error {error:.6f} mm"
    print(f"Pose {index + 1}  {POSES_DEG[index].tolist()} deg  "
          f"MuJoCo {xyz.round(3).tolist()} mm  C++ {expected.round(3).tolist()} mm  "
          f"{result}", flush=True)
    return passed, result


def play(model, data, expected, once):
    import mujoco.viewer

    start = POSES_DEG[0]
    set_pose(model, data, start)
    passed = True
    with mujoco.viewer.launch_passive(
        model, data, show_left_ui=False, show_right_ui=False
    ) as viewer:
        with viewer.lock():
            viewer.cam.lookat[:] = [0.17, 0, 0.22]
            viewer.cam.distance = 0.86
            viewer.cam.azimuth = 94
            viewer.cam.elevation = -33

        index = 0
        while viewer.is_running():
            target = POSES_DEG[index]
            duration = 0 if np.array_equal(start, target) else MOVE_SECONDS
            began = time.monotonic()
            result = None
            while viewer.is_running():
                frame = time.monotonic()
                elapsed = frame - began
                t = min(elapsed / duration, 1.0) if duration else 1.0
                # Smoothstep eases each joint into and out of the move.
                angles = start + (target - start) * (t * t * (3 - 2 * t))
                with viewer.lock():
                    xyz = set_pose(model, data, angles)
                if t == 1 and result is None:
                    ok, result = check_pose(index, xyz, expected[index])
                    passed &= ok

                base, shoulder, elbow, gripper = angles
                viewer.set_texts([
                    (mujoco.mjtFont.mjFONT_SHADOW, mujoco.mjtGridPos.mjGRID_TOPLEFT,
                     f"Pose {index + 1} / {len(POSES_DEG)}    {result or 'Moving'}\n"
                     f"TCP (mm)    X {xyz[0]:.1f}    Y {xyz[1]:.1f}    Z {xyz[2]:.1f}", ""),
                    (mujoco.mjtFont.mjFONT_SHADOW, mujoco.mjtGridPos.mjGRID_BOTTOMLEFT,
                     f"Degrees    Base {base:.1f}    Shoulder {shoulder:.1f}    "
                     f"Elbow {elbow:.1f}    Gripper {gripper:.1f}", ""),
                ])
                viewer.sync()
                if elapsed >= duration + HOLD_SECONDS:
                    break
                time.sleep(max(0, 1 / 60 - (time.monotonic() - frame)))

            start = target
            index = (index + 1) % len(POSES_DEG)
            if once and index == 0:
                break
    return passed


def firmware_fk(poses):
    """Compile the real C++ FK once per run and feed it the same degree commands."""
    source = SIM_DIR.parent / "main"
    with tempfile.TemporaryDirectory() as temp:
        build = Path(temp)
        # arm_config.h includes servo_config.h, which names an ESP32 UART.
        # Only the type and constant are needed for this desktop calculation.
        (build / "driver").mkdir()
        (build / "driver/uart.h").write_text("enum uart_port_t { UART_NUM_1 = 1 };\n")
        program = build / "fk"
        subprocess.run(
            ["c++", "-std=c++17", "-I", str(source), "-I", temp,
             str(source / "kinematics.cpp"), "-x", "c++", "-", "-o", str(program)],
            check=True, text=True, input=r"""
#include "arm_config.h"
#include "kinematics.h"
#include <cstdio>

int main() {
    arm::JointPositions joints{};
    auto& q = joints.jointDegrees;
    while (std::scanf("%f %f %f %f", &q[0], &q[1], &q[2], &q[3]) == 4) {
        const auto p = arm::forwardKinematics(joints, arm_config::kArmGeometry);
        std::printf("%.12g %.12g %.12g\n", p.xMeters, p.yMeters, p.zMeters);
    }
}
""")
        commands = "\n".join(" ".join(map(str, row)) for row in poses)
        result = subprocess.run([str(program)], input=commands, text=True,
                                stdout=subprocess.PIPE, check=True)
        return np.loadtxt(result.stdout.splitlines(), ndmin=2) * 1000


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="Close after the last pose")
    parser.add_argument("--headless", action="store_true", help="Check poses without animation")
    args = parser.parse_args()

    # macOS needs mjpython to run the viewer on the main thread. Invoke its
    # script through Python so virtual environment paths with spaces work.
    if sys.platform == "darwin" and not args.headless and "MJPYTHON_BIN" not in os.environ:
        launcher = Path(sys.executable).with_name("mjpython")
        os.execv(sys.executable, [sys.executable, str(launcher), *sys.argv])

    model = mujoco.MjModel.from_xml_path(str(SIM_DIR / "world.xml"))
    data = mujoco.MjData(model)
    if POSES_DEG.ndim != 2 or POSES_DEG.shape[1] != len(JOINTS) or not len(POSES_DEG):
        parser.error("Provide at least one pose with four joint angles.")
    for name, values in zip(JOINTS, POSES_DEG.T):
        low, high = np.rad2deg(model.joint(name).range)
        if not np.all((low <= values) & (values <= high)):
            parser.error(f"{name} must be between {low:g} and {high:g} degrees.")

    expected = firmware_fk(POSES_DEG)
    if args.headless:
        passed = True
        for index, angles in enumerate(POSES_DEG):
            ok, _ = check_pose(index, set_pose(model, data, angles), expected[index])
            passed &= ok
    else:
        passed = play(model, data, expected, args.once)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
