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

`odom → base_x_link → base_y_link → base_footprint → base_link → arm_base_link → … → arm_tcp`, a obok `base_link → lidar_mount → lidar_link`.

```bash
ros2 run tf2_ros tf2_echo odom arm_tcp
```

- W symulacji jedynym źródłem transformacji `odom → base_footprint` jest `robot_state_publisher` uruchamiany przez launcher. Składa się ona z trzech przegubów bazy. Na prawdziwym robocie publikuje ją odometria, dlatego tam używamy `tf.launch.py demo:=false`.
- Skan LiDAR-a publikujcie w ramce `lidar_link`, pozycję chwytaka czytajcie z `arm_tcp`.

## Do zrobienia po stronie symulacji

1. Scena: podłoga, stół, obiekt, światło.
2. Siłowniki. Model nie ma żadnych, limity momentu są w URDF (`effort`).
3. Sprzężenie palców. MuJoCo pomija `mimic` z URDF, więc trzeba dodać `equality` między `gripper_joint` i `gripper_mimic_joint`.
4. Kontakt kół z podłogą: **wyłączyć**, gdy baza jeździ na przegubach x, y i yaw. Inaczej koła będą ją hamować.
5. Kamera. Nie ma jej w URDF, bo nie wybraliśmy miejsca. Proponowane: nadgarstek, rodzic `arm_link6`.
6. [Most MuJoCo–ROS 2](#most-mujocoros-2).
7. Chwytanie (mink) i eksport do LeRobotDataset.

### Most MuJoCo–ROS 2

Zaimplementuj uruchamialny most, który przekazuje do ROS 2 czas i pozycje przegubów symulowanego ramienia na bazie Mecanum. Użyj [modelu ramienia z bazą](urdf/generated/mujoco_arm_on_base.urdf). Most odczytuje czas i pozycje z MuJoCo i publikuje `/clock` oraz `/joint_states` zgodnie z [tabelą tematów i listą przegubów](#co-symulator-ma-publikować).

Do uruchomienia potrzebne są MuJoCo, ROS 2 z pakietami `rosgraph_msgs` i `sensor_msgs` oraz zbudowany i załadowany pakiet `robotic_arm_scaled` z jego zależnościami. W implementacji w Pythonie użyj `mujoco` i `rclpy`. Do ręcznego odbioru potrzebny jest też `tf2_ros`.

Po uruchomieniu mostu z [istniejącym launcherem](launch/sim.launch.py) w trybie `with_base:=true` pozycja robota w ROS 2 ma odpowiadać pozycji w MuJoCo. Launcher włącza `use_sim_time` i uruchamia `robot_state_publisher`, który publikuje `/tf`, `/tf_static` oraz `/robot_description`.

#### Kryteria akceptacji

- Podczas działania symulacji czas w `/clock` postępuje. `header.stamp` w `/joint_states` odpowiada czasowi symulacji odczytanemu dla publikowanych pozycji i pochodzi z tego samego zegara co `/clock`.
- W każdej wiadomości `/joint_states` tablice `name` i `position` mają po 14 elementów. `name` zawiera wszystkie nazwy z listy po jednym razie, bez `gripper_mimic_joint`. `position[i]` zawiera pozycję przegubu `name[i]` z MuJoCo. Pozycje `base_x_joint` i `base_y_joint` są w metrach, a pozostałe pozycje w radianach.
- TF udostępnia ścieżkę od `odom` do `arm_tcp`. `robot_state_publisher` jest jedynym nadawcą transformacji składających się na `odom → base_footprint`.

#### Odbiór ręczny po implementacji

1. W osobnej domenie ROS 2 uruchom most z modelem ramienia na bazie, a w drugim terminalu uruchom `ros2 launch robotic_arm_scaled sim.launch.py with_base:=true`. Używaj tego samego `ROS_DOMAIN_ID` we wszystkich terminalach używanych do odbioru.
2. Uruchom `ros2 topic echo /clock` i `ros2 topic echo /joint_states` w osobnych terminalach. Sprawdź, czy `/clock` postępuje, a stemple pozycji są zgodne z czasem symulacji. Porównaj tablice `name` i `position` z listą przegubów i pozycjami w MuJoCo.
3. Uruchom `ros2 run tf2_ros tf2_echo odom arm_tcp`. Zmień w symulatorze pozycję `arm_joint2` i potwierdź, że zmienia się odpowiadająca jej wartość w `/joint_states` oraz transformacja `odom → arm_tcp`.
4. Użyj `ros2 topic info /tf --verbose` i `ros2 topic info /tf_static --verbose`, żeby potwierdzić, że w tej sesji jedynym wydawcą TF jest `robot_state_publisher`.

## Co sprawdzono

- TF z launchera i pozycje z MuJoCo są identyczne w 5 losowych pozach całego robota.
- W pozach `home` i `work` nic ze sobą nie koliduje.
- Ramię utrzymuje pozy `home`, `work` i pełny wysięg przez 4 s w limitach momentu z URDF, bez ładunku.

Nie sprawdzano Gazebo ani chwytania.

## Ograniczenia modelu

- Masa bazy (3 kg) i rozstaw kół (21 cm) są założone. Baza to proste bryły.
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
