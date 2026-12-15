---
name: robot-safety
description: Safety procedure before running anything that can move real hardware (the arm, the Mecanum base, servos, motors). Use before running teleoperation, policy rollouts or evaluation on the robot, calibration, ROS 2 or Nav2 commands that drive the base, servo or motor scripts, or any command whose effect on the hardware you are not sure about.
---

# Robot safety

Commands that move real hardware need **explicit approval from a human every time**. Approval for one command does not cover the next one, and approval earlier in the session does not cover a changed command.

## Before running the command

1. **Decide whether it can move hardware.** If you are not sure, treat it as if it can. Reading sensors, listing devices or running in simulation does not move hardware. Sending positions, torques or velocities, enabling torque, calibrating, teleoperating and running a policy on the robot do.
2. **Stop and ask.** Show the user:
   - the exact command,
   - what will move (arm, base or both) and what motion you expect,
   - how to stop it (E-stop, Ctrl+C, the ROS command that stops the base).
3. **Ask the user to confirm** that:
   - the E-stop is within reach,
   - the marked work zone is clear of people and objects,
   - a human is watching the robot for the whole run.
4. Run the command only after the user explicitly approves it.

## While and after running

- Prefer the slowest speed and the shortest run that tests what you need.
- If the command fails, errors or behaves unexpectedly, **do not retry it automatically**. Report what happened and ask before trying again.
- Never disable or work around safety limits, torque limits or E-stop handling to make something work.
- If a policy rollout behaves dangerously, tell the user to press the E-stop first and debug afterwards.

## Never

- Run hardware commands in the background, in a loop or on a schedule.
- Start hardware commands from a subagent or script you have not shown the user.
- Assume the robot is in a safe pose. Ask.
