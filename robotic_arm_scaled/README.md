# robotic_arm_scaled

**Propozycja:** 6-osiowe ramię z katedry zmniejszone do 27/32 (84%), dopasowane do bazy Mecanum.
To jeden samodzielny komponent: URDF, TF, STEP, STL i opis. Nic w projekcie od niego nie zależy.

**Zacznij od [docs/propozycja.pdf](docs/propozycja.pdf)** (6 stron). Story i kroki są w [STORY.md](STORY.md).

![Ramię na bazie](docs/img/ramie_na_bazie.png)

## Co tu jest

| Ścieżka | Zawartość |
|---|---|
| `docs/propozycja.pdf` | wszystko, co warto wiedzieć: decyzje, porównanie, zakupy, TF, firmware, ryzyka |
| `STORY.md` | story z kryteriami, krokami i listą poprawek |
| `SIM.md` | punkt startowy dla zespołu symulacji |
| `cad/step/`, `cad/stl/` | 29 części w skali 27/32, w milimetrach |
| `cad/robotic_arm_scaled_assembly.step` | złożenie (bez dłoni) |
| `cad/PARTS.md` | co w której części jest poprawione, a co trzeba przerysować |
| `urdf/` | xacro ramienia i `demo/` z uproszczoną bazą oraz LiDAR-em |
| `urdf/generated/` | gotowe pliki `.urdf` |
| `launch/tf.launch.py` | publikuje TF, także bez sprzętu |
| `launch/sim.launch.py` | TF i URDF dla symulatora |
| `tools/` | skrypty, które odtwarzają siatki i pliki CAD z oryginału |

## TF w ROS 2 Jazzy

```bash
colcon build --base-paths robotic_arm_scaled
source install/setup.bash

ros2 launch robotic_arm_scaled tf.launch.py                        # samo ramię, w ruchu
ros2 launch robotic_arm_scaled tf.launch.py with_base:=true rviz:=true
ros2 launch robotic_arm_scaled tf.launch.py demo:=false            # prawdziwy robot
ros2 launch robotic_arm_scaled sim.launch.py                       # pod symulator, patrz SIM.md
ros2 run tf2_ros tf2_echo arm_base_link arm_tcp
```

`pose:=` przyjmuje `sweep`, `zero`, `home` albo `work`. Z `demo:=false` kąty musi publikować sterownik na `/joint_states`.
Oryginał 1:1 do porównania: `arm_scale:=1.0 arm_drives:=original`.

Gdy `colcon` nie znajduje `catkin_pkg` (np. przez condę), dodaj `--cmake-args -DPython3_EXECUTABLE=/usr/bin/python3`.

## Dołączenie do innego URDF-a

```xml
<xacro:include filename="$(find robotic_arm_scaled)/urdf/arm.xacro"/>
<xacro:scaled_arm parent="base_link" scale="0.84375" drives="small">
  <origin xyz="0.03 0 0.1425"/>
</xacro:scaled_arm>
```

Trzeba też zdefiniować materiały `arm_green`, `arm_black` i `motor`, tak jak w `urdf/robotic_arm_scaled.urdf.xacro`.

## Ograniczenia

- **To koncepcja, nie projekt do druku.** Zębatki nie mają zębów, a gniazda serw i silnika barku są do przerysowania.
- **Licencja:** oryginał ([pasadrian/6-axis-robot-arm](https://github.com/pasadrian/6-axis-robot-arm)) jej nie ma. Siatki i pliki CAD są jego pochodną, więc **przed publikacją potrzebna jest zgoda autora**.
- **Założenia:** masa pojedynczego koła, prześwit i kształt przodu bazy, wysokość skanu LiDAR-a. PDF powstał przed pomiarami i zakłada jeszcze bazę 3 kg z rozstawem kół 21 cm.
