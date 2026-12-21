# Propozycja: uchwyt silnika barku pod NEMA 17 z przekładnią

Stan na 21.12.2026. **To szkic do oceny przez zespół, nie decyzja.** Nie drukujcie go jeszcze na gotowo.
Pliki w `cad/step/` zostały bez zmian. Obecny `2_trzymacz_silnika.step` jest pod większy silnik (NEMA 23).

![Uchwyt (pomarańczowy), przekładnia, silnik, płyta i prawy stojak](podglad.png)

| Plik | Co to |
|---|---|
| `2_trzymacz_silnika_NEMA17_propozycja.step` | nowy uchwyt silnika barku |
| `1_gora_obrotowa_4_wkladki_propozycja.step` | płyta obrotowa z 2 dodatkowymi otworami pod wkładki M3 (razem 4 pod uchwyt) |

Płyta powstała z nowszej, roboczej wersji części, której nie ma jeszcze w `cad/step/`.

## Czy silnik pasuje

Silnik `17HS19-1684S-MG5`, dane z karty przekładni StepperOnline MG17-G5.

| Co | Potrzeba | Karta |
|---|---|---|
| siła boczna na wał | ok. 160 N przy 4 N·m w barku | **300 N** |
| moment na wyjściu | 0,75 N·m | 9 N·m |
| przekrój | najwyżej 42,3 mm (okno w stojaku) | 42 mm |
| długość z silnikiem | najwyżej 93 mm | 88 mm |
| otwory w kołnierzu | – | 4 × M4, głębokość 8 mm, na średnicy 35 mm |
| czop | najwyżej 2 mm | Ø25 × 2 mm |
| wał | co najmniej 18,5 mm | 21,5 mm, z czego 18 mm ma Ø8 |

## Czy części do siebie pasują

Policzone z plików STEP i modelu przekładni od producenta. Luzy są z modelu, wydruk może mieć je mniejsze.

![Złożenie uchwytu, płyty i przekładni oraz przekrój przez oś silnika](zlozenie.png)

| Co | Wynik |
|---|---|
| 4 otwory uchwytu i płyty | pokrywają się |
| czop Ø25 w otworze Ø25,4 | wchodzi, luz 0,2 mm dookoła |
| 4 otwory M4 w kołnierzu | trafiają w otwory uchwytu |
| przekładnia nad podłogą uchwytu | luz 0,62 mm |
| przekładnia a ściany boczne uchwytu | luz 0,70 mm z każdej strony |
| nachodzenie części na siebie | brak |

W płycie jest 8 takich samych otworów Ø4,72 o głębokości 4,2 mm. Położenie od środka płyty (x; y) w mm:

| Otwory | Położenie |
|---|---|
| **2 nowe, pod uchwyt** | (−17,0; ±31,2) |
| 2 stare, pod uchwyt | (25,7; ±31,2) |
| 4 stare, pod stojaki | (±43,0; ±47,2) |

Złożenia w STEP nie ma w repo: zajmuje 7,6 MB (limit to 5 MB) i zawiera model producenta. Ma je AB.

## Wyniki MES (skrypt, jeszcze bez kontroli w Inventorze)

PLA w poprzek warstw: E = 2500 MPa, ν = 0,35, wytrzymałość 25 MPa. Wymagany zapas: 3.
Naprężenie odczytane co najmniej 3 mm od utwierdzeń i miejsc przyłożenia sił.

| Część | 130 g w chwytaku | próba barku 4 N·m |
|---|---|---|
| nowy uchwyt | 4,8 MPa, **zapas 5,2** | 5,8 MPa, zapas 4,3 |
| płyta z 4 wkładkami | 3,3 MPa, **zapas 7,5** (z 2 wkładkami: 1,9) | 4,2 MPa, zapas 6,0 |

Płyta była liczona z uproszczoną bieżnią kulek. Dla układu z 2 wkładkami ten sam model daje 10,6 MPa zamiast 13,3 MPa
z dokładniejszych obliczeń, więc prawdziwy zapas płyty może być o ok. 20% mniejszy, czyli ok. 6.

## Siły do MES w Inventorze

STEP importować jako **Convert Model** i nie obracać części. Siły wpisywać przez **Use vector components**, jedną na całą grupę
ścian. Wartości dla 130 g w chwytaku.

**Uchwyt**

- Utwierdzenie: wnętrza 4 otworów Ø3,88 w uszach. Spodu nie utwierdzać, bo pasek ciągnie uchwyt do góry.
- Obciążenie na 5 ścianach razem (otwór Ø25,4 i 4 otwory Ø4,5):
  - siła [N]: Fx = 0, Fy = −23,4, Fz = 120,4
  - moment [N·mm]: Mx = −544, My = 1111, Mz = 164
- Kontrola: reakcja ok. (0; 23,4; −120,4) N.

**Płyta**

- Utwierdzenie: spód pierścienia bieżni i 4 otwory Ø3,88 przy środku.
- Obciążenia:

| Ściany | Fx, Fy, Fz [N] | Mx, My, Mz [N·mm] |
|---|---|---|
| lewy stojak: 2 otwory (−43,0; ±47,2) | 0; 11,7; −74,8 | −1511; 911; 145 |
| prawy stojak: 2 otwory (43,0; ±47,2) | 0; 11,7; −62,5 | −1511; −762; −145 |
| uchwyt: 4 otwory (−17,0; ±31,2) i (25,7; ±31,2) | 0; −23,4; 120,4 | 82; 794; 102 |

- Kontrola: reakcja ok. 17 N w osi Z i moment ok. 2,94 N·m w osi X.

## Montaż

1. Przykręcić płytę do koła `1_zebatka_108`, potem już nie ma dostępu do tych śrub.
2. Przykręcić przekładnię do uchwytu: 4 × M4×12 od strony paska.
3. Przykręcić uchwyt do płyty: 4 × M3×8.
4. Założyć koło 20 zębów piastą na zewnątrz.

## Co ustalić przed drukiem

- [ ] **Szerokość paska.** Uchwyt jest pod pasek 6 mm. Przy 9 mm trzeba go przerysować.
- [ ] **Napinanie paska.** Uchwyt nie ma regulacji, zakłada napinacz w `2_laczenie_stojakow`. Do sprawdzenia na oryginale.
- [ ] **Wymiary koła 20 zębów.** Przyjęto 16 mm długości i najwyżej 18 mm średnicy.
- [ ] **Ruch ramienia.** Kolizje sprawdzono tylko w pozycji ze złożenia. Tam ich nie ma, najmniejszy luz to 2,1 mm do stojaka.
- [ ] **Oś silnika w `urdf/arm.xacro`.** Uchwyt ma ją 102,2 mm pod barkiem, a URDF 91,1 mm.
