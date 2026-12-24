# Robotic_arm_01

`Robotic_arm_01` is a learning-first robotic arm platform built around the Waveshare RoArm-M2-S. The project is growing from ESP32 servo control into a complete manipulation stack with kinematics, MuJoCo simulation, trajectory planning, Jetson-based perception, ROS 2, neural networks, and reinforcement learning.

The project deliberately develops one dependable layer at a time. Low-level motion and safety come before autonomous behavior on physical hardware.

## Current repository status

**The ESP32 firmware commands one fixed joint pose at 50 Hz.** Position-only forward kinematics (FK) is implemented separately. The motion task does not call it or read servo positions.

### What runs on the ESP32

1. [`app_main.cpp`](main/app_main.cpp) initializes UART1 at 1 Mbps on GPIO18 (RX) and GPIO19 (TX), then starts the FreeRTOS motion task.
2. [`motion_task.cpp`](main/motion_task.cpp) initializes both the current and target angles to the [configured defaults](main/arm_config.h) of **0° base, 0° shoulder, 90° elbow, and 90° gripper**. No command source changes the target.
3. Every 20 ms, [`arm_control.cpp`](main/arm_control.cpp) clamps targets and limits the change per joint. [`joint_driver.cpp`](main/joint_driver.cpp) maps the four angles to five ST3215 positions using [per-servo calibration](main/servo_config.h) and sends one synchronized write.

The task tracks the last successfully transmitted command. The driver also supports ping, individual writes, and position reads, but the task never checks whether the servos reached the target. A failed write leaves the stored angles unchanged, and the task tries again on the next cycle without entering a fault state.

### Forward kinematics

[`arm::forwardKinematics()`](main/kinematics.cpp) converts base, shoulder, and elbow angles in degrees to tool position `(x, y, z)` in metres. The model ignores gripper opening and does not compute orientation. [CMake](main/CMakeLists.txt) compiles the function into the ESP-IDF component library. The linker omits it from the firmware image because nothing calls it.

For the default angles and [`kArmGeometry`](main/arm_config.h), the model predicts **`(0.31015, 0, 0.35988) m`**. Physical calibration and agreement with the arm remain unverified.

### Verification and gaps

- A clean ESP-IDF v5.5.6 build passed on December 24, 2026. Temporary host tests checked five FK inputs, joint limits, rate limiting, and repeated synchronized writes with simulated UART and FreeRTOS calls. The repository has no automated test suite yet.
- Flashing, boot, servo responses, and physical motion remain unverified for this firmware.
- The command task is empty. Live input, stale-command handling, safety interlocks, inverse kinematics (IK), and trajectory planning remain open.
- MuJoCo, Jetson, ROS 2, vision, neural networks, and reinforcement learning are planned.

## Target architecture

```text
MuJoCo / operator / planner / learned policy
                    |
          validated robot command
                    v
Jetson: perception, planning, ROS 2, AI inference
                    |
       bounded command + robot state interface
                    v
ESP32: validation, joint limits, motion timing,
       ST3215 communication, low-level safety
                    |
                    v
             physical robotic arm
```

Simulation and physical hardware should expose consistent robot command and state concepts so higher-level code can change backends without changing the robot mathematics. Kinematics, geometry, and trajectory math should remain independent of ESP-IDF, ROS 2, MuJoCo, and any particular transport.

## Development sequence

1. Add repeatable firmware tests, live joint commands, and fault handling.
2. Document the FK coordinate frames and validate the model against reference poses and physical measurements.
3. Implement inverse kinematics (IK).
4. Build and validate a MuJoCo physics model.
5. Add smooth joint-space and Cartesian trajectory planning.
6. Integrate a Jetson computer and ROS 2 while retaining the ESP32 for low-level control.
7. Add computer vision and neural-network perception.
8. Train manipulation policies with reinforcement learning in simulation, then consider guarded physical deployment.

See [LEARNING_ROADMAP.md](LEARNING_ROADMAP.md) for phase goals, prerequisites, safety gates, and completion criteria. Its FK status predates the position implementation.

## Design principles

- Keep the code minimal, readable, modular, and testable.
- Prefer small, explicit data flows over hidden state.
- Use fixed-size data and deterministic control paths in firmware.
- Check inputs, communication results, and state transitions.
- Keep core robot mathematics independent of hardware and frameworks.
- Avoid premature abstraction and unnecessary dependencies.
- Make simulation and hardware follow the same command/state contract.
- Validate commands and establish safe failure behavior before autonomous hardware control.

## Hardware control model

The arm has four logical joints but five physical actuators because the shoulder uses two servos. All ST3215 servos share one serial bus and are addressed by ID rather than by their daisy-chain position.

| Servo | Bus ID |
|---|---:|
| Base | 11 |
| Shoulder A | 12 |
| Shoulder B | 13 |
| Elbow | 14 |
| Gripper | 15 |

The documented power source is 12 V, 5 A (60 W). Treat physical power-up and motion as separate safety-sensitive steps; a successful build is not permission to energize the arm.

## Build

From the repository root with ESP-IDF v5.5.6 activated, run

```sh
idf.py build
```

If the checkout has moved, choose a fresh build directory with `idf.py -B build/esp32 build` to avoid reusing a CMake cache that points to the old path.

Flashing, monitoring, bus communication, and physical motion must each be verified separately. Do not deploy autonomous commands to the arm until the safety criteria in the roadmap are met.

## References

- [Waveshare ST3215 documentation](https://docs.waveshare.com/ST3215_Servo)
- [Waveshare ST3215 serial command examples](https://docs.waveshare.com/ST3215_Servo/Serial-Debugging-Tool-Use)
- [ESP-IDF UART API](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/peripherals/uart.html)
- [ESP-IDF FreeRTOS overview](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/system/freertos_idf.html)
