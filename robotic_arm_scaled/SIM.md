# Punkt startowy do symulacji

Tu jest wszystko, czego symulator potrzebuje od opisu robota. **Samej symulacji tu nie ma**, to zadanie zespołu symulacji.

```
symulator ── /clock, /joint_states ──> sim.launch.py ── /tf, /tf_static, /robot_description ──> reszta ROS-a
```

## Gotowe

| Co | Gdzie |
|---|---|
| model do MuJoCo: ramię + baza + LiDAR | `urdf/generated/mujoco_arm_on_base.urdf` |
| model do MuJoCo: samo ramię | `urdf/generated/mujoco_arm.urdf` |
| TF z czasem symulacji | `ros2 launch robotic_arm_scaled sim.launch.py` |

Argumenty launchera: `rviz:=true` i `with_base:=false` (samo ramię).

```python
import mujoco
model = mujoco.MjModel.from_xml_path('robotic_arm_scaled/urdf/generated/mujoco_arm_on_base.urdf')
```

## Co symulator ma publikować

| Temat | Typ | Uwagi |
|---|---|---|
| `/clock` | `rosgraph_msgs/Clock` | czas symulacji |
| `/joint_states` | `sensor_msgs/JointState` | stempel z czasu symulacji, radiany i metry |

Nazwy w `/joint_states`:

- **ramię:** `arm_joint1` … `arm_joint6`, `gripper_joint`
- **baza:** `base_x_joint`, `base_y_joint`, `base_yaw_joint`
- **koła:** `front_left_wheel_joint`, `front_right_wheel_joint`, `rear_left_wheel_joint`, `rear_right_wheel_joint`

Brak którejkolwiek nazwy oznacza brak odpowiadającej jej ramki w TF. `gripper_mimic_joint` pomijamy, liczy się sam.

## TF

`odom → base_footprint → base_link → arm_base_link → … → arm_tcp`, a obok `base_link → lidar_mount → lidar_link`.

```bash
ros2 run tf2_ros tf2_echo odom arm_tcp
```

- **Nie publikujcie `odom → base_footprint` drugi raz.** W symulacji robi to launcher z przegubów bazy. Na prawdziwym robocie zrobi to odometria, dlatego tam używamy `tf.launch.py demo:=false`.
- Skan LiDAR-a publikujcie w ramce `lidar_link`, pozycję chwytaka czytajcie z `arm_tcp`.

## Do zrobienia po stronie symulacji

1. Scena: podłoga, stół, obiekt, światło.
2. Siłowniki. Model nie ma żadnych, limity momentu są w URDF (`effort`).
3. Sprzężenie palców. MuJoCo pomija `mimic` z URDF, więc trzeba dodać `equality` między `gripper_joint` i `gripper_mimic_joint`.
4. Kontakt kół z podłogą: **wyłączyć**, gdy baza jeździ na przegubach x, y i yaw. Inaczej koła będą ją hamować.
5. Kamera. Nie ma jej w URDF, bo nie wybraliśmy miejsca. Proponowane: nadgarstek, rodzic `arm_link6`.
6. Most do ROS-a, który publikuje oba tematy z tabeli wyżej.
7. Chwytanie (mink) i eksport do LeRobotDataset.

## Co sprawdzono

- TF z launchera i pozycje z MuJoCo są identyczne w 5 losowych pozach całego robota.
- W pozach `home` i `work` nic ze sobą nie koliduje.
- Ramię utrzymuje pozy `home`, `work` i pełny wysięg przez 4 s w limitach momentu z URDF, bez ładunku.

Nie sprawdzano Gazebo ani chwytania.

## Ograniczenia modelu

- Baza to proste bryły: 4,4 kg (zważone 4,15–4,65 kg) i rozstaw kół 22,3 cm. Położenie środka masy jest założone.
- Kolizje to otoczki wypukłe. Silniki wystające poza wydruk nie mają kolizji.
- Tłumienie i tarcie przegubów (`dynamics`) to wartości startowe, nie pomiar.
- Nie ma ugięcia wydruku, luzów ani gubienia kroków.

## Ponowne wygenerowanie modeli

Po zmianie xacro, z katalogu głównego repo, ze zbudowanym i załadowanym pakietem:

```bash
X=robotic_arm_scaled/urdf/robotic_arm_scaled.urdf.xacro; G=robotic_arm_scaled/urdf/generated
xacro $X > $G/robotic_arm_scaled.urdf
xacro $X with_base:=true > $G/robotic_arm_scaled_on_base.urdf
xacro $X mujoco:=true mesh_root:=../.. > $G/mujoco_arm.urdf
xacro $X with_base:=true planar_base:=true mujoco:=true mesh_root:=../.. > $G/mujoco_arm_on_base.urdf
```
