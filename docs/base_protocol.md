# Protokół UART: komputer ↔ mikrokontroler bazy (wersja 1)

Dla zespołu embedded: to jest cały kontrakt. Firmware robi cztery rzeczy: PID prędkości 100 Hz na koło, odczyt enkoderów,
stop po braku komend i stan E-STOP. Kinematyka, odometria i rampy są w ROS.

## Format ramki

UART 115200 8N1, tekst ASCII:

```
$<treść>*<CRC>\n          np.  $V 5195 -5195 1000 -1*3798
```

- Treść to litera typu i liczby całkowite rozdzielone **jedną** spacją (bez `+`, bez ułamków).
- CRC-16/CCITT-FALSE (wielomian `0x1021`, start `0xFFFF`) z samej treści, 4 cyfry hex. Kontrola: `123456789` → `29B1`.
- `$` zawsze zaczyna nową ramkę, `\r` przed `\n` jest dozwolony. Ramka ze złym CRC, złą liczbą pól, wartością spoza
  zakresu albo nieznanym typem jest **w całości ignorowana**, bez odpowiedzi.

**Dlaczego tekst:** ramki widać i da się je wkleić w zwykłym monitorze portu, a błędów w okablowaniu i znakach będzie na początku
najwięcej. Format binarny byłby 2–3 razy krótszy, ale tekst i tak mieści się w łączu z zapasem.

Kolejność kół jest wszędzie taka sama: **przód lewy, przód prawy, tył lewy, tył prawy** (FL FR RL RR).

## Komendy (komputer → MCU)

| Ramka | Znaczenie | Zakres | Odpowiedź |
|---|---|---|---|
| `Q` | zapytanie o wersję, kasuje flagę RESET | – | `I` |
| `E 1` / `E 0` | włącz / wyłącz napędy | 0, 1 | widać w fladze ENABLED |
| `V v1 v2 v3 v4` | prędkości kół w mrad/s, wysyłane co 10 ms | ±32767 | – |
| `T ms` | limit czasu bez komendy `V` | 20–2000, domyślnie 200 | `I` |
| `P kp ki kd ff` | wzmocnienia PID, do strojenia ręcznie (plugin ich nie wysyła) | 0–32767 | `I` |

Wyjście regulatora to −1000…1000 (‰ pełnego wysterowania), a wzmocnienia są w setnych częściach: `kp` ‰/(rad/s), `ki` ‰/rad,
`kd` ‰/(rad/s²), `ff` ‰/(rad/s). Przykład: `ff = 10000` daje 100 ‰ na 1 rad/s, czyli pełne wysterowanie przy 10 rad/s.
Po restarcie MCU wracają wartości domyślne; dobre wzmocnienia wpisz w `base_core.h`.

## Stan (MCU → komputer)

| Ramka | Kiedy | Pola |
|---|---|---|
| `S seq flagi p1 p2 p3 p4 v1 v2 v3 v4` | co 10 ms, zawsze, od startu | licznik 0–255, flagi (2 cyfry hex), pozycje w mrad (int32), prędkości w mrad/s |
| `I wersja timeout kp ki kd ff` | odpowiedź na `Q`, `T`, `P` | aktualne ustawienia |

Pozycja liczy pełne obroty od włączenia MCU. Przepełnia się po ok. 60 h ciągłej jazdy z 10 rad/s.

| Flaga | Bit | Znaczenie |
|---|---|---|
| ENABLED | `01` | napędy włączone |
| ESTOP | `02` | grzybek wciśnięty |
| TIMEOUT | `04` | napędy włączone, ale brak świeżej `V`: cel = 0 |
| RESET | `08` | MCU wystartował i nikt jeszcze nie wysłał `Q` |
| ENCODER | `10` `20` `40` `80` | błąd enkodera FL, FR, RL, RR |

Przykład: `$S 17 01 1234 -1234 1230 -1229 5195 -5195 5100 -5088*5046`

## Zachowanie MCU

1. **Start:** napędy wyłączone (brak impulsów na serwach), flaga RESET, stan leci od razu.
2. **`E 1`** działa tylko bez E-STOP i z zdrowymi enkoderami. Cel startuje od 0. Powtórzone `E 1` nic nie zmienia i nie karmi watchdoga.
3. **Brak ważnej `V` dłużej niż `T`:** cel = 0 i regulator hamuje. Kolejna `V` wznawia jazdę.
4. **E-STOP:** napędy wyłączają się w tym samym cyklu i **zostają wyłączone po zwolnieniu grzybka**, aż do nowego `E 1`.
5. **Błąd enkodera** (5 złych odczytów z rzędu): jak E-STOP. Bez sprzężenia PID rozpędziłby koło do maksimum.
6. Przy celu równym 0 całka jest zerowana, inaczej koło po zatrzymaniu cofa się.
7. `V` przy wyłączonych napędach jest ignorowana.

## Zachowanie pluginu ROS (`momo_hardware`)

- **Start:** `Q` co 100 ms przez maksymalnie 5 s (Nano resetuje się przy otwarciu portu), sprawdzenie wersji, `T`, potem `E 1`.
- **Cisza:** brak ramki `S` dłużej niż `cmd_timeout`, zniknięcie portu, RESET w trakcie pracy albo błąd enkodera → błąd: kontrolery
  stają, a sprzęt wraca do `unconfigured`. Reszta ROS działa dalej.
- **E-STOP** nie jest błędem: `/odom` leci dalej. Po zwolnieniu plugin wysyła `E 1` dopiero, gdy komenda prędkości przez 0,5 s jest zerowa.

Powrót po błędzie, gdy MCU znowu działa:

```bash
ros2 control set_hardware_component_state momo_real active
ros2 control switch_controllers --activate joint_state_broadcaster base_controller
```

## Zajętość łącza (115200 bodów = 11520 B/s w każdą stronę)

| Ramka przy 100 Hz | Bajty | Zajętość |
|---|---|---|
| `V` typowa / najdłuższa | 27 / 34 | 23% / 30% |
| `S` typowa / najdłuższa | 58 / 91 | 50% / 79% |

- **RAM:** parser komend potrzebuje 40 B, ramka stanu 92 B na stosie, bufor nadawczy 128 B (domyślne 64 B blokowałoby pętlę).
- **Zegar 16 MHz** daje przy 115200 błąd prędkości +2,1%. Z FT232 zwykle działa; jeśli pojawią się błędy CRC, przejdź
  po obu stronach na 500000 (błąd 0%).
- **FT232** domyślnie zbiera dane w paczki po 16 ms. Na robocie ustaw 1 ms:
  `echo 1 | sudo tee /sys/bus/usb-serial/devices/ttyUSB0/latency_timer`

## Wektory testowe i zmiany w protokole

`ros2_ws/src/momo_hardware/test/protocol_vectors.txt` zawiera poprawne i zepsute ramki z oczekiwanym wynikiem. Korzystają z niego testy
pluginu, atrapy i firmware'u, każdy dla swojego kierunku. Ramki z tego pliku można też wkleić do monitora portu.

Każda zmiana formatu: podnieś wersję w trzech implementacjach, popraw wektory i ten plik. CRC nowej ramki:

```bash
python3 -c "from binascii import crc_hqx; p='V 100 0 0 0'; print(f'\${p}*{crc_hqx(p.encode(), 0xFFFF):04X}')"
```
