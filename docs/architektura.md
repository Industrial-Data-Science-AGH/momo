# Architektura Momo na jednej stronie

```
 teleop · nav2 · polityka ACT · Twój node          piszemy my, Python albo C++
        │ /cmd_vel, trajektorie ramienia     ▲ /odom, /joint_states, /tf
 kontrolery: baza mecanum, ramię, chwytak          gotowe paczki ros2_controllers, tylko konfiguracja
        │ prędkości kół, kąty                ▲
        ├─ hw:=mock   atrapa: wykonuje komendy idealnie, startuje w kilka sekund
        ├─ hw:=sim    fizyka w MuJoCo, kamery, stół i kostka
        └─ hw:=real   momo_hardware ──UART──► mikrokontroler: PID 100 Hz, enkodery, watchdog, E-STOP
```

Zasada: **kod nad kontrolerami nie wie, co jest pod spodem.** Jeśli node działa tylko w jednym trybie, to jest błąd.

## Gdzie co jest i kto to pisze

| Co | Gdzie | Kto |
|---|---|---|
| zachowania, nawigacja, polityki | nowe pakiety w `ros2_ws/src/` | zespół software i ML |
| kontrolery, launcher, limity prędkości | `momo_bringup` | zespół software |
| wymiary i model robota | `momo_description` (`config/base.yaml`) | mechanika mierzy, software wpisuje |
| symulacja | `momo_sim`, [docs/sim.md](sim.md) | zespół symulacji |
| plugin i atrapa mikrokontrolera | `momo_hardware` | zespół software |
| firmware bazy | `firmware/base_mcu` | embedded (Oskar, Marcel B.) |
| granica ROS ↔ firmware | [docs/base_protocol.md](base_protocol.md) | zmiany uzgadniają obie strony |

## Uruchamianie

W kontenerze z ROS 2 Jazzy, po zbudowaniu workspace'u i `source install_…/setup.bash`:

```bash
ros2 launch momo_bringup bringup.launch.py hw:=mock
ros2 launch momo_bringup bringup.launch.py hw:=sim headless:=true
ros2 launch momo_bringup bringup.launch.py hw:=real arm:=false port:=/dev/ttyUSB0
```

`hw:=real` bez robota, na atrapie mikrokontrolera:

```bash
ros2 run momo_hardware fake_mcu.py --link /tmp/momo_base --estop-file /tmp/momo_estop   # terminal 1
ros2 launch momo_bringup bringup.launch.py hw:=real arm:=false port:=/tmp/momo_base     # terminal 2
touch /tmp/momo_estop    # wciśnij E-STOP;  rm /tmp/momo_estop = zwolnij
```

## Interfejs dla Twojego kodu

| Temat / akcja | Typ | Uwagi |
|---|---|---|
| `/cmd_vel` | `geometry_msgs/TwistStamped` | m/s i rad/s; `linear.y` to jazda bokiem; wysyłaj **co najmniej 10 Hz, najlepiej 20 Hz** |
| `/odom`, `/tf` | `nav_msgs/Odometry` | `odom → base_footprint` |
| `/joint_states` | `sensor_msgs/JointState` | koła, ramię, chwytak |
| `/arm_controller/joint_trajectory`, akcja `/arm_controller/follow_joint_trajectory` | `trajectory_msgs/JointTrajectory` | na razie tylko mock i sim |

- **Cisza na `/cmd_vel` zatrzymuje bazę:** w `real` po 0,2 s (`cmd_timeout`), w `mock` i `sim` po 0,5 s.
- **Stempel czasu jest obowiązkowy i musi być świeży.** Laptop i robot muszą mieć zsynchronizowane zegary.
- **Po zwolnieniu E-STOP** robot ruszy dopiero, gdy `/cmd_vel` przez chwilę będzie zerowe albo ucichnie.

## Nowy node: jazda po kwadracie

```python
import rclpy
from geometry_msgs.msg import TwistStamped
from rclpy.node import Node

SIDES = [(0.2, 0.0), (0.0, 0.2), (-0.2, 0.0), (0.0, -0.2)]  # m/s: przód, lewo, tył, prawo


class Square(Node):
    def __init__(self):
        super().__init__('square')
        self.publisher = self.create_publisher(TwistStamped, '/cmd_vel', 10)
        self.tick = 0
        self.create_timer(0.05, self.step)  # 20 Hz

    def step(self):
        msg = TwistStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.twist.linear.x, msg.twist.linear.y = SIDES[self.tick // 50 % 4]  # bok: 2,5 s = 0,5 m
        self.publisher.publish(msg)
        self.tick += 1


rclpy.init()
rclpy.spin(Square())
```

Uruchomienie: `python3 square.py`, a w `sim` z czasem symulacji: `python3 square.py --ros-args -p use_sim_time:=true`.
Ten sam plik przejechał kwadrat 0,5 × 0,5 m w mock, sim i real (na atrapie). Jedzie bez sprawdzania pozycji; w prawdziwym zadaniu
czytaj `/odom` albo użyj nav2. Docelowo zrób z niego pakiet: `ros2 pkg create --build-type ament_python moj_pakiet`.
