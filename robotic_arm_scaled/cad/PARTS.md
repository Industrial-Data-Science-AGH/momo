# Części w skali 27/32

Pierwsza cyfra w nazwie to numer osi. Wymiary w milimetrach. Pliki tworzy `tools/build_scaled_cad.py`.

**Nie drukujcie kompletu.** Część otworów jest już poprawiona, ale elementy z tabeli „Do przerysowania” nie będą działać.

## Już poprawione w STEP i STL

| Część | Poprawka |
|---|---|
| `1_zebatka_108`, `2_zebatka_108`, `3_zebatka_54`, `5_zebatka_54` | gniazdo łożyska 607: Ø19,15 zamiast 18,56 |
| `1_gora_podstawy_silnik`, `3_ramie_glowne`, `4_przejscie_lokiec`, `4_przedramie_silnik` | otwory na śruby M3 silnika NEMA 14: Ø3,4 |
| `4_przejscie_lokiec`, `4_przedramie_silnik` | otwór na kołnierz silnika: Ø22,4 |
| `4_na_wal_silnika` | otwór na wał 5 mm: Ø5,05 |

Sprawdzone w CAD: rozstaw śrub wychodzi 26,16 mm (NEMA 14 ma 26 mm), a bryła silnika 35,2 mm nie koliduje z częścią, do której jest przykręcana. Kolizji z pozostałymi częściami nie sprawdzano.

## Do przerysowania

| Część | Co zrobić |
|---|---|
| `1_zebatka_108`, `2_zebatka_108`, `3_zebatka_54`, `5_zebatka_54` | dodać zęby GT2 (108 lub 54). Pasek ma stały skok 2 mm, więc zębów nie wolno skalować |
| koło pośrednie (w oryginale `zebatka_64_32`, prawdopodobnie oś 3) | zaprojektować 54/27 zębów, nie ma go w złożeniu |
| `2_trzymacz_silnika` | zmienić z NEMA 23 na NEMA 17 z przekładnią |
| `6_trzymacz_serwa`, `6_chwytak_sciana`, `6_palec_serwo` | gniazda i orczyki zmienić z MG995 na MG92B |
| `1_podstawa_duza`, `1_gora_podstawy_nie_obrotowa`, `1_gora_obrotowa`, `3_lokiec_*`, `4_przejscie_*` | bieżnie kulek: 5 mm po skalowaniu daje 4,2 mm, dobrać do kulek 4 mm |
| `5_zebatka_54` | gniazdo łożyska ma 5,4 mm głębokości, a 607 ma 6 mm szerokości |
| czopy pod łożyska | po skalowaniu mają ok. 6,75 mm, a otwór 607 ma 7 mm |

Otwory konstrukcyjne po skalowaniu: M5 → M4, M4 → M3, M3 → M2,5. Otwory pod wkładki gwintowane trzeba dobrać do wkładek.
