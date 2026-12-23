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

`robot_state_publisher` potrzebuje tych pozycji do aktualizacji ruchomych ramek w TF. Pozycję `gripper_mimic_joint` wylicza z `gripper_joint` na podstawie `mimic` w URDF.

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
3. Sprzężenie palców. [Importer URDF w MuJoCo od wersji 3.13](https://github.com/google-deepmind/mujoco/blob/3.13.0/src/xml/xml_urdf.cc#L192-L214) tworzy ograniczenie `equality` z `mimic`. Po wczytaniu modelu sprawdź, czy ograniczenie łączy `gripper_joint` i `gripper_mimic_joint`. W starszej wersji, która pomija `mimic`, dodaj brakujące sprzężenie `equality/joint` w MJCF.
4. Kontakt kół z podłogą: **wyłączyć**, gdy baza jeździ na przegubach x, y i yaw. Inaczej koła będą ją hamować.
5. Kamera. Nie ma jej w URDF, bo nie wybraliśmy miejsca. Proponowane: nadgarstek, rodzic `arm_link6`.
6. [Most MuJoCo–ROS 2](#most-mujocoros-2).
7. Chwytanie (mink) i eksport do LeRobotDataset.

### Most MuJoCo–ROS 2

Zaimplementuj uruchamialny most, który przekazuje do ROS 2 czas i pozycje przegubów symulowanego ramienia na bazie Mecanum. Użyj [modelu ramienia z bazą](urdf/generated/mujoco_arm_on_base.urdf). Most odczytuje czas i pozycje z MuJoCo i publikuje `/clock` oraz `/joint_states` zgodnie z [tabelą tematów i listą przegubów](#co-symulator-ma-publikować).

Do uruchomienia potrzebne są MuJoCo, ROS 2 z pakietami `rosgraph_msgs` i `sensor_msgs` oraz zbudowany i załadowany pakiet `robotic_arm_scaled` z jego zależnościami. W implementacji w Pythonie użyj `mujoco` i `rclpy`. Do ręcznego odbioru potrzebny jest też `tf2_ros`.

Po uruchomieniu mostu z [istniejącym launcherem](launch/sim.launch.py) w trybie `with_base:=true` pozycja robota w ROS 2 ma odpowiadać pozycji w MuJoCo. Launcher włącza `use_sim_time` i uruchamia `robot_state_publisher`, który publikuje `/tf`, `/tf_static` oraz `/robot_description`. Dołącz do implementacji polecenie uruchomienia mostu i sposób ustawienia pozycji na potrzeby odbioru.

#### Kryteria akceptacji

- Podczas działania symulacji czas w `/clock` postępuje. `header.stamp` w `/joint_states` odpowiada czasowi symulacji odczytanemu dla publikowanych pozycji i pochodzi z tego samego zegara co `/clock`.
- W każdej wiadomości `/joint_states` tablice `name` i `position` mają po 14 elementów. `name` zawiera wszystkie nazwy z listy po jednym razie, bez `gripper_mimic_joint`. `position[i]` zawiera pozycję przegubu `name[i]` z MuJoCo. Pozycje `base_x_joint` i `base_y_joint` są w metrach, a pozostałe pozycje w radianach.
- TF udostępnia ścieżkę od `odom` do `arm_tcp`. `robot_state_publisher` jest jedynym nadawcą transformacji składających się na `odom → base_footprint`.

#### Odbiór ręczny po implementacji

1. Ustaw ten sam, wolny `ROS_DOMAIN_ID` we wszystkich terminalach odbioru. Uruchom most z modelem ramienia na bazie według jego instrukcji, a w drugim terminalu wykonaj `ros2 launch robotic_arm_scaled sim.launch.py with_base:=true`.
2. W osobnych terminalach uruchom `ros2 topic echo /clock` i `ros2 topic echo /joint_states`. Sprawdź, czy czas symulacji odczytany z `clock.sec` i `clock.nanosec` rośnie. Dla kilku publikowanych próbek zapisz w MuJoCo `data.time` i pozycje z `data.qpos` z tego samego kroku. Porównaj `header.stamp` z czasem tej próbki przeliczonym na sekundy i nanosekundy, a `position[i]` z pozycją `name[i]` w MuJoCo. Odczyty z obu tematów porównuj według czasu symulacji. Sprawdź wszystkie 14 nazw oraz jednostki zgodnie z kryteriami powyżej.
3. Wykonaj `ros2 run tf2_ros tf2_echo odom arm_tcp` oraz `ros2 run tf2_ros tf2_echo odom base_footprint`. Ustaw w MuJoCo `base_x_joint` na `0.4 m`, `base_y_joint` na `-0.2 m` i `base_yaw_joint` na `0.5 rad`. Sprawdź, czy TF bazy pokazuje przesunięcie `(0.4, -0.2, 0) m` i obrót `0.5 rad` wokół osi Z. Przy tej samej pozycji bazy zmień `arm_joint2` z `0.3 rad` na `0.6 rad`. Sprawdź odpowiadający mu indeks w `/joint_states` i porównaj pozycję oraz orientację `odom → arm_tcp` z MuJoCo przed zmianą i po niej.
4. Wykonaj `ros2 topic info /tf --verbose` i `ros2 topic info /tf_static --verbose`. W osobnej domenie, w której działają tylko most i launcher, oba polecenia mają pokazać po jednym wydawcy, `/robot_state_publisher`. W `ros2 topic echo /tf` sprawdź, czy krawędzie bazy tworzą łańcuch `odom → base_x_link → base_y_link → base_footprint`.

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
