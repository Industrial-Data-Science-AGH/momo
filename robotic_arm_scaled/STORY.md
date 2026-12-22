# Story: zmniejszone ramię na bazę Mecanum

**Jako** zespół mobilnego manipulatora
**chcemy** mieć lżejsze ramię dopasowane do bazy Mecanum,
**żeby** nagrywać demonstracje i porównywać polityki na jeżdżącym robocie, a nie tylko na stole.

## Kryteria akceptacji

- [ ] Ramię mieści się na bazie i jej nie przewraca przy pełnym wysięgu w bok.
- [ ] Podnosi 100 g na pełnym wysięgu, z chwytakiem.
- [ ] Przyjmuje kąty wszystkich osi w jednej komendzie i raportuje stan.
- [ ] `STOP` przerywa każdy ruch, a E-STOP odcina 24 V bez uszkodzenia ramienia.
- [ ] TF z robota zgadza się z pomiarem położenia chwytaka.

## Kroki

| Krok | Zadanie | Gotowe, gdy | Zespół |
|---|---|---|---|
| 0 | Zgoda autora i decyzja o ramieniu | mamy zgodę na użycie i publikację plików oraz wybrany wariant | prowadzący projekt |
| 1 | Pomiary | znamy masę bazy, rozstaw kół, napięcie baterii i długość przedramienia | embedded, ramię |
| 2 | **Próba barku na stole** | napęd przez 10 minut trzyma 4 N·m i nie gubi kroków | ramię, embedded |
| 3 | CAD | zębatki 108 / 54 / 27 mają profil GT2, gniazda serw i silnika barku pasują | ramię |
| 4 | Firmware | działa `STOP`, komenda kątów i raport stanu | embedded |
| 5 | Wydruk i montaż | ramię bazuje się i podnosi 100 g | ramię |
| 6 | Baza | ramię, LiDAR i zasilanie na bazie, próba przewrócenia zaliczona | ramię, embedded |

Krok 2 decyduje o reszcie. Jeśli się nie uda, zostajemy przy ramieniu 1:1 na stole.
Kroki 1 i 4 przydadzą się w każdym wariancie. URDF może od razu trafić do symulacji w MuJoCo.

## Co poprawić, krok po kroku

### 1. Pomiary (bez kupowania czegokolwiek)
- [ ] Zważyć bazę i zmierzyć rozstaw kół lewo–prawo.
- [ ] Zmierzyć napięcie baterii. Ramię potrzebuje 24 V.
- [ ] Zmierzyć przedramię od osi łokcia do osi nadgarstka: 228,6 mm (praca) czy 234,6 mm (CAD).
- [ ] Sprawdzić znak osi 4 i 6 oraz model LiDAR-a.
- [ ] Wpisać wyniki do `urdf/arm.xacro`, `urdf/demo/base.xacro` i `urdf/demo/lidar.xacro`.

### 2. Próba barku
- [ ] Sprawdzić w karcie katalogowej dopuszczalny moment przekładni 5:1 (17HS19-1684S-MG5).
- [ ] Zmontować silnik, pasek i koło 108 zębów, obciążyć 4 N·m na 10 minut.
- [ ] Sprawdzić temperaturę silnika i czy nie zgubił kroków.

### 3. CAD (szczegóły w `cad/PARTS.md`)
- [x] Dodać zęby GT2 w kołach 108 i 54, zaprojektować koło pośrednie 54/27.
- [ ] Przerobić `2_trzymacz_silnika` z NEMA 23 na NEMA 17 z przekładnią. Zastępuje go [uchwyt AB](cad/propozycja_uchwyt_barku/README.md) ([RAMIE.md](RAMIE.md), D18).
- [ ] Przerobić gniazda i orczyki z MG995 na MG92B.
- [x] Dobrać bieżnie do kulek 4 mm.
- [x] Pogłębić gniazdo łożyska w `5_zebatka_54` do 6 mm i dopasować czopy do otworu 7 mm.
- [ ] Sprawdzić kolizje w całym złożeniu z silnikami, potem dobrać długości pasków.

### 4. Firmware
- [ ] `STOP` ma przerywać każdy ruch i czyścić bufor.
- [ ] Dodać komendę z kątami wszystkich osi i raport kątów kilkadziesiąt razy na sekundę.
- [ ] Wysyłać `IK_DONE` dopiero po zakończeniu ruchu.
- [ ] Aktualizować `currentPosFloat` po ruchach `R` i `M`.
- [ ] Dodać krańcówki osi 4 i 5.
- [ ] Odrzucać cele, przy których nadgarstek wypada za osią ramienia.
- [ ] Wpisać stałe dla 27/32 (są w PDF-ie).

### 5. Zasilanie i bezpieczeństwo
- [ ] Zabezpieczyć luźne przewody na bazie, dodać bezpiecznik i E-STOP na 24 V.
- [ ] Ustalić, co trzyma ramię po odcięciu zasilania.

### 6. Symulacja
- [ ] Lista dla zespołu symulacji jest w [SIM.md](SIM.md). Można zacząć od razu, bez sprzętu.

## Poza zakresem

Trening polityk, dokładny model bazy i PCB. PCB robimy dopiero po kroku 5.
