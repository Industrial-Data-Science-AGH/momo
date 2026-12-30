# Plan Momo

Stan na 24.12.2026, po spotkaniu z 23.12. Jedna strona: gdzie jesteśmy, kto co robi, od czego zależy reszta. Aktualizujemy na spotkaniu w środę.

## Gdzie jesteśmy

- **Symulacja działa.** ACT po 50 demonstracjach: 20/20 prób, ale na ramieniu SO-101. Na naszym ramieniu 27/32 trening trzeba powtórzyć.
- **Sprzętu jeszcze nie ma.** Ramię to CAD i obliczenia, nic nie jest wydrukowane ani kupione.
- **Baza stoi w D2, ale nikt jej nie uruchomił.** Nie znamy stanu baterii, Jetson się nie znalazł.
- **Kod dla robota (`ros2_ws/`, `firmware/`) działa tylko w symulacji i na atrapie.**

## Kto co robi teraz

| Zespół | Ustalone na spotkaniu 23.12 | Potem (propozycja) |
|---|---|---|
| **Ramię** (Adam, Kacper) | dobrać konkretne części, znaleźć sklepy i ceny | wydruk próbek, mocowanie ramienia do bazy |
| **Embedded** (Oskar, Marcel B.) | Oskar: sprawdzić listę części i wysłać PDF, w miarę możliwości wypróbować micro-ROS | test bazy: zwarcia, jedno serwo, bateria |
| **Policy** (Konrad, Patryk) | Konrad: powtórzyć trening ACT na ramieniu 27/32, doczytać papery | ACT na 10, 25 i 50 demonstracjach w symulacji |
| **Infrastruktura** (Kuba, Marcel D.) | Marcel D.: podział linterów (#10); Kuba: `.gitignore` i CI dla ROS-a (#9) | – |
| **Patryk** | przejrzeć PDF Oskara, porównać obie wersje Dockera | wniosek o grant |

Obie wersje Dockera się uzupełniają: główny `Dockerfile` Kuby jest bazą, a `docker/` dokłada do niej symulację i narzędzia ROS-a.

**Czy baza się przewróci?** Z obliczeń zespołu ramienia: nie. Potrzeba ok. 3,05 kg, baza waży 4,15–4,65 kg, przy hamowaniu
bokiem do 1 m/s². Zostaje zmierzyć, gdzie baza ma środek ciężkości, bo w obliczeniach przyjęto, że pośrodku.

## Pieniądze

Całość (ramię i część rzeczy do bazy) to wstępnie **2500–3000 zł**. Dzielimy to na trzy progi, żeby brak pieniędzy nie
zatrzymał projektu:

1. **Teraz, do 500 zł:** drobnica do próbek i to, co wyjdzie z testu bazy. Tyle Patryk da od razu.
2. **Z grantu, koniecznie:** silniki i elektronika ramienia, bateria, bezpiecznik, komputer na robota.
3. **Z grantu, warunkowo:** nowe napędy kół (tylko jeśli serwa się nie nadają), IMU, zapasowe części.

Zakupy przez uczelnię idą przez przetargi, więc sklepy typu Alibaba raczej odpadają.

**Grant Rektora 2027:** wniosek do 8.01, u nas do 4.01. Wyniki 25.01, realizacja od 15.02.

## Kolejność

| Etap | Warunek startu | Co robimy |
|---|---|---|
| 1. Bez zakupów (I) | – | symulacja, próbki, test bazy, wniosek |
| 2. Baza jeździ (II–III) | test serw | firmware na Nano, jazda z klawiatury, odometria |
| 3. Ramię na stole (od II) | grant, próbki, próba barku | zakupy, druk, montaż, podnosi 100 g |
| 4. Ramię na bazie | etapy 2 i 3 | demonstracje, ACT i SmolVLA na robocie |

**Jeśli grantu nie będzie:** zostają symulacja, analiza ArmnetBench i jeżdżąca baza. To nadal wystarcza na publikację.

## Do decyzji na spotkaniu

- [ ] **Gdzie liczymy.** Propozycja: modele na mocnym komputerze, na robocie tylko sterowniki, kamery i pętla 100 Hz.
      Wtedy wystarczy Raspberry Pi i nie musimy szukać Jetsona.
- [ ] **Łokieć ramienia:** mocniejszy silnik czy ok. 50 g ładunku zamiast 100 g.
- [ ] **micro-ROS czy obecny firmware.** W repo jest już własny protokół UART z testami. Zmiana ma sens tylko, jeśli coś upraszcza.
- [ ] **Kto robi ArmnetBench.** Według planu trwa od listopada, a nikt go nie zaczął.
