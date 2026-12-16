# momo_teleop

Keyboard teleoperation for ROS 2 Lyrical. Publishes `geometry_msgs/msg/Twist` on `/cmd_vel` at about 10 Hz.

| Key | Action |
|-----|--------|
| W / S | forward / backward |
| A / D | rotate left / right |
| X | stop |
| Q | quit |

The last command stays active until another key is pressed.

## Build

```bash
source /opt/ros/lyrical/setup.bash
cd ~/student_group_ws
colcon build
```

## Run

In every new terminal:

```bash
source /opt/ros/lyrical/setup.bash
source ~/student_group_ws/install/setup.bash
```

Start Turtlesim and teleoperation, then press the keys in this terminal (not in the Turtlesim window):

```bash
ros2 launch momo_teleop teleop.launch.py
```

The launch file remaps Turtlesim's `/turtle1/cmd_vel` to `/cmd_vel`.
To remap the teleop node instead, with Turtlesim started separately:

```bash
ros2 run momo_teleop teleop_node --ros-args -r /cmd_vel:=/turtle1/cmd_vel
```

## Record a bag

While the launch file is running, record 30 seconds from a second terminal:

```bash
cd ~/student_group_ws
timeout --foreground -s INT 30 ros2 bag record --topics /cmd_vel /turtle1/pose -o momo_bag
ros2 bag info momo_bag
```

The output folder must not exist yet, so use a new name for each recording.

## RViz2 on WSL2

RViz2 needs X11 instead of Wayland:

```bash
QT_QPA_PLATFORM=xcb rviz2
```
