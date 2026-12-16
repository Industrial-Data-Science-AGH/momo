# Pakiet momo_teleop

Pakiet ROS 2 do ręcznego sterowania robotem z klawiatury za pomocą wiadomości `geometry_msgs/msg/Twist` publikowanych na topic `/cmd_vel`, wraz ze środowiskiem testowym opartym na `turtlesim` i wizualizacją w `RViz2`.

## Jak to działa

Przepływ danych w trybie testowym:

```text
teleop_node ──(/cmd_vel)──▶ turtlesim_node ──(/turtle1/pose)──▶ pose_to_tf ──(/tf, /turtle1/path)──▶ RViz2
```

Pakiet składa się z trzech głównych elementów:

* **`teleop_node` (`momo_pub.py`)** – czyta pojedyncze klawisze z terminala bez konieczności zatwierdzania Enterem i w sposób ciągły (10 Hz) publikuje aktualny wektor prędkości `Twist` na `/cmd_vel`. Obsługuje jazdę przód/tył, obrót oraz ruch boczny (`linear.y`) pod koła mecanum. Prędkości można zmieniać w locie przez parametry ROS 2 (`linear_speed`, `angular_speed`).
* **`pose_to_tf` (`pose_to_tf.py`)** – mostek wizualizacyjny dla `turtlesim`. Subskrybuje `/turtle1/pose`, przelicza kąt obrotu na kwaternion, rozgłasza transformację TF `world -> turtle1` oraz publikuje ślad przejazdu (`nav_msgs/msg/Path`) na `/turtle1/path` z częstotliwością 2 Hz (z filtrowaniem punktów co 1 cm).
* **`momo_launch.py`** – plik launch uruchamiający jednocześnie `turtlesim_node` (z remappingiem `/turtle1/cmd_vel` → `/cmd_vel`), `pose_to_tf` oraz `rviz2` z zapisaną konfiguracją `momo.rviz`.


## Uruchomienie

>`teleop_node` musi być uruchomiony w osobnym terminalu

**Terminal 1 – symulacja `turtlesim`, `pose_to_tf` i `RViz2`:**

```bash
source install/setup.bash
ros2 launch momo_teleop momo_launch.py
```

Aby uruchomić środowisko bez okna RViz2:

```bash
ros2 launch momo_teleop momo_launch.py use_rviz:=false
```

**Terminal 2 – sterowanie z klawiatury:**

```bash
source install/setup.bash
ros2 run momo_teleop teleop_node
```

## Sterowanie

| Klawisz | Działanie | Pole `Twist` |
| :--- | :--- | :--- |
| `W` / `S` | Jazda przód / tył | `linear.x` |
| `A` / `D` | Obrót lewo / prawo | `angular.z` |
| `Q` / `E` | Ruch bokiem lewo / prawo (mecanum) | `linear.y` |
| `Spacja` | Stop (zeruje wszystkie osie) | `0.0` |
| `Ctrl+C` | Zatrzymanie robota i wyjście | `0.0` |

Klawisze ustawiają poszczególne osie niezależnie (można łączyć np. jazdę do przodu ze skrętem), a `Spacja` lub `Ctrl+C` natychmiast wysyła zerowy `Twist`.
