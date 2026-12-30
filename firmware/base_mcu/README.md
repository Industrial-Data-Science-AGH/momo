# Firmware bazy Momo (szkic)

PID prędkości 100 Hz dla czterech kół, AS5600 przez TCA9548A, watchdog komend, E-STOP. Protokół: [docs/base_protocol.md](../../docs/base_protocol.md).

**Stan:** kompiluje się dla `nanoatmega328` (RAM 35%, flash 34%) i `esp32dev`, logika ma testy na komputerze.
**Na sprzęcie nie był uruchamiany ani razu.**

| Plik | Co tam jest |
|---|---|
| `include/config.h` | piny, adresy, znaki, zakres serw: tu zmieniasz |
| `src/main.cpp` | dostęp do sprzętu: timer, I²C, serwa, UART |
| `lib/base_core/` | protokół, PID, watchdog, E-STOP; bez Arduino, testowane na komputerze |

```bash
pio test -e native                      # testy bez płytki
pio run                                 # kompilacja dla obu płytek
pio run -e nanoatmega328 -t upload
```

PlatformIO bez sudo: `uv tool install platformio`. Projekt zakłada Nano ze starym bootloaderem. Jeśli wgrywanie
kończy się błędem synchronizacji, w `platformio.ini` zmień płytkę na `board = nanoatmega328new`.

## ❗ Założenia do sprawdzenia na sprzęcie

| # | Założenie | Jak sprawdzić | Jeśli nie |
|---|---|---|---|
| 1 | **Serwa są ciągłe** (1500 µs = stop, ±500 µs = pełna prędkość) | samo serwo i tester: czy przy 1700 µs kręci się bez końca? | zwykłe DS3218 obraca się tylko o 180/270° i ten firmware **nie zadziała**: trzeba przerobić serwa albo dać silniki DC ze sterownikiem |
| 2 | Brak impulsów = serwo puszcza | wyłącz (`E 0`) i obróć koło ręką | zamiast `detach()` wysyłaj `SERVO_NEUTRAL_US` |
| 3 | Pełne wysterowanie to ok. 10 rad/s koła (`ff = 10000`) | `P 0 0 0 5000` i cel 5 rad/s dają 25% wysterowania: w `S` powinno być ok. 2,5 rad/s | popraw `ff` w `base_core.h` i `wheel_max_velocity` w `momo_description/config/base.yaml` |
| 4 | Enkoder siedzi na osi koła, 1:1 | obróć koło raz ręką, pozycja ma zmienić się o 6283 | dodaj przełożenie w `update_encoder` |
| 5 | TCA9548A ma adres `0x70`, kanały 0–3 = FL FR RL RR | skaner I²C, kręć kołami po kolei | `config.h` |
| 6 | AS5600 podaje STATUS i kąt w jednym odczycie od `0x0B`, a bit MD oznacza dobry magnes | flagi ENCODER w `S` mają być zerowe | dwa osobne odczyty w `read_encoder` |
| 7 | I²C działa na 400 kHz przy długości przewodów w bazie | flagi ENCODER podczas jazdy | 100 kHz (odczyt 4 kół zajmie wtedy ok. 3 ms z 10 ms) |
| 8 | Piny serw: Nano 5, 6, 9, 10; ESP32 25, 26, 27, 14 | schemat | `config.h` |
| 9 | Grzybek ma osobny styk NC między pinem (Nano 2, ESP32 33) a masą | wciśnij: flaga `02`; odłącz przewód: też `02` | `ESTOP_PRESSED` w `config.h` |
| 10 | Znaki silników i enkoderów | niżej | `config.h` |

Grzybek musi **sprzętowo odcinać zasilanie serw**. Pin tylko informuje firmware. Serwa zasilaj osobno od logiki, inaczej spadek napięcia
zresetuje MCU (plugin zgłosi wtedy błąd).

## Pierwsze uruchomienie: koła w powietrzu, ręka na grzybku

1. Bez zasilania serw, monitor portu 115200: mają lecieć ramki `S` z flagą `08`.
2. Kręć każdym kołem do przodu: pozycja właściwego koła ma rosnąć. Jeśli maleje, zmień `ENCODER_SIGN`.
3. Włącz zasilanie serw. Wyłącz sprzężenie (`P 0 0 0 3000`), wydłuż limit (`T 2000`), wyślij `E 1` i małą prędkość jednego koła.
   Koło ma się kręcić do przodu. Jeśli do tyłu, zmień `MOTOR_SIGN`. **Zły znak przy włączonym PID = koło ucieka do maksimum.**
4. Dopiero teraz domyślne wzmocnienia. Zostały dobrane na modelu, więc zacznij od `ff`, potem `kp`, potem `ki`.
5. Sprawdź watchdog (przestań wysyłać `V`) i E-STOP, potem `hw:=real` z ROS.

Gotowe ramki do wklejenia: `ros2_ws/src/momo_hardware/test/protocol_vectors.txt`; na końcu protokołu jest polecenie liczące CRC.

## Ograniczenia

- Serwo dostaje impuls co 20 ms, więc PID 100 Hz trafia na wyjście 50 razy na sekundę.
- Krok AS5600 to 1,5 mrad, czyli 153 mrad/s przy 100 Hz. Prędkość jest wygładzana (ok. 45 ms); przy wolnej jeździe i tak będzie szumieć.
- Czasu pętli na ATmega328P nikt jeszcze nie zmierzył (samo I²C to z obliczeń ok. 0,7 ms). Jeśli licznik `seq` rośnie wolniej niż 100/s, pętla nie wyrabia.
