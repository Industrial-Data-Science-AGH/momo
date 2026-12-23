# Momo w MuJoCo

`momo_bringup` w trybie `hw:=sim` uruchamia `mujoco_ros2_control/ros2_control_node`. Launcher `momo_sim` generuje MJCF z xacro `momo_description` i ładuje go do MuJoCo. Geometria korpusu, rozstaw i osie kół, ramię oraz jego limity i pozycja startowa pochodzą ze wspólnego opisu robota.

## Uruchomienie

W środowisku ROS 2 Jazzy z pakietami z `docker/Dockerfile`, po zbudowaniu workspace:

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 launch momo_bringup bringup.launch.py hw:=sim arm:=true rviz:=false headless:=true
```

Budowa obrazu i testy w Dockerze: [uruchomienie.md](uruchomienie.md).

| Interfejs | Przeznaczenie |
| --- | --- |
| `/cmd_vel` | `geometry_msgs/msg/TwistStamped` przekazywany do `base_controller` |
| `/odom` | Odometria z prędkości czterech kół |
| `/simulator/floating_base_state` | Pozycja swobodnego przegubu bazy odczytana z MuJoCo |
| `/clock` | Czas symulacji używany do znaczników czasu komend i trajektorii |
| `/joint_states` | Pozycje i prędkości przegubów |
| `/arm_controller/follow_joint_trajectory` | Akcja sterująca sześcioma przegubami ramienia |
| `/simulator/overview_cam/color`, `/simulator/wrist_cam/color` | Obraz RGB z kamery sceny i kamery na ramieniu |

Przykład jazdy w lewo z prędkością 0,14 m/s. Komendę powtarzamy, bo kontroler ma limit czasu ważności referencji. Zatrzymanie publikacji przez Ctrl+C spowoduje wyzerowanie referencji po upływie limitu.

```bash
ros2 topic pub --use-sim-time -r 25 /cmd_vel geometry_msgs/msg/TwistStamped \
  '{header: {stamp: now, frame_id: base_footprint}, twist: {linear: {y: 0.14}}}'
```

Sam plik MJCF można wygenerować po załadowaniu workspace:

```bash
python3 -m momo_sim.scene /tmp/momo.xml
```

## Model fizyczny

Na każdym kole jest 12 pasywnych rolek z osiami pod kątem 45°. Każde koło ma własny siłownik prędkościowy. Przeniesienie ruchu na korpus wynika z kontaktu rolek z podłogą. Korpus ma swobodny przegub, więc poślizg może zmienić jego ruch względem odometrii.

Rozstaw 0,260 m oznacza w modelu odległość między środkami kół, zgodnie z bieżącym `momo_description`. Ramię używa geometrii kolizyjnej z modelu CAD do kontaktu ze sceną, a palce chwytaka sprzęga ograniczenie równości MuJoCo. Wewnętrzne kolizje robota są wyłączone. LiDAR jest odwzorowany geometrycznie.

Stół, kostka i kamery bazują na `sim/build_scene.py`. Stół i kostkę przesunięto o 0,30 m w osi X, żeby zostawić miejsce na przejazd testowy. Tryb headless renderuje kamery przez EGL.

Dokumentacja parametrów pluginu i kamer. [Interfejs sprzętowy MuJoCo w Jazzy](https://control.ros.org/jazzy/doc/mujoco_ros2_control/mujoco_ros2_control/docs/hardware_interface.html) · [Pluginy MuJoCo ROS 2 Control](https://control.ros.org/jazzy/doc/mujoco_ros2_control/mujoco_ros2_control_plugins/doc/plugins.html)
