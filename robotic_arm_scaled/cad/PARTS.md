# Części w skali 27/32

Pierwsza cyfra w nazwie to numer osi. Wymiary w milimetrach. Pliki tworzą `tools/build_scaled_cad.py` i `tools/fix_print.py`.
Zęby GT2, łożyska 607, bieżnie i otwory na śruby też są poprawione. Pełny opis: [RAMIE.md](../RAMIE.md), rozdział 2.

**Nie drukujcie kompletu.** Część otworów jest już poprawiona, ale elementy z tabeli „Do przerysowania” nie będą działać. `1_gora_obrotowa` też **nie drukować**: zastępuje ją płyta z 4 wkładkami ([RAMIE.md](../RAMIE.md), D18).

## Już poprawione w STEP i STL

| Część | Poprawka |
|---|---|
| `1_zebatka_108`, `2_zebatka_108`, `3_zebatka_54`, `5_zebatka_54` | gniazdo łożyska 607: Ø19,15 zamiast 18,56 |
| `1_gora_podstawy_silnik`, `3_ramie_glowne`, `4_przejscie_lokiec`, `4_przedramie_silnik` | otwory na śruby M3 silnika NEMA 14: Ø3,4 |
| `4_przejscie_lokiec`, `4_przedramie_silnik` | otwór na kołnierz silnika: Ø22,4 |
| `4_na_wal_silnika` | otwór na wał 5 mm: Ø5,05 |
| `1_podstawa_duza`, `2_stojak_lewy`, `3_ramie_klapa` | otwór Ø7,0 na stalowy kołek zamiast drukowanego czopu |

Sprawdzone w CAD: rozstaw śrub wychodzi 26,16 mm (NEMA 14 ma 26 mm), a bryła silnika 35,2 mm nie koliduje z częścią, do której jest przykręcana. Kolizje i bezpieczne zakresy osi: [RAMIE.md](../RAMIE.md), rozdziały 8 i 9.

## Do przerysowania

| Część | Co zrobić |
|---|---|
| `2_trzymacz_silnika` | zmienić z NEMA 23 na NEMA 17 z przekładnią. Zastępuje go [uchwyt AB](propozycja_uchwyt_barku/README.md) ([RAMIE.md](../RAMIE.md), D18) |
| `6_trzymacz_serwa` | gniazdo zmienić z MG995 na MG92B; rozstaw otworów M2,5 do `5_zebatka_54` 13,92 → 12,56 (wzdłuż osi koła; drugi rozstaw 28,68 bez zmian) |
| `6_chwytak_sciana`, `6_palec_serwo` | otwory serwa i orczyka zmalały przy skalowaniu, dopasować do MG92B po zmierzeniu serwa |
| `6_chwytak_nakladka` | 3 otwory na śruby M2: Ø1,94 → Ø2,40 |

Otwory konstrukcyjne po skalowaniu: M5 → M4, M4 → M3, M3 → M2,5. Wkładki do otworów są dobrane w [RAMIE.md](../RAMIE.md), rozdział 4.
