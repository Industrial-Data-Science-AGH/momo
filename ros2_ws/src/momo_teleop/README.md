# momo_teleop

Sterowanie robotem z klawiatury w ROS 2. Node `keyboard_teleop` publikuje
`geometry_msgs/Twist` na `/cmd_vel`, a do testów służy turtlesim z
wizualizacją w RViz2: transformacja `world → turtle1` oraz ślad przejazdu
(`nav_msgs/Path`).

> **Demo na turtlesimie.** `momo_launch.py` i node `pose_to_tf` to
> środowisko testowe: zamiast prawdziwej bazy Mecanum uruchamiają turtlesim
> i wizualizację w RViz2 (topiki `/turtle1/...` są zaszyte w kodzie).
> Docelowo z bazą będzie współpracował tylko `keyboard_teleop`.

## Struktura

Pakiet leży w repo `so101-mecanum` w workspace `ros2_ws/`:

```
ros2_ws/src/momo_teleop/
├── launch/
│   └── momo_launch.py        # turtlesim + pose_to_tf + RViz2
├── momo_teleop/
│   ├── __init__.py
│   ├── keyboard_teleop.py    # klawiatura -> /cmd_vel
│   └── pose_to_tf.py         # /turtle1/pose -> /tf + /turtle1/path
├── resource/momo_teleop
├── rviz/momo.rviz            # config RViz (ramka world, TF, Path)
├── test/                     # testy ament: copyright, flake8, pep257
├── package.xml
├── setup.cfg
└── setup.py
```

### Node'y i launch

- **keyboard_teleop** czyta klawisze z terminala (tryb cbreak, bez Entera)
  i co 100 ms (10 Hz) publikuje aktualny `Twist` na `/cmd_vel`.
  Po Ctrl+C wysyła zerowy `Twist` i przywraca terminal.
- **pose_to_tf** subskrybuje `/turtle1/pose` (~60 Hz). Przy każdej pozie
  wysyła TF `world → turtle1`. Gdy żółw przejedzie więcej niż 1 cm, dopisuje
  punkt do ścieżki (maks. 2000 punktów). Całą ścieżkę publikuje na
  `/turtle1/path` z timera **2 Hz**. Parametry: `world_frame` (domyślnie
  `world`), `child_frame` (domyślnie `turtle1`).
- **momo_launch.py** uruchamia `turtlesim_node` z remapem
  `/turtle1/cmd_vel → /cmd_vel`, `pose_to_tf` i opcjonalnie `rviz2` z
  `rviz/momo.rviz`. Argument: `use_rviz` (domyślnie `true`).

## Wymagania

- ROS 2 **Jazzy**
- zależności z `package.xml`: `rclpy`, `geometry_msgs`, `nav_msgs`,
  `turtlesim`, `tf2_ros`, `launch_ros`, `rviz2`
- do testów: `ament_copyright`, `ament_flake8`, `ament_pep257`, `python3-pytest`

## Budowanie

Z katalogu głównego repo `so101-mecanum`:

```bash
cd ros2_ws
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install --packages-select momo_teleop
source install/setup.bash
```

## Uruchomienie

Terminal 1, symulator i wizualizacja:

```bash
ros2 launch momo_teleop momo_launch.py              # z RViz2
ros2 launch momo_teleop momo_launch.py use_rviz:=false   # bez RViz2
```

Terminal 2, sterowanie:

```bash
ros2 run momo_teleop keyboard_teleop
```

Teleop działa **osobno**, bo czyta klawisze bezpośrednio ze stdin terminala.
Procesy uruchomione przez `ros2 launch` nie mają dostępu do klawiatury
(stdin nie jest terminalem), więc teleop w launchu nie dostałby żadnego
klawisza.

### Klawisze

| Klawisz | Działanie | Składowa `Twist` |
|---|---|---|
| `W` / `S` | przód / tył | `linear.x = ±linear_speed` |
| `A` / `D` | obrót w lewo / w prawo | `angular.z = ±angular_speed` |
| `Q` / `E` | ruch w bok w lewo / w prawo | `linear.y = ±linear_speed` (turtlesim ignoruje, baza mecanum użyje) |
| spacja | STOP | wszystkie składowe = 0 |
| `Ctrl+C` | wyjście | wysyła zerowy `Twist` |

Klawisz **ustawia** swoją składową, a nie dodaje do niej. Pozostałe składowe
zostają bez zmian. Dlatego po `W`, a potem `D`, robot ma jednocześnie
prędkość liniową i kątową, czyli jedzie po okręgu, dopóki nie wciśniesz
spacji. Kolejne wciśnięcia `W` nie przyspieszają.

Parametry (domyślnie `2.0`) czytane są przy każdym wciśnięciu, więc można
je zmieniać w locie:

```bash
ros2 run momo_teleop keyboard_teleop --ros-args -p linear_speed:=1.0 -p angular_speed:=1.5
ros2 param set /keyboard_teleop linear_speed 0.5
```

## Nagrywanie (rosbag)

Przy działającym launchu i teleopie (bagów nie commitujemy do repo):

```bash
timeout -s INT 30 ros2 bag record -o momo_30s --topics /cmd_vel /turtle1/pose /tf
```

`/turtle1/path` celowo **nie** jest nagrywany:

- to dane pochodne, bo ścieżkę da się w całości odtworzyć z `/turtle1/pose`;
- każda wiadomość zawiera całą historię (do 2000 punktów). Pierwsze nagranie
  z tym topikiem (wtedy jeszcze ~60 Hz) ważyło **120,6 MiB** za 29 s.
  Ten sam bag bez `/turtle1/path` waży **432,7 KiB**.

## Odtwarzanie

1. Zrestartuj launch, żeby żółw zaczął z pozycji startowej
   (Ctrl+C, potem znów `ros2 launch momo_teleop momo_launch.py`).
2. Odtwórz tylko komendy:

```bash
ros2 bag play momo_30s_small --topics /cmd_vel
```

Odtwarzamy wyłącznie `/cmd_vel`, bo pozę i TF liczy na żywo turtlesim
(i `pose_to_tf`) na podstawie tych komend. Odtworzone `/turtle1/pose` i `/tf`
kłóciłyby się z aktualnymi: RViz skakałby między dwiema pozycjami, a ścieżka
zbierałaby punkty z obu źródeł.

### Nagrany bag

```
Files:             momo_30s_small_0.mcap
Bag size:          432.7 KiB
Storage id:        mcap
ROS Distro:        jazzy
Duration:          29.265132191s
Start:             Dec 13 2026 21:31:10.994504609 (1797193870.994504609)
End:               Dec 13 2026 21:31:40.259636800 (1797193900.259636800)
Messages:          3952
Topic information: Topic: /cmd_vel | Type: geometry_msgs/msg/Twist | Count: 293 | Serialization Format: cdr
                   Topic: /tf | Type: tf2_msgs/msg/TFMessage | Count: 1829 | Serialization Format: cdr
                   Topic: /turtle1/pose | Type: turtlesim/msg/Pose | Count: 1830 | Serialization Format: cdr
```

## Graf

```mermaid
flowchart LR
    kt[keyboard_teleop] -- /cmd_vel --> ts[turtlesim]
    ts -- /turtle1/pose --> pt[pose_to_tf]
    pt -- /tf --> rv[rviz2]
    pt -- /turtle1/path --> rv
```

