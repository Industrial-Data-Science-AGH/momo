# Uruchomienie momo (mock, sim, real z atrapą MCU)

## Co działa

1. Obraz `momo-dev:latest` na amd64 rozszerza bazę Marcela z ROS 2 Jazzy i uv. Compose zbudował pięć pakietów, w tym `robotic_arm_scaled`. Raport colcon ma **117 testów, 0 błędów, 0 niepowodzeń i 0 pominiętych**.
2. **Mock** przyjmuje `/cmd_vel` i publikuje `/odom`. Test launchera sprawdza jazdę w przód, w bok i obrót oraz TF, ramię i chwytak.
3. **Sim** jeździ w MuJoCo headless i publikuje `/clock` oraz obraz RGB z kamer. Przejazd dał `vx=0.137 m/s` w odometrii przy zadanych 0,14 m/s.
4. **Real z atrapą** aktywuje `momo_hardware/MomoBaseSystem` i wymienia dane z `fake_mcu` na wirtualnym porcie szeregowym. Odometria pokazała `vx=0.140 m/s`. Test launchera sprawdził też symulowany E-STOP, watchdog i ponowne połączenie z MCU.
5. Ramię wykonuje trajektorie przez `/arm_controller/follow_joint_trajectory` w mock i sim. Można już budować sterowanie wysokiego poziomu na tym interfejsie i wysyłać `TwistStamped` na `/cmd_vel`.

## Odpal i zobacz

W Bash na hoście, z katalogu głównego repo. Najpierw obraz bazowy z Dockerfile Marcela (gałąź `feat/ci-cd`), potem obraz projektu:

```bash
export MOMO_UID="$(id -u)" MOMO_GID="$(id -g)"
base_dir=$(mktemp -d /tmp/momo-marcel.XXXXXX)
git archive origin/feat/ci-cd Dockerfile pyproject.toml uv.lock .python-version | tar -x -C "$base_dir"
docker build --platform "${MOMO_PLATFORM:-linux/amd64}" -t "${MARCEL_IMAGE:-momo-marcel:jazzy}" "$base_dir"
docker compose -f docker/compose.yaml build build-test
```

Potem:

```bash
export MOMO_UID="$(id -u)" MOMO_GID="$(id -g)"
momo_compose() { docker compose -f docker/compose.yaml "$@"; }
momo_compose run --rm --name momo-build-test build-test
```

W każdym przejeździe skrypt zadaje 0,14 m/s do przodu przez 2 s czasu ROS i czeka na spadek prędkości po zakończeniu nadawania. Szukaj dodatniego `dx`, `vx` w pobliżu 0,14 m/s i `vx_after_timeout` w granicach ±0,01 m/s. W błędzie startu pomogą logi `docker logs <nazwa-kontenera>`.

### Mock

```bash
momo_compose run --rm -d --name momo-mock build-test \
  ros2 launch momo_bringup bringup.launch.py hw:=mock arm:=true rviz:=false
docker exec momo-mock momo python3 docker/check_drive.py
docker stop -t 10 momo-mock
```

Zobaczysz przesunięcie bazy bliskie 0,25 m w `/odom`.

### Sim bez okna

```bash
momo_compose run --rm -d --name momo-sim sim
docker exec momo-sim momo python3 docker/check_drive.py --sim-time
docker exec momo-sim momo timeout 10 ros2 topic echo --once /simulator/overview_cam/color --field width
docker stop -t 10 momo-sim
```

Zobaczysz przesunięcie w `/odom` i szerokość obrazu `640`. `--sim-time` ustawia znaczniki komend według `/clock`.

### Real z atrapą MCU

```bash
momo_compose run --rm -d --name momo-real build-test bash -ec '
  ros2 run momo_hardware fake_mcu.py --link /tmp/momo_base --estop-file /tmp/momo_estop &
  for ((i = 0; i < 50; i++)); do
    [[ -e /tmp/momo_base ]] && break
    sleep 0.1
  done
  test -e /tmp/momo_base
  exec ros2 launch momo_bringup bringup.launch.py \
    hw:=real arm:=false rviz:=false port:=/tmp/momo_base
'
docker exec momo-real momo python3 docker/check_drive.py
docker exec momo-real momo ros2 control list_hardware_components
docker stop -t 10 momo-real
```

Zobaczysz ruch w `/odom` i aktywny komponent `momo_real` z czterema zajętymi interfejsami prędkości kół. `/tmp/momo_base` jest wirtualnym portem wewnątrz tego kontenera.

## Co pozostało do sprawdzenia

- Fizyczna baza, USB-UART z płytką, firmware na docelowych MCU i sprzętowy E-STOP wymagają prób na robocie.
- Jetson/arm64, RViz w Compose i chwytanie kostki w MuJoCo wymagają osobnej weryfikacji. Compose uruchamia ROS lokalnie w każdym kontenerze.
- Odometrię na prawdziwej podłodze trzeba porównać z pomiarem ruchu. Model używa 0,260 m pomiędzy środkami kół, a limit 10 rad/s na koło wymaga pomiaru.
- Fizyczne ramię czeka na sterownik. Launcher `hw:=real` wymaga obecnie `arm:=false`.

## Co dalej dla zespołów

- **Embedded.** Potwierdzić model i tryb serw, enkodery, multiplekser oraz przypisanie kół FL, FR, RL, RR. Wgrać firmware z profilu `nanoatmega328` lub `esp32dev` na docelową płytkę. Ustawić neutrum i znaki, zestroić PID prędkości przy 100 Hz, sprawdzić watchdog UART oraz sprzętowy E-STOP i wznowienie. Zmierzyć rozstaw środków kół i maksymalną prędkość. [Profile PlatformIO](../firmware/base_mcu/platformio.ini)
- **Ramię.** Uzupełnić firmware STM32 o ciągłe zadawanie kątów oraz odczyt pozycji i prędkości. Podłączyć fizyczne przeguby do `ros2_control`, sprawdzić znaki, zera i limity, a następnie wykonać próbę tej samej akcji trajektorii i chwytaka na sprzęcie.

