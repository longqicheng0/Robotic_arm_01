# Robotic arm · Progress

**RoArm-M2-S** · 24 Dec 2026 · Firmware `afe8ea8` · [Project overview](README.md) · [Full roadmap](LEARNING_ROADMAP.md)

**The ESP32 code commands one fixed pose at 50 Hz.** A separate model predicts the tool position. The control loop never reads the servos to check whether the arm reached the target.

| ESP32 build | Tests on the computer | Physical arm |
| --- | --- | --- |
| ✅ Passed · ESP-IDF 5.5.6 | ✅ Passed · math and simulated writes | 🟠 Unverified · boot, feedback and motion |

## One pose, two paths

```mermaid
flowchart LR
    accTitle: Default pose in the firmware and in a separate model check
    accDescr: The motion task limits four joint commands and sends five servo targets every 20 milliseconds. The separate model predicts tool position. Physical motion remains unverified.
    pose(["Default pose"])
    subgraph fw["ESP32 · Every 20 ms"]
        limits["Limit 4 joints"] --> send["Send 5 targets"]
    end
    subgraph math["Separate model check"]
        fk["Forward kinematics"] --> xyz["Predicted XYZ"]
    end
    pose --> limits
    pose --> fk
    send -.-> observed["Motion unverified"]

    classDef input fill:#253752,stroke:#253752,color:#fff
    classDef firmware fill:#dbeafe,stroke:#3675c8,color:#123666
    classDef model fill:#d1faed,stroke:#178369,color:#094c3e
    classDef pending fill:#fff2cf,stroke:#b77912,stroke-dasharray:5 3,color:#744208
    class pose input
    class limits,send firmware
    class fk,xyz model
    class observed pending
    style fw fill:transparent,stroke:#648ec6
    style math fill:transparent,stroke:#399982
```

**Two servos drive the shoulder**, so four joint angles become five targets. The model uses only the base, shoulder and elbow angles. Gripper opening does not change its prediction.

> **Next milestone** · Save the temporary tests in the repo so one command can check the joint limits, servo packets and tool position without connecting the arm.

## Roadmap · 2 phases underway, 6 planned

| Phase | Status | Next demonstration |
| --- | --- | --- |
| **01 · [ESP32 control](main/motion_task.cpp)** | 🔵 Fixed pose | Accept a new target, reject stale commands and report failed writes. |
| **02 · [Forward kinematics](main/kinematics.cpp)** | 🔵 Position only | Compare predicted and measured tool positions in a documented frame. |
| 03 · Inverse kinematics | ⚪ Planned | Find joint angles for a target and check the result with the forward model. |
| 04 · MuJoCo | ⚪ Planned | Match simulated poses to the same reference positions. |
| 05 · Trajectories | ⚪ Planned | Move smoothly between two poses in simulation within joint and speed limits. |
| 06 · Jetson and ROS 2 | ⚪ Planned | Send a command and receive measured state and faults. |
| 07 · Computer vision | ⚪ Planned | Locate an object in the arm’s coordinate frame and report confidence. |
| 08 · Reinforcement learning | ⚪ Planned | Beat a baseline controller in unseen simulated conditions. |

<details>
<summary><strong>What passed on 24 Dec?</strong> Build, test results and example pose</summary>

- **Build** · ESP-IDF 5.5.6 built the ESP32 image with the component manager disabled. [CMake](main/CMakeLists.txt) compiles the forward model into the component library. The final image omits it because the firmware never calls it.
- **Roadmap dates** · The roadmap’s 10 Nov checkpoint predates the forward model. The first implementation landed on 11 Nov (`53d81d3`) and a correction followed on 13 Nov (`afe8ea8`).
- **Joint control** · Temporary host tests checked [angle clamping and rate limits](main/arm_control.cpp). A simulated write failure left the stored command unchanged.
- **Servo packets** · Three simulated cycles produced identical 43-byte writes with the expected checksum, [IDs 11–15 and target positions](main/servo_config.h). These checks used stand-ins for UART and FreeRTOS.
- **Tool position** · Five inputs matched reference calculations within 0.000001 m per axis. For the [default pose](main/arm_config.h) of 0° base, 0° shoulder, 90° elbow and 90° gripper, the model gives **(310.15, 0, 359.88) mm**. This checks arithmetic. Physical accuracy is unknown.

</details>

<details>
<summary><strong>What still separates this from live control?</strong> Input, feedback and faults</summary>

- **Input** · The [command task](main/command_task.cpp) is empty. The [motion task](main/motion_task.cpp) starts with identical current and target angles and never changes the target.
- **Feedback** · The [driver](main/joint_driver.cpp) can request a position. The loop stores the last successful write and never calls the read function.
- **Faults** · The loop tries again on the next tick after a failed write. It has no fault state, command timeout or stop interlock.
- **Hardware** · Flashing, boot, servo replies, calibration and observed motion each need separate evidence. See the [Phase 1 criteria](LEARNING_ROADMAP.md#phase-1--code-refactoring-and-control-foundation-hardening).

</details>

<!-- Refresh the date, firmware revision, diagram and affected rows when behavior or verification changes. Use the roadmap for phase criteria. Keep computer tests and physical observations separate. -->
