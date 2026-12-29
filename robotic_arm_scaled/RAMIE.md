# Ramię 27/32: opis techniczny

Szczegóły części, próbek, obliczeń, zakupów i podjęte decyzje. Stan prac i zadania: [PODSUMOWANIE.md](PODSUMOWANIE.md). Wymiary w milimetrach, Ø to średnica.
Uzasadnienie skali: [docs/propozycja.pdf](docs/propozycja.pdf). Kroki projektu: [STORY.md](STORY.md). Uchwyt silnika barku: [cad/propozycja_uchwyt_barku](cad/propozycja_uchwyt_barku/README.md).

## 1. Stan w skrócie
- Jest 31 części: 24 poprawione, 2 dobre po samym skalowaniu, 5 do przerysowania (rozdział 2).
  Bez poprawek: `4_przejscie_nakladka`, `6_palec_bierny`.
- Materiał: PLA. **Najpierw próbki (rozdział 3), potem całe ramię.**
- MES dla mas ze slicera, 100 g: wymagany zapas 3 mają wszystkie policzone części oprócz czterech: `4_przedramie_silnik` 2,6, `4_przedramie_klapa` 2,7, `3_ramie_glowne` 2,8 i `3_lokiec_silnik` 2,9. Przy 130 g z osprzętem mają 2,4–2,5 (rozdział 5). Zapas 2,3–3 jest przyjęty, sprawdza go próba obciążenia. Kontroli w Inventorze jeszcze nie było.
- Najsłabsze są napędy: łokieć nie ma zapasu przy 100 g (D22), a pasek barku czeka na próbę (D19). Wał barku wystarcza: producent potwierdził 300 N (rozdział 6).
- Baza z ramieniem nie przewróci się przy hamowaniu bokiem do 1 m/s²: jest cięższa, niż potrzeba (rozdział 5).

- Czopy z PLA pod łożyska osi 1 i koła pośredniego osi 3 zastąpiły stalowe kołki (D24). Zapas wzrósł z 0,9–1,4 do ponad 3 (rozdział 5).

**Co i kiedy drukować:** jedna tabela w rozdziale 2 („Druk”). Dopóki nie ma próbek, nie drukować żadnej części ramienia.

## 2. Części
Pliki: `cad/step/` i `cad/stl/`. Pierwsza cyfra nazwy to numer osi. Luzy są stałymi na górze `tools/fix_print.py`.

### Poprawione
| Część | Co zmienione |
|---|---|
| `1_zebatka_108`, `2_zebatka_108` | zęby GT2, Ø zewnętrzna 68,25; wieńce 11,8 i 12,7; gniazda 607 |
| `3_zebatka_54`, `5_zebatka_54` | zęby GT2, Ø zewnętrzna 33,87; wieńce 12,7 i 9,3; gniazda 607; w `5_zebatka_54` kołnierze Ø36,87 |
| `3_kolo_posrednie_54_27` (nowe) | koło osi 3: 54 zęby (Ø33,87) i 27 zębów (Ø16,68), gniazda 607 z obu stron, kołnierz Ø36,87 × 1 |
| `tulejka_lozyska_607` (nowa) | Ø6,80 × 6,0, otwór Ø3,21 na śrubę M2,5; potrzeba 5 szt. |
| `2_stojak_lewy` | zamiast drukowanego czopu otwór Ø7,0 × 12 na stalowy kołek (D2) |
| `1_podstawa_duza`, `3_ramie_klapa` | zamiast drukowanego czopu otwór Ø7,0 na wylot (10,97 i 23,20) na stalowy kołek, pod oporą łożyska nasada Ø16 (D24). Opora Ø8,44 bez zmian |
| `2_stojak_prawy_silnik` | skos 45° × 0,6 u nasady słupka tulejki J2 (D25) |
| `4_na_wal_silnika` | otwór D na wał Ø5 z płaskiem, dno 25,0 od kołnierza silnika (D6, D17) |
| `4_przedramie_klapa` | płyta przy łożysku J5 grubsza o 2,6 i kołnierz 45° × 2 (D3) |
| `1_gora_podstawy_silnik`, `3_ramie_glowne`, `4_przejscie_lokiec`, `4_przedramie_silnik` | otwory M3 silnika NEMA 14 Ø3,40; w dwóch ostatnich otwór na czop silnika Ø22,4 |
| `1_podstawa_silnik_dol`, `2_laczenie_stojakow`, `3_ramie_glowne`, `4_przedramie_silnik` | kanały nakrętek M4 7,20 (N7) |
| `1_podstawa_duza`, `1_podstawa_silnik_dol` | uszy do płyty bazy (D23): 4 na okręgu R96 pod 45° i 2 po bokach z tyłu; grubość 8, otwór Ø4,5, miejsce na podkładkę Ø12, przejście w ściankę R5. Obrys `1_podstawa_duza` bez zmian (168,75 × 168,75) |
| `1_podstawa_silnik_dol` | zakładki M3 do `1_podstawa_duza` grubsze o 2 (było 2,45), z gniazdem Ø6,2 na łeb. Śruba M3 bez zmian |
| `3_ramie_glowne`, `3_lokiec_silnik`, `4_przedramie_klapa` | gniazda łbów M2 Ø4,20 i przeloty Ø2,40 (N7), w klapie płaskie gniazdo przy wszystkich 4 śrubach |
| `3_lokiec_lacznik`, `3_ramie_klapa`, `4_przedramie_silnik` | otwory pod wkładki M2 Ø3,20 (N6) |
| `1_podstawa_silnik_dol`, `1_gora_podstawy_nakladka`, `3_ramie_glowne`, `3_ramie_klapa`, `4_przedramie_silnik` | nowe odległości osi pod paski z typowych długości (rozdział 6): silniki osi 1, 3 i 5 oraz koło pośrednie przesunięte, dwie części podstawy skrócone |
| `4_na_wal_silnika`, `4_przejscie_lokiec`, `2_stojak_prawy_silnik`, `3_lokiec_silnik`, `3_ramie_glowne`, `4_przedramie_silnik`, `4_przedramie_klapa`, `5_zebatka_54` | otwory pod wkładki M2,5 powiększone do Ø4,00 |
| 9 części z bieżniami (opis niżej) | rowki i kieszenie pod kulki 4 mm (N4) |

### Bieżnie kulkowe
Jedna część ma rowek, druga kieszenie. Promień rowka i kieszeni 2,20 (kulka 2,0 + luz 0,2).
- Oś 1: `1_gora_obrotowa` (80 kieszeni) na rowku `1_gora_podstawy_nie_obrotowa`; `1_gora_podstawy_nie_obrotowa` (50) na rowku `1_zebatka_108`.
- Łokieć: `3_lokiec_lacznik` (25) na rowku `3_zebatka_54`; `4_przejscie_lokiec` (20) na rowku `3_lokiec_lacznik`.
- Oś 4: `4_przejscie_przedramie` (15) na rowku `4_na_wal_silnika`; `4_przedramie_silnik` (11) na rowku `4_przejscie_przedramie`. Klapa nie ma kieszeni, bo zamyka się z boku i kulek nie dało się włożyć. 11 kulek leży na łuku 225°, więc trzymają oś przy każdym jej obrocie.
- Najcieńsza ścianka między kieszeniami to 1,23 w `1_gora_obrotowa`. W złożeniu części stykają się czołami, w rzeczywistości kulki trzymają je w odstępie ok. 0,27 pod ciężarem (najwyżej 0,675).

### Do przerysowania
| Część | Co zrobić |
|---|---|
| `2_trzymacz_silnika` | z NEMA 23 na NEMA 17 z przekładnią. Zastępuje go [przyjęty uchwyt](cad/propozycja_uchwyt_barku/README.md) (D18), do przeniesienia do `cad/step/`; wymagania: D5 i D13 |
| `6_trzymacz_serwa` | gniazdo z MG995 na MG92B; rozstaw otworów M2,5 do `5_zebatka_54` 13,92 → 12,56 (wzdłuż osi koła; drugi rozstaw 28,68 bez zmian) |
| `6_chwytak_sciana`, `6_palec_serwo` | otwory serwa i orczyka zmalały przy skalowaniu, prawdopodobnie wystarczy wrócić do wymiarów oryginału (najpierw zmierzyć MG92B); otwory Ø2,53 pod wkładki M2 powiększyć |
| `6_chwytak_nakladka` | 3 otwory na śruby M2: Ø1,94 → Ø2,40, teraz śruba nie przejdzie |

### Druk
**Wszystko z PLA** (D14), tylko pasy i dystanse do bazy z PETG. Warstwa 0,2. Części nośne: 4 obrysy, 5 warstw góry i dołu, wypełnienie 40% gyroid. Oba stojaki: 5 obrysów, 50% gyroid.
- `2_zebatka_108`: oś pionowo. Połówki ramienia i przedramienia (`3_ramie_*`, `4_przedramie_*`): na zewnętrznej płaskiej ściance.
- Stojaki `2_stojak_*`: na zewnętrznej bocznej ściance, w lewym otwór kołka do góry.
- `1_podstawa_duza`: spodem w dół. Otwory na kołki są wtedy pionowe w `1_podstawa_duza`, `2_stojak_lewy` i `3_ramie_klapa`.

„Po próbkach” oznacza: tak, gdy próbki o tych numerach (rozdział 3) wyjdą dobrze. Obrys to długość × szerokość × wysokość na stole, bez obwódki i podpór.
**Żadna część nie jest większa niż 220 × 220.** Na stole 180 × 180 nie zmieszczą się tylko `3_ramie_glowne` i `3_ramie_klapa`: położone po skosie potrzebują 183,5 × 183,5.

| Część | Drukować? | Próbki | Materiał | Obrys | Co blokuje |
|---|---|---|---|---|---|
| `1_podstawa_duza` | po próbkach | 4, 8, 9 | PLA | 168,7 × 168,7 × 19,4 | kontrola w Inventorze |
| `1_podstawa_silnik_dol` | po próbkach | 8, 9 | PLA | 124,6 × 89,9 × 21,1 | kontrola w Inventorze |
| `1_gora_podstawy_silnik` | po próbkach | 9, 12 | PLA | 84,4 × 59,1 × 8,0 | — |
| `1_gora_podstawy_nakladka` | po próbkach | 9 | PLA | 84,4 × 33,4 × 6,7 | — |
| `1_gora_podstawy_nie_obrotowa` | po próbkach | 6, 7, 9, 11 | PLA | 168,7 × 168,7 × 6,8 | — |
| `1_zebatka_108` | po próbkach | 1, 3, 6, 7, 8 | PLA | 101,2 × 101,2 × 16,0 | — |
| płyta AB `1_gora_obrotowa_4_wkladki_propozycja` | po próbkach | 8, 9, 11 | PLA | 168,8 × 168,8 × 6,3 | kontrola w Inventorze, brak STL i przeniesienia do `cad/step/` |
| uchwyt AB `2_trzymacz_silnika_NEMA17_propozycja` | po próbkach | 9 | PLA | 74,0 × 55,0 × 49,1, ułożenie do ustalenia | jak wyżej |
| `1_gora_obrotowa`, `2_trzymacz_silnika` | **nie** | — | — | 168,7 × 168,7 × 6,3 i 109,0 × 15,2 × 73,1 | zastępują je płyta i uchwyt AB (D18) |
| `2_stojak_lewy` | po próbkach | 4, 9 | PLA | 164,8 × 113,9 × 17,7 | — |
| `2_stojak_prawy_silnik` | po próbkach | 5, 8, 9 | PLA | 164,8 × 113,9 × 17,7 | — |
| `2_laczenie_stojakow` | po próbkach | 8, 9 | PLA | 74,2 × 70,7 × 19,4 | — |
| `2_zebatka_108` | po próbkach | 1, 3, 8 | PLA | 76,8 × 75,9 × 67,5 | — |
| `3_ramie_glowne` | po próbkach | 5, 8, 9, 12 | PLA | 192,0 × 68,6 × 33,8 | — |
| `3_ramie_klapa` | po próbkach | 4, 8, 9 | PLA | 192,0 × 67,5 × 33,8 | — |
| `3_kolo_posrednie_54_27` | po próbkach | 2, 3, 10 | PLA | 42,2 × 42,2 × 33,8 | sprawdzić na oryginale, jak siedzi (rozdział 8) |
| `3_zebatka_54` | po próbkach | 2, 3, 6, 7, 8 | PLA | 58,2 × 58,2 × 38,0 | — |
| `3_lokiec_lacznik` | po próbkach | 6, 7, 8, 9 | PLA | 93,7 × 69,1 × 33,8 | — |
| `3_lokiec_silnik` | po próbkach | 5, 8, 9 | PLA | 93,7 × 69,9 × 33,8 | — |
| `4_przejscie_lokiec` | po próbkach | 6, 7, 8, 9, 12 | PLA | 67,5 × 67,5 × 46,4 | — |
| `4_przejscie_nakladka` | po próbkach | 9 | PLA | 67,5 × 67,5 × 4,2 | — |
| `4_przejscie_przedramie` | po próbkach | 6, 7, 9 | PLA | 50,6 × 50,6 × 6,3 | — |
| `4_na_wal_silnika` | po próbkach | 6, 7, 8, 12 | PLA | 41,3 × 41,3 × 44,7 | — |
| `4_przedramie_silnik` | po próbkach | 5–9, 12, 13 | PLA | 180,2 × 42,9 × 31,0 | — |
| `4_przedramie_klapa` | po próbkach | 5, 8, 9 | PLA | 180,2 × 42,2 × 11,8 | — |
| `5_zebatka_54` | po próbkach | 2, 3, 8 | PLA | 41,2 × 36,9 × 18,6 | — |
| `tulejka_lozyska_607` (5 szt.) | **tak**, jest próbką 5 | 5 | PLA | 6,8 × 6,8 × 6,0 | — |
| `6_trzymacz_serwa` | **nie** | — | PLA | 50,6 × 27,8 × 25,5 | przerysować po zmierzeniu MG92B |
| `6_chwytak_sciana` | **nie** | — | PLA | 67,5 × 64,1 × 16,0 | jak wyżej |
| `6_chwytak_nakladka` | **nie** | — | PLA | 67,5 × 64,1 × 5,1 | powiększyć 3 otwory M2 |
| `6_palec_serwo`, `6_palec_bierny` | **nie** | — | PLA | 115,4 × 37,4 × 8,4 | `6_palec_serwo` do przerysowania, drugi razem z nim |
| `przymiar_pas` (4 szt.), `przymiar_rog_plyty` | **tak**, teraz | — | dowolny | 188,4 × 12,0 × 1,2 i 77,1 × 74,5 × 2,0 | — |
| `dystans_1`, `_2`, `_3`, `_5` | **tak**, do przymiarki | — | PETG | 51,9 × 12,0 × od 1 do 5 | — |
| `pas` (4 szt.) | po przymiarce | — | PETG | 188,4 × 12,0 × 3,0 | przymiarka na robocie (rozdział 5) |

## 3. Próbki
Pliki: `cad/test/` (12 próbek w STEP i STL) oraz tulejka z `cad/stl/`. Druk ok. 3–4 h: PLA, warstwa 0,2, ściany ≥ 3, bez podpór. Ta sama drukarka, filament i ustawienia co do części.

| # | Próbka | Potrzebne | Dobrze, gdy | Za ciasno → za luźno (`tools/fix_print.py`) |
|---|---|---|---|---|
| 1 | `probka_gt2_108` | pasek GT2 6 mm | pasek wchodzi palcem i nie przeskakuje po naciągnięciu | `LUZ_ZEBA` +0,05 → −0,05 (min. 0,1); pasek siedzi za wysoko: `LUZ_ZEBA_GLEB` 0,05–0,1 |
| 2 | `probka_gt2_54` | pasek GT2 6 mm | jak 1; pasek nie zsuwa się z wieńca | jak 1; kołnierz: `KOLNIERZ_NAD_ZEBAMI` |
| 3 | `probka_gniazdo_607` | łożysko 607ZZ | wchodzi kciukiem, bez luzu, równo z czołem albo 0,05 niżej | `GNIAZDO_607_SR` +0,05 → −0,05; głębokość: `GNIAZDO_607_GLEB` |
| 4 | `probka_czop_607` | pręt Ø7 h9, łożysko 607ZZ, wiertło Ø7,0 | po rozwierceniu pręt wchodzi ciasno i stoi prosto; łożysko siada na małej oporze Ø8,44, nie dotyka szerokiej nasady Ø16 i lekko się kręci | rozwiercić jeszcze raz, nie zmieniać pliku; za luźno: kołek na klej |
| 5 | `tulejka_lozyska_607` | łożysko 607ZZ, śruba M2,5 | łożysko nasuwa się ręką, nie chybocze; pierścień wewnętrzny dociśnięty, zewnętrzny się kręci | `LUZ_CZOPU` 0,25–0,3 → 0,1–0,15; długość: `TULEJKA_DL` |
| 6, 7 | `probka_bieznia_przejscie_przedramie` i `probka_bieznia_na_wal_silnika` (para) | ok. 5 kulek 4 mm | kulki wchodzą i nie wypadają; złożone obracają się płynnie, luz osiowy do ok. 0,3 | `LUZ_KULKI` +0,05 → −0,05 |
| 8 | `probka_wkladki` | wkładki M3, M2,5, M2; lutownica | wkładka wchodzi prosto, śruba trzyma, cienka ścianka się nie rozrywa (wybrzuszenie < 0,2 jest OK) | **zgłosić, otworów nie zmieniać bez decyzji zespołu**; pęka ścianka 0,51: D1; wkładka M2 wpada luźno: `WKLADKA_M2_OTWOR` −0,1 |
| 9 | `probka_przeloty_nakretka` | śruby M2, M2,5, M3, M4, nakrętka M4 | śruby przechodzą, łby się chowają, nakrętka wchodzi i się nie obraca | `PRZELOT_M2` 2,5; `LUZ_LBA` +0,1; `LUZ_NAKRETKI` +0,1 → −0,1; inne przeloty: zgłosić |
| 10 | `probka_gt2_27` | pasek GT2 6 mm | jak 1; tu przeskok widać najwcześniej | `LUZ_ZEBA` jak 1 |
| 11 | `probka_bieznia_gora_obrotowa` | ok. 9 kulek 4 mm | ścianki 1,23 i kołnierzyki całe, kulki nie wypadają | `LUZ_KULKI` jak 6; ścianki rozwarstwione: zgłosić |
| 12 | `probka_nema14` | silnik NEMA 14, 4 śruby M3×6 | wał wchodzi na 17,25 i piasta się na nim nie obraca; czop Ø22 bez luzu > 0,2; śruby trafiają w gwinty | `LUZ_PLASKA` w górę → w dół; okrągła część otworu albo płyta nie pasuje: zgłosić |
| 13 | `probka_wkladka_m2_kieszenie` | wkładka M2, lutownica, 2 kulki 4 mm | po wtopieniu wkładki ścianka 0,51 nie jest wypchnięta do kieszeni, a kulki wchodzą i kręcą się jak przedtem | **zgłosić**: wtedy w 2 dolnych otworach plan B (D1), śruba wprost w plastik |

- **Ułożenie:** 1, 2 i 10 płasko, zęby pionowo; 3 gniazdem do góry; 4 oporą łożyska do góry; 6 i 7 bieżnią do góry; 8 i 9 dużą płaską ścianą w dół;
  11 kieszeniami do góry; 12 płyta płasko, piasta wejściem otworu w dół; 13 płaską ścianką naprzeciwko otworu w dół (tak jak drukuje się część), bez podpór w kieszeniach.
- **Próbka 8, od ściętego narożnika:** Ø4,72 / 4,56 / 3,38 / 3,54 / 3,71 / 3,20, na końcu Ø3,20 w żebrze 4,22 (ścianka 0,51, jak na dnie otworu w `3_lokiec_lacznik`). Na tylnej krawędzi: M2,5 Ø4,00 (ścianka 1,6) / M2,5 Ø4,00 (ścianka 1,0, jak w `5_zebatka_54`) / M3 Ø4,40 (gdyby Ø4,72 był za luźny: `WKLADKA_M3_OTWOR`).
- **Próbka 9, od ściętego narożnika:** M3 Ø3,40 / M3 Ø3,88 / M2,5 Ø2,78 / M2 Ø2,40 / M4 Ø4,72 z kanałem nakrętki 7,2.
- **Próbka 4** to środek `1_podstawa_duza` z całym otworem na kołek (D24).
- **Próbka 13** to wycinek `4_przedramie_silnik`: jeden dolny otwór M2 i 2 kieszenie kulek.
- **Po zmianie luzu:** uruchomić skrypty (rozdział 9) i wydrukować próbkę jeszcze raz.

| Próbka | Drukarka, filament, dysza | Wynik | Nowa wartość parametru |
|---|---|---|---|
| 1 `probka_gt2_108` | | | |
| 2 `probka_gt2_54` | | | |
| 3 `probka_gniazdo_607` | | | |
| 4 `probka_czop_607` | | | |
| 5 `tulejka_lozyska_607` | | | |
| 6, 7 `probka_bieznia_przejscie_przedramie`, `probka_bieznia_na_wal_silnika` | | | |
| 8 `probka_wkladki` | | | |
| 9 `probka_przeloty_nakretka` | | | |
| 10 `probka_gt2_27` | | | |
| 11 `probka_bieznia_gora_obrotowa` | | | |
| 12 `probka_nema14` | | | |
| 13 `probka_wkladka_m2_kieszenie` | | | |

## 4. Śruby, wkładki, łożyska, kulki
### Połączenia
Śruby ISO 4762 (imbus, łeb walcowy), klasa 8.8 albo A2; „niski łeb” to DIN 7984. Długości i osie zmierzone w CAD-zie po obu stronach połączenia.

| Śruba | Połączenia: dociskana część → część z wkładką (szt.) |
|---|---|
| M3×6 | stojaki `2_stojak_*` (2 + 2) → płyta AB; `1_podstawa_silnik_dol` → `1_podstawa_duza` (2); `1_gora_podstawy_nakladka` → `1_podstawa_silnik_dol` (2) |
| M3×6 | `3_lokiec_silnik` → `3_ramie_glowne` (2); `3_lokiec_lacznik` → `3_ramie_klapa` (2); silniki NEMA 14 (16), jeśli gwint w silniku ma głębokość ≥ 3,5 |
| M3×8 | uchwyt barku AB → płyta AB (4); `1_gora_podstawy_silnik` → `1_podstawa_silnik_dol` (4); `2_stojak_lewy` (1) i `2_stojak_prawy_silnik` (2) → `2_laczenie_stojakow`; `3_ramie_glowne` (2) i `3_ramie_klapa` (2) → `2_zebatka_108` |
| M3×8 niski łeb | `1_gora_podstawy_nie_obrotowa` → `1_podstawa_duza` (3); zwykły łeb trze o płytę obrotową |
| M3×12 | płyta AB → `1_zebatka_108` (4) |
| M3×14 | `4_przejscie_lokiec` → `3_zebatka_54` (2) |
| M2,5×4 | `4_przejscie_nakladka` → `4_przejscie_lokiec` (2) |
| M2,5×6 | `4_przejscie_przedramie` → `4_przejscie_lokiec` (2); `6_trzymacz_serwa` → `5_zebatka_54` (4) |
| M2,5×8 | tulejki łożysk (5) → `2_stojak_prawy_silnik`, `3_lokiec_silnik`, `3_ramie_glowne`, `4_przedramie_silnik`, `4_przedramie_klapa` |
| M2,5×12 | `4_przedramie_silnik` → `4_na_wal_silnika` (4), łby w gniazdach o głębokości 1,5 |
| M2×16 | `3_ramie_glowne` → `3_ramie_klapa` (4); `3_lokiec_silnik` → `3_lokiec_lacznik` (2) |
| M2×5 | `4_przedramie_klapa` → `4_przedramie_silnik` (4); `6_chwytak_nakladka` → `6_chwytak_sciana` (3) |
| M4×12 | uchwyt barku AB → gwint w kołnierzu przekładni (4) |
| M4×20 | napinacze osi 2, 3 i 5 (8), na każdej śrubie 2 nakrętki ISO 4032 |
| M4×16 niski łeb | napinacz osi 1 w `1_podstawa_silnik_dol` (2), na każdej śrubie 2 niskie nakrętki ISO 4035 |
| M4×30 (płyta aluminiowa 4: M4×25) | `1_podstawa_duza` (4) i `1_podstawa_silnik_dol` (2) → płyta bazy, na wylot, podkładka Ø12 z obu stron, nakrętka samohamowna od spodu (D23) |
| M4×20 stożkowa, ISO 10642 (płyta aluminiowa 4: M4×16) | płyta → kątownik pasa (4), łeb od spodu równo z płytą, u góry podkładka Ø12 i nakrętka samohamowna |
| M4×16 | kątownik → pas (8), podkładka zwykła Ø9 z obu stron, nakrętka samohamowna |
| M3×30 (długość potwierdzić przy przymiarce) | pas i dystanse → rama środkowa bazy (20), nakrętki w szczelinie ramy |

- M2×16 wchodzi na 2,8 (łokieć) i 3,0 (ramię). W łokciu wkładka jest spiłowana do 2,5 i śruba łapie ją na całej długości. M2×18 w łokciu dobija do dna.
- M2,5×12 wchodzi w otwór na 4,22, czyli przechodzi przez całą wkładkę (4,0) i kończy się równo z dnem. Gdy kulki trzymają części w odstępie (2 × ok. 0,27), wchodzi na ok. 3,7. Śruba dłuższa niż 12 oparłaby się o dno i nie docisnęła.
- **Napinacz, od łba:** ścianka, nakrętka 1, pierścień 4 × 5 × 0,5, 2 łożyska 684 ZZ, pierścień, nakrętka 2. Pierścień dotyka tylko pierścienia wewnętrznego łożyska.
- Oś 1: M4×16 z dwiema niskimi nakrętkami wystaje 0,07 za drugą, która trzyma na całej wysokości (ok. 3 zwoje).

### Ile kupić (z zapasem)
| Część | Potrzeba | Kupić | Wymagania |
|---|---|---|---|
| M3×6 / M3×8 / M3×12 / M3×14 | 28 / 15 / 4 / 2 | 32 / 18 / 5 / 3 | łeb ≤ Ø5,5 |
| M3×8 niski łeb, DIN 7984 | 3 | 4 | łeb ≤ Ø5,5, wysokość ≤ 2,0 |
| M2,5×4 / M2,5×6 / M2,5×12 | 2 / 6 / 4 | 3 / 8 / 5 | łeb ≤ Ø4,5 |
| M2,5×8 | 5 | 6 | łeb ≤ Ø4,5, wysokość ≤ 2,5 |
| M2×16 / M2×5 | 6 / 7 | 8 / 9 | łeb ≤ Ø3,8 |
| M4×20 / M4×16 niski łeb, DIN 7984 | 8 / 2 | 10 / 3 | łeb ≤ Ø7,0, niski: wysokość ≤ 2,8 |
| M4×12 do kołnierza przekładni barku | 4 | 5 | wchodzi 7,0 w gwint o głębokości 8 |
| nakrętka M4 ISO 4032 / niska ISO 4035 | 16 / 4 | 20 / 6 | 7 pod klucz, wysokość 3,2 / 2,2 |
| pierścień dystansowy 4 × 5 × 0,5 | 20 | 24 | Ø zewn. ≤ 5,2; sklepu z tym wymiarem nie potwierdziliśmy, awaryjnie plasterki z rurki mosiężnej Ø5 |
| **mocowanie do bazy (D23):** M4×30 / M4×20 stożkowa / M4×16 | 6 / 4 / 8 | 8 / 6 / 10 | przy płycie aluminiowej 4: M4×25 / M4×16 stożkowa / M4×16 |
| M3×30, nakrętka M3, podkładka M3 Ø7 (**kupić po przymiarce**) | 20 / 20 / 40 | 25 / 25 / 50 | długość dla dystansów 15; przy 11 wystarczy M3×25, przy 18 potrzeba M3×30–35 |
| nakrętka samohamowna M4, DIN 985 | 18 | 22 | wysokość 5 |
| podkładka powiększona M4, DIN 9021 / zwykła M4 | 16 / 16 | 20 / 20 | Ø12 × 1 / Ø9 |
| kątownik stalowy 25 × 25 × 2, szerokość 30 | 4 | 5 | w poziomym ramieniu szczelina 4,5 × 16,5 wzdłuż robota, 12,5 od pionowej ścianki; w pionowym 2 otwory Ø4,5, 9 i 19 nad płytą |
| płyta 260 × 266: sklejka 10 albo aluminium 4 | 1 | 1 | ciąć dopiero po przymiarce |
| pasy: PETG ok. 100 g albo płaskownik aluminiowy 12 × 3 | 4 × 189 | 1 m | dystanse zawsze drukowane |
| guma 1 mm, pasek 30 × 260 | 2 | 2 | między płytą a obudową (propozycja) |
| łożysko 684 ZZ (4 × 9 × 4) | 20 | 22 | rolki napinaczy, 2 na śrubę |
| wkładka M3 | 36 (+4 do sprawdzenia) | 45 | Ø zewn. ok. 5, długość ≤ 4,2, zalecany otwór 4,5–4,8 (w częściach Ø4,72 i Ø4,56) |
| wkładka M2,5 | 17 (+5 do sprawdzenia) | 20 (+6) | Ø zewn. 4,6, długość 4,0, zalecany otwór 4,0 (w częściach Ø4,00; w 5 do sprawdzenia nadal Ø3,54 i Ø3,38) |
| wkładka M2 | 10 (+6 chwytak) | 11 (+7) | Ø zewn. ≤ 3,6, długość ≤ 3,0, zalecany otwór 3,2 |
| łożysko 607ZZ (7 × 19 × 6) | 8 | 10 | osłony ZZ lub 2RS |
| kulka stalowa 4,000 ± 0,01 | 201 | 300 | stal łożyskowa albo nierdzewna, klasa G100 lub lepsza |

- Wkładki najpierw sprawdzić na próbce 8, potem kupić komplet. Karta wkładki musi podawać zalecany otwór. Wymiary M2,5 są z [karty CNC Kitchen](https://3djake.com/cnc-kitchen/threaded-inserts-m25-standard).
- 4 wkładki M3 do sprawdzenia na oryginale: 2 osie, na których `3_zebatka_54` i `4_przejscie_lokiec` mają otwory pod wkładkę z obu stron.
- 5 wkładek M2,5 do sprawdzenia: `1_gora_podstawy_nakladka` (2 × Ø3,54, rozstaw 19,5 po skróceniu części), `3_lokiec_lacznik` (2 × Ø3,54, rozstaw 27,1) i `2_zebatka_108` (1 × Ø3,38). W złożeniu nic do tych otworów nie jest przykręcone, może to miejsca na krańcówki.
- Bez wkładek, mimo podobnej średnicy: 4 otwory Ø3,38 w `4_przedramie_silnik`, 2 otwory Ø3,71 w `4_przejscie_lokiec` i 2 otwory Ø3,54 w `6_trzymacz_serwa`. To przeloty na śruby M2,5×12, M3×14 i M2,5×6.
- Ścianki przy wkładkach M2 (przyjęte 29.12.2026):
  - `3_lokiec_lacznik`: 1,32 do głębokości 2,48, niżej 0,51. **2 wkładki spiłować z 3,0 do 2,5** i wtopić równo z powierzchnią: kończą się wtedy przed cienką ścianką.
  - `4_przedramie_silnik`: górne 1,14, dolne 0,51 do kieszeni kulek (sprawdza próbka 13).
- Do kupienia też: gęsty smar do kulek (kieszenie ich nie trzymają).
- Łożyska 607: `1_zebatka_108` (1) na stalowym kołku w `1_podstawa_duza`; `2_zebatka_108` (2) na stalowym kołku i tulejce; `3_zebatka_54` (1) na tulejce; `5_zebatka_54` (2) na dwóch tulejkach; `3_kolo_posrednie_54_27` (2) na stalowym kołku w `3_ramie_klapa` i tulejce.

### Montaż stalowych kołków Ø7
Wszystkie trzy z jednego pręta Ø7 h9. Każdy wystaje z opory ok. 6, czyli na szerokość łożyska.

| Kołek | Część | Długość | W części | Otwór |
|---|---|---|---|---|
| oś 1 (D24) | `1_podstawa_duza` | 17 | 11 | na wylot, 10,97 |
| J2 (D2) | `2_stojak_lewy` | 18 | 12 | z dnem, 12 |
| koło pośrednie osi 3 (D24) | `3_ramie_klapa` | 29 | 23 | na wylot, 23,20 |

**Pręt: razem 64**, z naddatkiem 0,5 na sztukę i rzazami po ok. 2 wychodzi ok. 72. Kupić co najmniej 100.

1. Uciąć z naddatkiem 0,5 i spiłować na wymiar, końce prostopadłe, fazka ok. 0,3 × 45°.
2. Otwór rozwiercić wolno, żeby plastik się nie topił: Ø7,0 na wcisk albo Ø7,1–7,2 do klejenia (pewniejsze). W `3_ramie_klapa` **zawsze kleić**, bo od zewnątrz nic kołka nie trzyma.
3. Osadzić prosto, nie wbijać młotkiem: opora w stojaku ma tylko 0,84 i pęknie.
   - `2_stojak_lewy`: do dna, ma wystawać 6,0.
   - `1_podstawa_duza`: część spodem na płaskim stole, kołek dosunąć do stołu. Nie może wystawać spod spodu, bo tam leży płyta bazy.
   - `3_ramie_klapa`: zewnętrzną ścianą na stole, kołek dosunąć do stołu. Wystaje wtedy 5,8 i to wystarcza.
4. Przy klejeniu kołek odtłuścić i zmatowić, klej epoksydowy wytrzeć z opory, przed obciążeniem odczekać czas z opakowania (zwykle 12–24 h).
5. Łożysko nasunąć do opory, w razie potrzeby cisnąć przez pierścień wewnętrzny. Nie wbijać.

### Kolejność montażu
Kulki zawsze na gęstym smarze. Chwytak dopiero po przerysowaniu.
1. Wtopić wkładki, wkleić 3 stalowe kołki, wcisnąć łożyska, przykręcić 5 tulejek.
2. Skręcić `1_podstawa_silnik_dol` z `1_podstawa_duza`, włożyć śruby napinacza osi 1 (od spodu), `1_zebatka_108` z paskiem, 50 kulek, pokrywę `1_gora_podstawy_nie_obrotowa`.
3. Silnik 1 z kołem przykręcić do `1_gora_podstawy_silnik` i wsunąć od góry w pętlę paska, napiąć, założyć nakładkę.
4. 80 kulek i płyta AB do `1_zebatka_108`, potem na płytę uchwyt AB z przekładnią i kołem 20 zębów (skręcone wcześniej na stole), złączem silnika do góry albo w bok (rozdział 6). Uchwyt zasłania śruby płyty.
5. Na stole złożyć oba stojaki, `2_laczenie_stojakow` z napinaczem i `2_zebatka_108` z paskiem, postawić od góry na płycie, napiąć pasek kątowym kluczem.
6. Połówka `3_ramie_glowne`: `3_lokiec_silnik`, silnik 3, koło pośrednie, `3_zebatka_54`, oba paski i ich napinacze.
7. Połówka `3_ramie_klapa`: `3_lokiec_lacznik` i 25 kulek. Złożyć połówki, przykręcić ramię do `2_zebatka_108`.
8. Silnik 4 do `4_przejscie_lokiec` (później nie ma dostępu), 20 kulek, 2 × M3×14 od środka.
9. `4_na_wal_silnika`, 15 kulek, `4_przejscie_przedramie`, `4_przedramie_silnik` z 11 kulkami, 4 × M2,5×12 od środka.
10. Silnik 5, pasek z napinaczem, `5_zebatka_54`, klapa (bez kulek), `4_przejscie_nakladka`.

Trudno rozebrać: oś 1 po zdjęciu barku, pasek barku po zdjęciu stojaka, paski osi 3 po rozpołowieniu ramienia.

## 5. Wyniki obliczeń
### Wytrzymałość (MES)
Założenia: ramię wyciągnięte poziomo (przegub 2 = 10°, przegub 3 = −10°), 100 g w chwytaku, masy ze slicera (ruchome 832 g), luźne cięgno paska 20 N (nie zmierzone),
PLA w poprzek warstw (E = 2,5 GPa, Rm = 25 MPa, ν = 0,35), część pełna, obciążenie statyczne.
Wymagany zapas to 3, czyli naprężenie najwyżej 8,3 MPa, czytane co najmniej 3 mm od śrub i miejsc obciążenia.
Ładunek 100 g jest według D16. Ostatnia kolumna to 130 g z D12 i ok. 0,2 kg łożysk, śrub, pasków i kabli (szacunek).

| Część | Naprężenie [MPa] | Ugięcie [mm] | Zapas | Zapas, 130 g i osprzęt |
|---|---|---|---|---|
| `3_lokiec_silnik`, żebro przy słupku 607 | 8,69 | 0,03 | 2,9 | 2,5 |
| `4_przedramie_silnik` | 9,57 | 0,44 | 2,6 | 2,4 |
| `4_przedramie_klapa` | 9,39 | 0,09 | 2,7 | 2,5 |
| `3_ramie_glowne` | 8,97 | 0,52 | 2,8 | 2,4 |
| uchwyt silnika barku AB (D18) | 5,37 | 0,13 | 4,7 | 4,2 |
| płyta AB z 4 wkładkami (D18) | 4,94 | 0,04 | 5,1 | 4,4 |
| `2_stojak_prawy_silnik` | 3,22 | 0,31 | 7,8, **wynik niepewny** | 6,7, niepewny |
| `4_na_wal_silnika` | 1,98 | 0,04 | 13 | 11 |
| `4_przejscie_lokiec`, śruby dokręcone | 1,51 | 0,04 | 17 | 13 |
| `3_lokiec_lacznik` | 1,50 | 0,01 | 17 | 14 |
| `3_ramie_klapa` | 3,19 | 0,17 | 7,8 | 6,8 |
| `2_stojak_lewy` | 1,33 | 0,17 | 18,8 | 16 |

- Pierwsze 4 wiersze policzono 29.12.2026 po zaokrągleniu rogów, na siatce zagęszczonej w rogach do 0,08–0,12. Pozostałe są na siatce rzadszej, więc nie porównywać ich wprost.
- Zmiana przy 130 g (zapas przed → po): róg szczeliny na ucho w `4_przedramie_silnik` 1,1 → 2,5, stopień pod łbami osi 4 1,6 → 3,8, koniec żebra w `4_przedramie_klapa` 1,8 → 2,5, róg u góry `3_ramie_glowne` 1,9 → 2,6, żebro w `3_lokiec_silnik` 1,4 → 2,5 (poszerzone z 4,2 do 10, boki przy podłodze R1,2).
- W rogach naprężenie nadal rośnie z zagęszczaniem siatki (o 10–21% na krok), więc prawdziwego zapasu nie znamy dokładnie. Zapas 2,3–3 jest przyjęty, sprawdza go próba obciążenia niżej.
- Siły w częściach łokcia to szacunek (przegub na dwóch podporach: łożysko 607 i kulki), policzony dla cięższego silnika osi 3 (52 mm, 350 g).
- `4_przejscie_lokiec` trzyma przedramię na 2 śrubach M2,5×6. Gdyby się poluzowały i cały moment wisiał na nich, zapas spada do 1,6 (130 g z osprzętem: 1,3). **Sprawdzić ich dokręcenie po pierwszym dniu pracy i po tygodniu.**
- Prawy stojak: siatka niezbieżna, po zagęszczeniu wynik zmienił się o 18% (maksimum w ostrym narożniku okna). W uchwycie, płycie, `3_ramie_klapa` i lewym stojaku najwyżej o 8%.
- `2_zebatka_108`: 0,44 MPa, zapas 57 (100 g). Zębów nie liczono.
- Próba barku 4 N·m: uchwyt 5,93 MPa (zapas 4,2), płyta 5,55 MPa (4,5).
- 25 MPa to typowa wartość, nie pomiar naszego filamentu. Przy 18 MPa zapasy spadają o 28%: w `4_przedramie_silnik`, `4_przedramie_klapa`, `3_ramie_glowne` i `3_lokiec_silnik` do 1,9–2,1.
- Pliki w `docs/mes/` ([rysunki](docs/mes/img), `wyniki.json`, `obciazenia.json`) są od 29.12.2026 dla obecnych 7 części, mas ze slicera i 100 g. Siatka jest tam wszędzie rzadka (1,6–2,4), więc w rogach pokazuje mniej niż tabela: `3_ramie_glowne` 6,2 zamiast 9,0, `4_przedramie_silnik` 8,9 zamiast 9,6, `4_przedramie_klapa` 4,3 zamiast 9,4. **Do oceny zapasu brać tabelę.**
- `1_gora_obrotowa` nie jest już liczona, bo zastąpiła ją płyta AB (D18). Jej rysunek w `docs/mes/img` jest stary. Liczby w [README uchwytu](cad/propozycja_uchwyt_barku/README.md) są jeszcze dla lżejszych wydruków i 130 g.
- MES nie obejmuje ruchu, uderzeń, pełzania, temperatury ani ugięcia całego ramienia.

**Kołki i słupki pod łożyska** (gęsta siatka 0,15, siły przy pełnym momencie silników i próbie barku 4 N·m, bez liczenia na klej):

| Miejsce | Siła [N] | Rozciąganie [MPa] | Zapas teraz | Zapas przedtem |
|---|---|---|---|---|
| `1_podstawa_duza`, kołek osi 1 (D24) | 75 | 7,5 | **3,3** | 1,1–1,4 (czop z PLA) |
| `3_ramie_klapa`, kołek koła pośredniego (D24) | 103 | 4,4 | **5,6** | 0,9 (czop z PLA) |
| `2_stojak_lewy`, kołek J2 (D2) | 95 | 8,3 | **3,0** | 1,4 (czop z PLA, rzadka siatka) |
| `2_stojak_prawy_silnik`, słupek tulejki J2 (D25) | 80 | 11,4 | **2,2** | 2,0 (bez skosu) |

- 103 N na kole pośrednim to oba paski osi 3 z mocniejszym silnikiem łokcia (0,40 N·m, D22). Z obecnym jest 57 N.
- W samym rogu otworu PLA jest też ściskane: naprężenie zredukowane 9,2 w `1_podstawa_duza` i 9,4 w `2_stojak_lewy` (zapas 2,7). To mała powierzchnia pod kołkiem, wynik przyjęty jako miejscowy docisk.
- W `2_stojak_lewy` maksimum jest w rogu na dnie otworu i jeszcze rośnie z zagęszczaniem (6,0 → 8,3), więc zapas 3,0 jest na granicy.
- `2_stojak_prawy_silnik`: skos 45° × 0,6 zmniejszył naprężenie w rogu u nasady słupka Ø8,44 z 12,5 do 7,9 (zapas 3,2). Najgorsze miejsce jest teraz przy wkładce: 11,1–11,4 zależnie od siatki, zapas 2,2. Model jest uproszczony (śruba, wkładka i tulejka jako jedna bryła z PLA), więc wynik przy wkładce jest niepewny.
- Luz skosu: 0,41 do części łożyska, która się obraca, i 4,8 do koła `2_zebatka_108`, taki sam przy każdym kącie osi 2, bo skos jest okrągły i leży na tej osi. Przyjęte ostrożnie: obraca się wszystko od Ø9,1 ([NSK](https://www.nsk.com/in-en/engineering/f607zz1mc3-apn.html), wersja z kołnierzem), blaszka równo z czołem. [Dane SKF](https://www.coolenbearings.com/skf/ball-bearings/deep-groove/607-2z) dają Ø11,0 i luz 1,08. Skos 0,7 miałby tylko 0,34, a ma być co najmniej 0,4.
- Pozostałe słupki (`3_lokiec_silnik`, `4_przedramie_silnik`, `4_przedramie_klapa`) są w tabeli wyżej, już na gęstej siatce. Na słupek w `3_ramie_glowne` działa tylko 24 N.

**Próba obciążenia gotowego ramienia** (przed pierwszą normalną pracą):
1. Ramię przykręcone do ciężkiej podstawy, pod nim miękka podkładka. Nikt nie trzyma rąk pod ramieniem.
2. Najgorsza pozycja: ramię i przedramię wyciągnięte poziomo (przegub 2 = 10°, przegub 3 = −10°), dłoń prosto.
3. **Osie 2, 3 i 5 zablokować mechanicznie** (np. ściskiem na dużym kole), silniki bez prądu. Same silniki tego nie utrzymają: przy 260 g łokieć potrzebuje ok. 1,4 N·m, a ma ok. 0,85; nadgarstek ok. 0,57 przy limicie 0,4; bark ok. 4,4 (z tabeli „Momenty napędów”, przedłużone liniowo).
4. Zmierzyć wysokość chwytaka, włożyć **260 g** (2 × 130 g z D12) i zostawić na **10 minut**.
5. Dobrze, gdy nic nie pęka i nie trzeszczy, po zdjęciu ciężaru chwytak wraca do 1 mm (propozycja), a śruby i wkładki się nie poluzowały.
6. Obejrzeć zwłaszcza `4_przedramie_silnik` przy osi 5 (rogi szczelin na uszy koła), słupek łożyska i końce żebra w `3_lokiec_silnik`, nasadę występu osi 5 w `4_przedramie_klapa`, słupek łożyska w `2_stojak_prawy_silnik`.

**Kontrola w Inventorze Professional** (jeszcze niezrobiona; 9 części: uchwyt i płyta AB, `2_zebatka_108`, oba stojaki, `3_ramie_glowne`, `3_ramie_klapa`, `4_przedramie_silnik`, `4_przedramie_klapa`):
- STEP importować jako „Convert Model” i nie obracać. Materiał: Isotropic, 2500 MPa, 0,35, 1,24 g/cm³, Yield i Tensile 25 MPa.
- Siły, momenty, ściany i utwierdzenia są w `docs/mes/obciazenia.json`, w układzie pliku STEP (`3_lokiec_*`, `4_przejscie_lokiec` i `4_na_wal_silnika` w nim nie ma), a dla uchwytu i płyty AB w [README uchwytu](cad/propozycja_uchwyt_barku/README.md). Wpisywać przez „Use vector components”.
- Momenty w pliku są w N·m, Inventor chce N·mm (× 1000). Siła dotyczy całej grupy ścian, nie każdej osobno. Siatka: Average 0,05, Minimum 0,2, elementy krzywoliniowe. Po zagęszczeniu wynik ma się zmienić najwyżej o ok. 10%.
- Sprawdzić reakcję z raportu z polem `reakcja_utwierdzenia` (znak może być odwrotny, moment tylko orientacyjnie). Piki na krawędzi utwierdzenia pominąć. Różnica od naszego MES do ok. 20% jest normalna.

### Mocowanie do bazy (D23)
![Płyta i przekrój przez pas](docs/img/mocowanie_bazy.png)

Płyta leży na obudowie, a 4 pasy po bokach ściągają ją do sztywnej ramy środkowej, w której jest bateria. Pas ciągnie kątownik w dół na krawędź płyty, więc śruba kątownika tylko trzyma go na miejscu.
Śruba ramienia, od góry: łeb M4 → podkładka Ø12 → ucho 8 → płyta → podkładka Ø12 → nakrętka samohamowna w otworze korytka. **Pokrywy korytka trzeba zdjąć.**

**Wymiary bazy są ze zdjęć, dokładność ok. ±5** (stałe na górze `tools/plyta_bazy.py`): obudowa 260 szeroka, wierzch 175 nad podłogą; rama 150 × 236, bok cofnięty o 12 ± 4; na boku 2 rzędy po 5 otworów M3, 123 od siebie, 97–138 poniżej wierzchu.
Niepotwierdzone: szczelina na nakrętki za otworami, drugi bok ramy taki sam, ścianka ramy 4 (założenie).

Pliki w `cad/mocowanie_bazy/`:
- `pas` (4 szt.): 12 × 189 × 3, regulacja ±8 w pionie w szczelinie u góry i ±6 wzdłuż robota w szczelinie kątownika. Druk z PETG na płasko, z płaskownika aluminiowego ten sam kształt.
- `dystans_1`, `_2`, `_3`, `_5` (4, 8, 4 i 8 szt.): na jeden pas 1 + 2 + 2 + 3 + 5 + 5, co 1 mm do 18. Potrzeba ok. 15, dla cofnięcia 12 ± 4 od 11 do 19. Przy 19 dodrukować jeszcze jeden `dystans_1`.
- `przymiar_pas` (1,2 grubości), `przymiar_rog_plyty` (lewy przedni róg; rowki pokazują bok obudowy, brzeg korytka i środek pasa).
- `plyta_bazy_wstepny.dxf`: **nie ciąć przed przymiarką**.

**Napinacz osi 1:** w płycie są 2 szczeliny 10 na wylot. Dochodzi przez nie klucz i mieści się zwykły łeb M4, który wystaje 0,6 pod podstawę.

**Śruby M3 do ramy:** plan A: nakrętka w szczelinie. Plan B, gdy otwory są ślepe: wkładka M3 wtopiona w ramę (otwór trzeba rozwiercić, za zgodą właściciela bazy). Plan C, gdy otwory się nie nadają: `wariant_hak` pod dolną krawędzią ramy, ok. 17 nad podłogą. Haki z obu boków trzeba połączyć pod ramą prętem M4, inaczej się obrócą i zsuną.

**E-STOP** stoi na obudowie przy szwie, ok. 42 od środka ramy, czyli tam, gdzie ma leżeć płyta:
- **Wariant 1, wybrany: przestawić E-STOP** (propozycja, czeka na zgodę zespołu) poza płytę (dalej niż 141 za środek ramy albo 119 przed). Przy podstawie ramienia i tak trudno byłoby go bezpiecznie nacisnąć.
- Wariant 2, gdy zespół się nie zgodzi: E-STOP zostaje, a jeden pas idzie na zapasowe otwory 20 × 10 (`wariant_pas_zapasowe_otwory`). Siły są prawie takie same, ale w płycie trzeba wyciąć miejsce na E-STOP, najwyżej ok. 40 od krawędzi, bo dalej stoi podstawa ramienia. Wycięcia nie policzono.

Bateria: między pasami zostaje 111, komora ma ok. 108. Przy pasach przesuniętych do środka o ponad ok. 1,5 każdy zaczną ją zasłaniać. Czujniki po bokach są ok. 30 od środka pasa i zostają odsłonięte.

**Płyta i pasy** przy 12 N·m w najgorszym z 24 kierunków i ciężarze 30 N:

| Płyta | Masa | Pas | Siła w pasie, naciąg 0 / 30 N | Naprężenie płyty / dop. [MPa] | Ugięcie płyty | Koniec ramienia |
|---|---|---|---|---|---|---|
| sklejka 10 | 0,47 kg | PETG 3 | 32 / 35 N | 1,5 / 10 | 0,38 | 2,1 / 1,8 |
| sklejka 10 | 0,47 kg | aluminium 3 | 35 / 37 N | 1,4 / 10 | 0,31 | 1,9 / 1,8 |
| aluminium 4 | 0,75 kg | PETG 3 | 33 / 36 N | 8,8 / 50 | 0,45 | 2,2 / 1,9 |
| aluminium 4 | 0,75 kg | aluminium 3 | 35 / 37 N | 7,9 / 50 | 0,37 | 2,1 / 1,9 |

Jeden pas przy 39 N (największa siła z obu układów, zaokrąglona w górę):

| Miejsce | Wynik | Zapas |
|---|---|---|
| pas z PETG przy szczelinie M4 | 1,7 MPa | 26 |
| poślizg pasa pod 2 × M4, docisk po czasie spada o połowę (założenie) | trzyma 125 N | 3,2 |
| śruba M3: 8 N w bok i do 15 N wyrywania | zginanie 114 MPa, gdyby dystanse nie pomagały | 5,6 |
| otwór M3 w ramie z PLA | 0,7 MPa | ponad 30 |
| podkładka M3 na PLA, dokręcenie 0,1 N·m | 5,7 MPa | 4,4 |
| płyta na obudowie z PLA | 0,10 MPa | ponad 100 |

- Do każdego kierunku doliczono ugięcie podstawy z PLA (1,2 na końcu ramienia). Nie doliczono luzu kulek i ugięcia samego ramienia.
- **Naciąg jednego pasa: ok. 30 N, czyli 3 kg na wadze bagażowej.** Na obudowie to ok. 0,01 MPa, więc PLA się od tego nie odkształci. Gdy naciąg z czasem spadnie do zera, pasy dalej trzymają, tylko koniec ramienia rusza się o ok. 0,3 więcej.
- Moment silnika osi 1 i hamowanie 1 m/s² przesuwają płytę siłą ok. 12 N. Samo tarcie trzyma 30 N na gładko i ok. 75 N na gumie, bez naciągu tylko 6 i 15 N. Dlatego guma i kontrola naciągu.
- Nie policzono, jak rama środkowa trzyma się reszty bazy. Skrypt zakłada, że jest sztywna.
- Kątowniki i pasy wystają do ok. 40 nad płytę. Obracające się części ramienia mijają kątowniki o co najmniej ok. 8. Po przymiarce uciąć nadmiar pasa.

**Podstawa, MES** przy 12 N·m w 8 kierunkach, ciężarze ramienia 30 N, momencie osi 1 1,2 N·m i pasku osi 1 75 N. Płyta tylko podpiera, śruby trzymają przez podkładki:

| Miejsce | Sam moment 12 N·m [MPa] | Z paskiem osi 1 [MPa] | W tym w poprzek warstw [MPa] | Zapas z paskiem |
|---|---|---|---|---|
| uszy `1_podstawa_duza` | 4,3 | 5,7 | 1,5 | 4,4 |
| ścianki i dno `1_podstawa_duza` | 6,0 | 8,3 | 2,1 | 3,0 |
| przy wkładkach pokrywy osi 1 | 5,1 | 6,2 | 5,3 | 4,0 |
| uszy `1_podstawa_silnik_dol` | 0,4 | 2,0 | 0,9 | 12 |
| reszta `1_podstawa_silnik_dol` | 1,3 | 1,3 | 1,3 | 19 |
| zakładki M3 między częściami (pogrubione, przedtem zapas 1,9) | 5,3 | 7,1 | 3,4 | 3,5 |
| kołek łożyska osi 1 (D24), siatka 0,15 | nie liczono osobno | 7,5 | 2,4 | 3,3 |

- Naprężenia czytane 3 mm od podkładek i śrub. Tuż przy krawędzi podkładki model pokazuje ok. 11 MPa (ostry róg w modelu, wynik niepewny), dlatego śrub nie dociągać na siłę (ok. 0,5 N·m, propozycja).
- Śruba w uchu przenosi najwyżej 64 N, śruba M3 pokrywy osi 1 najwyżej 63 N.
- **Kołek osi 1:** pasek ciągnie silnik do osi 1 siłą 75 N (naciąg 2 × 20 N i pełny moment silnika), a policzono, że kołek niesie to sam, bez pomocy kulek. Od spodu trzyma go płyta bazy.
- W tabeli pierwsza kolumna jest z rzadkiej siatki, pozostałe z gęstej.
- Przy nowej płycie śruba ucha przenosi do 65 N zamiast 64 N, więc wyniki uszu zostają.

**Przymiarka na robocie** (przed cięciem płyty):
1. Wydrukować 4 × `przymiar_pas`, komplet dystansów i `przymiar_rog_plyty`. Zdjąć pokrywy korytka.
2. Sprawdzić otwory M3: czy śruba przechodzi, czy za nimi jest szczelina na nakrętkę, jaka jest ścianka ramy i czy drugi bok jest taki sam. Stąd wybór planu A, B albo C i długość śrub M3.
3. Przyłożyć dystanse do ramy, aż wyjdą 3 poza bok obudowy. Zapisać grubość dla każdego z 4 pasów.
4. Przykręcić cienkie pasy 2 śrubami M3 i zaznaczyć na nich wierzch obudowy. Sprawdzić, czy bateria wychodzi, a czujniki są odsłonięte.
5. Położyć szablon rogu, sprawdzić otwór kątownika i odległość rzędów od środka bazy. Zmierzyć, gdzie zaczyna się niższy przód i czy obudowa jest pod płytą płaska.
6. Zaznaczyć nowe miejsce E-STOP-u, poza płytą.
7. Poprawić stałe w `tools/plyta_bazy.py`, uruchomić z `--cad`, dopiero wtedy ciąć płytę i drukować pasy.

**Montaż:** ramię i kątowniki przykręcić do płyty na stole. Płytę położyć na gumie, przykręcić pasy z dystansami do ramy (M3: 0,1 N·m, czyli lekko). Każdy pas podciągnąć wagą do 3 kg za szczelinę u góry i dokręcić 2 × M4 (0,5 N·m).
Śruby uszu są dostępne kluczem od góry. Nad dwoma prawymi uszami przechodzi silnik barku: ustawić oś 1 na 0° (dostęp jest od ok. −27° do 27°).

**Próba mocowania** (przed założeniem ramienia):
1. Skręcić podstawę, pokrywę osi 1 i płytę AB, zamocować na bazie pasami. **Bazę docisnąć do stołu:** 12 N·m by ją przewróciło (sama baza trzyma ok. 4,5 N·m).
2. Do płyty AB przykręcić sztywną listwę, 0,6 m od osi 1. Nie używać do tego ramienia: bark jest na 4 N·m.
3. Zawiesić 20 N (ok. 2 kg) na końcu listwy, czyli 12 N·m. Kolejno w 4 kierunkach: przód, tył, lewo, prawo, po 5 minut.
4. Zapisać ugięcie końca listwy. Dobrze, gdy nic nie trzeszczy i nie pęka, pasy się nie przesunęły (zaznaczyć je pisakiem), a po zdjęciu ciężaru koniec wraca do 0,5 (propozycja).
5. Obejrzeć uszy, kołek osi 1 i ramę przy śrubach M3. Naciąg pasów i śruby sprawdzić po 1 dniu i po tygodniu, bo PLA i PETG pełzną.

### Masy wydruków ze slicera
PrusaSlicer 2.7.2, PLA 1,24 g/cm³, warstwa 0,2, bez podpór:
- **4 obrysy, 40%, stojaki `2_stojak_*` 5 obrysów, 50% (tak drukujemy, D21):** części ruchome 832 g, komplet ok. 1590 g (ze stojakami też na 4 i 40%: 1543 g),
- 3 obrysy, 20%: części ruchome 660 g, komplet 1222 g.

### Momenty napędów
Samo trzymanie na pełnym wysięgu, w N·m. Osprzęt to łożyska, śruby, paski i kable, szacunek 0,2 kg.

| Ładunek | Bark | Łokieć | Nadgarstek | Oś 4, dłoń 90° w bok |
|---|---|---|---|---|
| 100 g | 3,42 | 0,77 | 0,25 | 0,25 |
| 100 g i osprzęt | 3,90 | 0,86 | 0,26 | 0,26 |
| 130 g | 3,61 | 0,89 | 0,31 | 0,31 |
| limit `effort` w `urdf/arm.xacro` | 3,0 | 0,85 | 0,4 | 0,15 |

- **Łokieć:** z rozpędzaniem potrzebuje 0,83, z osprzętem 0,92, a ma ok. 0,85. Zapasu nie ma, propozycja w D22.
- **Bark:** limit w URDF jest za niski na trzymanie 100 g. Pasek przenosi ok. 100 N (z osprzętem 114 N), wał silnika ok. 140 N (z osprzętem 151 N, przy próbie 4 N·m 154 N). Puste ramię to już 118 N na wale.
- **Naciąg paska barku** przy montażu: co najmniej ok. 55 N na cięgno, z osprzętem i przy próbie 4 N·m ok. 63 N, inaczej luźna strona zwisa.
- Po wyborze silników wpisać prawdziwe momenty do `effort`.
- Silniki nie mają hamulców: po odcięciu 24 V ramię może opaść. Sprawdzić przy próbie barku.

### Ryzyka PLA
- PLA mięknie od ok. 55–60 °C, a stojący silnik może mieć 60–80 °C. Plastik przy silniku ma mieć najwyżej 45 °C, obudowa silnika ok. 50 °C (propozycja).
- Prąd postoju `IHOLD`: osie 3–5 ok. 80% prądu znamionowego przy wyciągniętym ramieniu (przy 50% łokieć opadnie: trzyma 0,61 N·m, a potrzeba 0,77), bark może mieć 50%. Na postój składać ramię i wtedy zmniejszać prąd. Czy plastik nie przekracza 45 °C, sprawdzić pomiarem. Za ciepło: przekładka termiczna, przewiew albo radiator. Nie zostawiać ramienia pod prądem ani w gorącym miejscu.
- PLA pełznie pod naciągiem pasków. Nie przeciągać ich, sprawdzać naciąg po 1 dniu, po tygodniu i co miesiąc, na dłuższy postój poluzować.

### Przewracanie bazy
Baza waży 4,15–4,65 kg z akumulatorem i LiDAR-em, a potrzeba ok. 3,05 kg (już z wymaganym zapasem 1,5). **Bokiem nie hamować mocniej niż 1 m/s².** Rozstaw kół 22,3 cm policzony z szerokości 26,0 minus koło 3,7, do potwierdzenia.

Zapas dla bazy 4,15 kg, 130 g w chwytaku, wydruki ze slicera, rozstaw osi 349, środek masy bazy na środku i 85 nad podłogą, ramię wyciągnięte poziomo w stronę hamowania:

| Kierunek | Postój | 0,5 m/s² | 1 m/s² | 2 m/s² |
|---|---|---|---|---|
| w prawo (najgorszy) | 2,8 | 2,2 | 1,8 | 1,3 |
| w lewo | 4,1 | 3,0 | 2,3 | 1,5 |
| do przodu | 5,0 | 3,8 | 3,1 | 2,2 |
| do tyłu | 14 | 7,3 | 4,9 | 3,0 |

- Hamowanie po skosie nie jest gorsze niż w bok: przy 1 m/s² pod kątem 45° zapas wynosi 2,0.
- Do jazdy składać ramię. Z osprzętem ramienia zapas 1,5 kończy się przy 1,3 m/s², a gdy rolka koła Mecanum dotyka podłogi wewnętrzną krawędzią, przy 1 m/s² spada do 1,3–1,4.
- Środek masy bazy przesunięty o 2 cm w prawo: zapas 1,6. Akumulator położyć na środku szerokości.
- Nie policzono: szybkich ruchów ramienia, progów i pochyłości.
- [Wykres](docs/img/przewracanie.png) i skrypt są dla wydruków ze slicera z osprzętem i 22,3 cm: w prawo przy 1 m/s² zapas 1,65, potrzebna masa bazy 3,5 kg.
- **Położenie ramienia** (baza 4,15 kg, z osprzętem, 1 m/s², oś 1 względem środka między kołami):

| Oś 1 | Przód | Tył | Prawo | Lewo | Zasięg przed zderzak |
|---|---|---|---|---|---|
| 100 do tyłu | 5,4 | 2,3 | 1,65 | 2,1 | 276 |
| 60 do tyłu | 4,4 | 2,8 | 1,65 | 2,1 | 316 |
| na środku | 3,3 | 3,9 | 1,65 | 2,1 | 376 |
| 30 do przodu | 2,8 | 4,6 | 1,65 | 2,1 | 406 |
| 30 do przodu i 10 w lewo | 2,8 | 4,6 | 1,75 | 2,0 | 406 |

  Przesuwanie w przód i w tył nie zmienia najgorszego kierunku, więc wybrane jest 30 do przodu: oś 1 stoi wtedy nad ramą środkową, a podstawa mieści się na płycie. Wysokość podstawy 185 nad podłogą (obudowa 175 i płyta 10) jest już w tabeli. Przesunięcie o 10 w lewo dodaje 0,1 w prawo, warte zachodu dopiero po zmierzeniu środka masy bazy na boki.

## 6. Zakupy: wymagania i ilości
Śruby, wkładki, łożyska i kulki są w rozdziale 4.

| Część | Szt. | Wymagania |
|---|---|---|
| silnik barku `17HS19-1684S-MG5` (NEMA 17, przekładnia 5:1) | 1 | prąd ≤ 2,0 A, moment na wyjściu ≥ 0,75 N·m, luz ≤ 1°, wał 21,5 ± 1 od kołnierza, przekrój ≤ 42,3 × 42,3, długość ≤ ok. 93. **Można zamawiać** (niżej) |
| silnik NEMA 14: 34 mm, 0,18 N·m, 0,8 A (osie 1 i 4) i 26 mm, 0,14 N·m, 0,4 A (oś 5) | 2 + 1 | otwory co 26, czop Ø22 o wysokości ≤ 2, wał Ø5 z płaskiem 4,5 na długości ≥ 14, wał ≥ 20, na osi 4 najwyżej 24,5. Oś 4 ma ograniczony ruch (D20) |
| silnik osi 3 (łokieć) | 1 | **wstrzymać do decyzji D22**; kołnierz i wał jak wyżej |
| sterownik TMC2209 z UART | 5 | STEP/DIR, ≥ 1,7 A RMS dla barku z radiatorem, 24 V, logika 3,3 V |
| NUCLEO-H755ZI-Q | 1 | do samej próby barku wystarczy dowolny sterownik STEP/DIR |
| zasilanie 24 V | 1 | orientacyjnie ≥ 5 A, bezpiecznik, E-STOP odcinający silniki; najpierw sprawdzić, co jest w kole |
| przetwornica 24 V → 5 V | 1 | ≥ 3 A |
| serwo MG92B, zwykłe (nie 360°) | 2 | karta z wymiarami korpusu, uszu i orczyka |
| krańcówka | 6 (5 + zapas) | karta z rozstawem otworów; kod oryginału obsługuje tylko 3 |
| koło GT2 16 zębów, otwór 5 | 4 (3 + zapas) | aluminium, pod pasek 6 mm, 2 wkręty dociskowe |
| koło GT2 20 zębów, otwór 8 | 1 | jak wyżej, wkręt we wpust wału, piasta na zewnątrz, początek koła 5 od kołnierza przekładni (nie przy samym kołnierzu). Długość 16 (krótszych nie znaleźliśmy), kończy się 21 od kołnierza. Wał ma 21,5 ± 1, więc przy najkrótszym koło wystaje za niego o 0,5: po dostawie sprawdzić, czy wkręt trafia we wpust. **Można zamawiać** |
| pręt stalowy Ø7 h9 | 1 odcinek, co najmniej 100 mm | na 3 kołki 17, 18 i 29 (rozdział 4); do tego 1 klej epoksydowy do metalu i tworzyw oraz wiertło Ø7,0 (do klejenia Ø7,1–7,2) |
| filament PLA | 3 kg | samo ramię to ok. 1,6 kg bez podpór (D21), do tego próbki i nieudane wydruki |

**Silnik barku i koło 20 zębów można zamawiać.** StepperOnline odpowiedział 26.12.2026:
- **Siła boczna na wał: 300 N w odległości 9,5 od kołnierza.** Potrzeba ok. 140 N na stałe i 160 N chwilowo, więc wał nie wymaga dodatkowego podparcia. 100 N przy 20 mm w karcie silnika (rev. 0) to błąd producenta.
- **Wymiary:** wał 21,5 ± 1, przekładnia 42 × 42, otwory 4 × M4 na Ø35, czop Ø25 × 2. Pasują do uchwytu AB (D18).
- **Złącze silnika do góry albo w bok, nie w dół.** Wystaje 4,5 z boku na końcu silnika, 80–88 od kołnierza. W złożeniu jest wtedy za prawym stojakiem i o nic nie zahacza, a w dół zostałoby ok. 5 do płyty, za mało na wtyczkę z kablem.
- Masy karta nie podaje (URDF zakłada 0,52 kg): zważyć po dostawie.

Paski zamknięte GT2, skok 2 mm, szerokość 6 mm (bark: D19), z włóknem szklanym. Silniki mają stałe otwory, a napinacz tylko wydłuża drogę paska, więc **pasek ma być równy albo trochę dłuższy, nigdy krótszy**.
„Napinacz wybiera” to nadmiar długości, który da się napiąć: z rolką Ø9 / samą śrubą M4.

| Pasek | Koła | Odległość osi | Długość z osi | Kupić | Napinacz wybiera |
|---|---|---|---|---|---|
| oś 1 | 16 → 108 | 139,6 | 409,4 | **410** | 10,9 / 8,2 |
| oś 2 (bark) | 20 → 108 | 102,2 | 340,1 | **348** | 9,5 / 6,7 od środka pętli; 16,6 / 12,5 od zewnątrz |
| oś 3, stopień 1 | 16 → 54 | 92,0 | 255,5 | **260**, tylko z rolką | 5,8 / 3,6 |
| oś 3, stopień 2 | 27 → 54 | 132,9 | 347,4 | **348** | 3,1 / 1,8 |
| oś 5 | 16 → 54 | 138,2 | 347,5 | **348** | 2,9 / 1,5 |

- Razem 1 × 410, 3 × 348, 1 × 260. Odległości osi w częściach są już dobrane do tych długości. Dostępność w sklepie sprawdzić przy zamówieniu.
- Pasek osi 2 zamówić po próbie barku (D19), a paski osi 3 po sprawdzeniu koła pośredniego na oryginale. Do prób wystarczy otwarty 1–2 m. Oś 4 nie ma paska.

## 7. Decyzje
Nowe decyzje: od D26. „Propozycja” czeka na zespół, „wariant” jest tylko opisany.

| Nr | Decyzja | Powód | Stan |
|---|---|---|---|
| N1 | tulejka łożyska ma 6,0 (`TULEJKA_DL`), wydłużona od płaskiego końca | tyle ma łożysko 607 | przyjęta |
| N2 | położenia kieszeni bieżni z plików FCStd oryginału, nie z migawek w złożeniu | migawki mają tylko jedną kieszeń, 6 części nie trzymałoby kulek | przyjęta |
| N3 | kieszeń z migawki zastąpiona fragmentem sąsiedniej, kołnierzyki dobudowane | zasypywanie kulą dodawało materiał na zewnątrz | przyjęta |
| N4 | bieżnie pod kulki 4 mm: promień 2,278 → 2,20 (`KULKA_D`, `LUZ_KULKI`) | ten sam luz co w oryginale; liczba kulek bez zmian | przyjęta |
| N5 | kieszenie wycinane kulą wzdłuż osi bieżni, każda sprawdzana po zapisie STEP | biblioteka CAD gubiła kieszenie | przyjęta |
| N6 | otwory pod wkładki M2 Ø2,53 → Ø3,20, 10 szt. (`WKLADKA_M2_OTWOR`) | do Ø2,53 nie pasuje żadna typowa wkładka | przyjęta, sprawdza próbka 8 |
| N7 | kanały nakrętek 6,92 → 7,20; łby M2 Ø4,20, przeloty M2 Ø2,40 | nakrętka M4 i łeb M2 by nie weszły | przyjęta |
| N8 | długość śruby = docisk + wkręcenie nie dłuższe niż wkładka, w dół do typowej | za długa śruba przebija dno albo nie dociska | przyjęta |
| N9 | długości pasków z osi w złożeniu, koło pośrednie z osi czopu w `3_ramie_klapa` (teraz kołek, D24) | koła pośredniego nie ma w złożeniu oryginału | przyjęta, sprawdzić na oryginale |
| D1 | plan B dla wkładek M2: otwór Ø1,8, śruba wprost w plastik; M2×16 → M2×20, M2×5 → M2×6; otwór pogłębić do 6,5 w `3_lokiec_lacznik` i `3_ramie_klapa` | gdyby wkładka rozerwała ściankę na próbce 8; ścianka 0,51 → 1,21 | wariant |
| D2 | `2_stojak_lewy`: stalowy kołek Ø7 h9 × 18 w otworze Ø7,0 × 12. Bez pręta Ø7: łożysko 626ZZ, pręt Ø6 h9 × 20 (nie kołek m6), otwór Ø6,0 × 14 | drukowany czop miał zapas 1,4, z kołkiem 3,0 na gęstej siatce przy próbie barku (rozdział 5) | przyjęta |
| D3 | `4_przedramie_klapa` pogrubiona o 2,6 od środka, kołnierz 45° × 2 (`KLAPA_*`) | zapas 2,0 → 4,2 na rzadkiej siatce; na gęstej jest teraz 2,7 (rozdział 5) | przyjęta |
| D4 | złożenie z zakupami z uproszczonych brył | służy do szukania kolizji | przyjęta |
| D5 | napęd barku jak w oryginale: korpus przez okno prawego stojaka, oś 102,2 pod J2 (100,7–104,5), kołnierz ≥ 7,0 od paska | NEMA 17 mieści się w oknie z luzem 2,5, okna nie powiększać | przyjęta 22.12.2026, razem z D18 |
| D6 | `4_na_wal_silnika`: otwór głębszy o 3,7, dno 25,0 od kołnierza | typowy wał NEMA 14 ma 24 | przyjęta |
| D7 | ramię z katedry w skali 27/32 na bazie Mecanum | lżejsze i mieści się na bazie | przyjęta, ADR do napisania |
| D8 | zęby GT2 na kołach 108 i 54, luz 0,2 (`LUZ_ZEBA`); kołnierze Ø36,87 | po skalowaniu nie było zębów, a skok paska jest stały | przyjęta |
| D9 | łożyska 607: gniazdo Ø19,15 × 6,06, tulejki Ø6,80 albo kołki Ø7 h9 (D2, D24), 8 szt. + 2 zapasu | łożysko 608 po skalowaniu nie istnieje; gniazd jest 8, nie 4 | przyjęta |
| D10 | śruby M5 → M4, M4 → M3, M3 → M2,5, M2 bez zmian; otwory pod wkładki bez zmian (wyjątek N6) | najbliższe rozmiary po skalowaniu | przyjęta |
| D11 | przewracanie: zapas 1,5, 130 g, hamowanie 0,5 i 1 m/s², środek masy bazy na środku, 85 nad podłogą | najgorszy przypadek statyczny | przyjęta, sprawdzić pomiarem |
| D12 | MES: pełny wysięg, 130 g, naciąg 20 N, materiał w poprzek warstw, zapas ≥ 3 | największe momenty w przegubach 2, 3 i 5 | przyjęta |
| D13 | uchwyt barku na ≥ 4 wkładkach M3 po obu stronach linii paska; wał przekładni ma wytrzymać promieniowo ok. 140 N na stałe i 160 N chwilowo, 9,5 od kołnierza | przy 2 wkładkach płyta ma zapas 1,9 zamiast 3; wał wytrzymuje 300 N (producent, 26.12.2026) | przyjęta |
| D14 | wszystkie części z PLA | mamy je na stanie; ryzyka w rozdziale 5 | przyjęta |
| D15 | silnik barku 17HS19-1684S-MG5, przekładnia musi przenieść ok. 0,75 N·m (karta: 9 N·m) | 4 N·m w barku podzielone przez pasek 108:20; siłę na wał i wymiary potwierdził producent | przyjęta, można zamawiać od 26.12.2026 |
| D16 | ładunek 100 g na pełnym wysięgu, próba barku na 4 N·m zamiast 3 N·m | samo trzymanie 100 g wymaga 3,4 N·m (rozdział 5) | przyjęta 22.12.2026 |
| D17 | `4_na_wal_silnika`: otwór D Ø5,05 z płaskiem na 4,70, od 11,0 od kołnierza do dna (`LUZ_PLASKA`) | gładki otwór trzymał tylko tarciem | przyjęta, sprawdza próbka 12 |
| D18 | uchwyt silnika barku NEMA 17 i płyta z 4 wkładkami z [cad/propozycja_uchwyt_barku](cad/propozycja_uchwyt_barku/README.md) zamiast `2_trzymacz_silnika` i `1_gora_obrotowa`; oś silnika 102,2 pod J2, kołnierz 9,5 od środka paska | silnik mieści się w oknie stojaka, w złożeniu 0 kolizji, zapas w MES powyżej 3 (skrypt) | przyjęta 22.12.2026 |
| D19 | pasek barku zostaje GT2 6 mm, sprawdzamy go na próbie; gdy przeskakuje: pasek o skoku 3 mm, nie szerszy | potrzeba 80–116 N, a [karta typowego paska 6 mm](https://www.handsontec.com/dataspecs/gt2-belt-B.pdf) zaleca ok. 28 N; 9 mm też nie wystarcza (proporcjonalnie ok. 39–42 N) i nie mieści się w uchwycie | przyjęta 22.12.2026 |
| D20 | oś 4: silnik zostaje, program ogranicza zgięcie dłoni w bok do ok. 30° przy 100 g; gdy to przeszkadza: silnik z przekładnią | dłoń całkiem w bok wymaga 0,25 N·m, silnik ma 0,18; przy 30° wystarczy 0,25 × sin 30° = 0,13 N·m | przyjęta 22.12.2026 |
| D21 | druk: 4 obrysy, wypełnienie 40%, wyjątek: stojaki `2_stojak_*` 5 obrysów, 50%; do obliczeń masy ze slicera (rozdział 5) zamiast 414 g | wybrane mocniejsze ustawienia mimo większej masy | przyjęta 22.12.2026 |
| D22 | łokieć: mocniejszy silnik osi 3 **albo** ładunek ok. 50 g zamiast 100 g (zapas 1,3 bez osprzętu; z osprzętem taki zapas jest przy ok. 30 g). Kandydat: 14HS20-1504S (0,40 N·m, 1,5 A, długość 52 zamiast 34, 350 g). Mieści się: 0 kolizji w złożeniu, w ruchu najmniej 2,8 do prawego stojaka | przy 100 g łokieć potrzebuje 0,83–0,92 N·m, a ma ok. 0,85; z 14HS20-1504S byłoby ok. 1,9 (ten sam sposób liczenia, 0,85 × 0,40 / 0,18) | propozycja |
| D23 | mocowanie do bazy: 6 śrub M4 na wylot przez uszy podstawy (4 na R96, 2 z tyłu) do jednej płyty, sklejka 10 albo aluminium 4; płyta leży na obudowie, a 4 pasy 12 × 3 po bokach ściągają ją do ramy środkowej bazy | rama jest sztywna i ma gotowe otwory M3; przy 12 N·m pasy, śruby, płyta i uszy mają zapas ponad 3 (rozdział 5) | uszy i zasada przyjęte 29.12.2026; **przestawienie E-STOP-u: propozycja, czeka na zgodę zespołu**; wymiary płyty i pasów po przymiarce |
| D24 | stalowe kołki Ø7 h9 zamiast czopów z PLA, w otworach na wylot, z nasadą Ø16: oś 1 (17, w części 11) i koło pośrednie osi 3 w `3_ramie_klapa` (29, w części 23) | czopy z PLA miały zapas 1,1–1,4 i 0,9, z kołkami jest 3,3 i 5,6 (rozdział 5). Otwór z dnem w klapie dawał tylko 2,6 | przyjęta 29.12.2026, w częściach i złożeniach |
| D25 | `2_stojak_prawy_silnik`: skos 45° × 0,6 u nasady słupka tulejki J2 (`SKOS_SLUPKA_J2`) | zapas przy próbie barku 2,0 → 2,2 (w samym rogu 3,2), wynik niepewny. Planowane 0,7 miałoby do obracającej się części łożyska 0,34, przy 0,6 jest 0,41 (rozdział 5) | przyjęta 29.12.2026, w części i złożeniach |

## 8. Otwarte sprawy i pomiary
Główne zadania i kto co decyduje: [PODSUMOWANIE.md](PODSUMOWANIE.md).

| Sprawa | Co zrobić | Co blokuje |
|---|---|---|
| Silnik łokcia nie ma zapasu przy 100 g (D22) | wybrać mocniejszy silnik albo mniejszy ładunek | zakup silnika osi 3 |
| Mocowanie do bazy (D23): wymiary bazy są ze zdjęć | przymiarka na robocie (rozdział 5), poprawić stałe w `tools/plyta_bazy.py` | cięcie płyty i zakup śrub M3 |
| E-STOP stoi tam, gdzie ma leżeć płyta (D23) | zgoda zespołu na przestawienie | cięcie płyty |
| Słupek łożyska J2 w `2_stojak_prawy_silnik` ma ze skosem zapas ok. 2,2, czyli dalej poniżej 3, wynik niepewny (D25) | obejrzeć go po próbie obciążenia (rozdział 5) | nic |
| Limity osi w URDF nie chronią przed uderzeniem w ramię, bazę i LiDAR | wpisać zakresy z tabeli niżej do programu ruchu | uruchomienie |
| Silniki w `urdf/arm.xacro` stoją obok miejsca z CAD-u: oś 3 o 40, oś 5 o 28, bark o 11 (ma być 102,2 pod J2) | poprawić razem z masami ze slicera | nic, zmienia tylko rozkład mas |
| Uchwyt i płyta AB są przyjęte (D18), ale nie ma ich w `cad/step/` i `cad/stl/` | przenieść | druk obu części |

**Bezpieczne zakresy osi: wstępne, wymiary bazy ze zdjęć.** Stopnie jak w URDF. Policzone co 5° z płytą, kątownikami, pasami, bazą, LiDAR-em i dłuższym silnikiem łokcia (52):

| Oś | Limit w URDF | Bezpiecznie |
|---|---|---|
| 1 | −90…45 | cały przy regułach niżej |
| 2 | 10…135 | od 80 cały; poniżej 80 tylko gdy j2 + j3 ≥ −60 **i** j2 + j3 + j5 ≥ −80 |
| 3 | −170…0 | −100…0; od −170 do −100 (ramię złożone) tylko gdy j2 ≥ 80, j4 = 0 i j5 ≥ 30 |
| 4 | −90…90 | cały, gdy j3 ≥ −100; ładunek ogranicza go do 30° (D20) |
| 5 | −90…90 | −88…88 |
| 6 | −90…90 | cały przy regułach powyżej |
| chwytak | −7,5…35 | −7…35 |

- Zmiany: suma j2 + j3 od −60 (było −70), j2 + j3 + j5 od −80 (−90), j3 od −100 (−105), ramię złożone od j2 = 80 (60). Przy starych regułach dłoń zahaczała o bazę. Tylko próg „od 80 cały” jest łagodniejszy (było 85).
- Sprawdzone też na 240 tys. losowych pozycji między krokami: 0 kolizji. Za kolizję liczy się odstęp poniżej ok. 1,5. Kabli i ugięcia ramienia nie ma w modelu.
- Po przymiarce na robocie policzyć jeszcze raz.

**Pomiary**
- [ ] Baza: potwierdzić rozstaw kół 22,3 cm, zmierzyć środek masy na boki (dwie wagi) i napięcie baterii (ramię potrzebuje 24 V).
- [ ] Baza przy mocowaniu: przymiarka z rozdziału 5 (otwory M3 i szczelina na nakrętki, drugi bok ramy, dystanse, miejsce E-STOP-u, gdzie zaczyna się niższy przód).
- [ ] Przedramię na oryginale od osi łokcia do osi nadgarstka: 228,6 (praca) czy 234,6 (CAD). Karta naszego PLA: wytrzymałość w poprzek warstw i temperatura mięknięcia.
- [ ] Próba barku: temperatura silnika i plastiku co 5 min, aż przestanie rosnąć (co najmniej 30 min); najniższy `IHOLD`, który trzyma 100 g na osiach 2–5.
- [ ] Po zakupie: łożyska, kulki, pręt (6,96–7,00), kołnierz, długość wału przekładni (21,5 ± 1) i masa silnika barku. Po złożeniu: naciąg pasków (barku ok. 55–63 N na cięgno, rozdział 5).

**Sprawdzić na oryginalnym ramieniu**
- [ ] Koło pośrednie osi 3: gdzie siedzi, którą stroną do klapy, czy jest miejsce na kołnierz Ø36,87 × 1.
- [ ] Ile łożysk ma każde koło; gdzie są tulejki i jaka śruba je trzyma; co trzyma `3_zebatka_54` z drugiej strony. Bieżnie: czy każda kieszeń ma kulkę, jak się je wkłada, jaki jest luz osiowy.
- [ ] Czy 2 osie z otworami pod wkładki po obu stronach (`3_zebatka_54` i `4_przejscie_lokiec`) są używane. Do czego są otwory M2,5 w `1_gora_podstawy_nakladka`, `3_lokiec_lacznik` i `2_zebatka_108`.
- [ ] Napinacze: co jest rolką i jaką ma średnicę. Słupki w `2_stojak_prawy_silnik` i `4_przejscie_lokiec`: do czego są.
- [ ] Silnik barku: czym jest trzymany i jak daleko od kołnierza jest koło. Oś 4: jak wał przenosi moment.

## 9. Jak odtworzyć pliki
Potrzebne: oryginał `6-axis-robot-arm` (katalog `3d_models`) i venv z `cadquery-ocp`. Do MES także `gmsh`, `scikit-fem` i `pypardiso`, do wykresu przewracania `matplotlib`. Uruchamiać po kolei z katalogu `robotic_arm_scaled`:

```powershell
$PY = "..\.venv\Scripts\python.exe"; $SRC = "<ścieżka do 6-axis-robot-arm\3d_models>"
& $PY tools\build_scaled_cad.py $SRC .     # skaluje oryginał, kilka sekund
& $PY tools\fix_print.py $SRC .            # poprawki do druku i złożenie, ok. 3 min; zawsze po build
& $PY tools\make_test_samples.py $SRC .    # próbki do cad/test
& $PY tools\zlozenie_zakupy.py $SRC .      # złożenie z zakupami i lista kolizji, ok. 3 min
& $PY tools\mes_obciazenia.py $SRC         # siły do MES
& $PY tools\mes_fem.py                     # MES, ok. 40 min, do 11 GB RAM; tabela na ekranie
& $PY tools\analiza_przewracania.py        # przewracanie, kilka sekund; stałe na górze skryptu
& $PY tools\plyta_bazy.py                  # płyta i pasy (wstępnie): otwory, siły, ugięcie, ok. 1,5 min
& $PY tools\plyta_bazy.py --cad docs\img\mocowanie_bazy.png    # pasy, dystanse, przymiar, DXF i rysunek, kilka sekund
```

- `fix_print.py` nie uruchomi się drugi raz na poprawionych plikach. Zawsze najpierw `build_scaled_cad.py`. STEP i STL bez zmian w geometrii mogą różnić się datą albo kolejnością trójkątów. Takich plików nie commitować.
- Podgląd PNG: `tools/preview.py <plik.step> <wynik.png>`. Generowanie URDF: [SIM.md](SIM.md).

**`cad/zlozenie_z_zakupami.step` w Inventorze:** przy otwieraniu w „Opcje…” wybrać import jako „Złożenie”. Nazwy: `DRUK_` to części drukowane,
`ZAKUP_` kupowane, `KOLIZJA_` miejsca nachodzenia. Są w nim też stalowe kołki oraz wstępna płyta, kątowniki i pasy z dystansami, bez śrub i samej bazy.
Płytę wyłącza `PLYTA_BAZY = None` w `tools/zlozenie_zakupy.py`, silnik łokcia zmienia `SILNIK_LOKCIA`. Kolizji nie ma z oboma silnikami.

**Uchwyt barku w obu złożeniach jest przyjęty (D18).** Zamiast `2_trzymacz_silnika` i `1_gora_obrotowa` stoją części
z [cad/propozycja_uchwyt_barku](cad/propozycja_uchwyt_barku/README.md), w złożeniu z zakupami z końcówką `_propozycja` w nazwie. Pliki w `cad/step/` są bez zmian.
- Oś silnika barku jest 102,2 pod J2 (D5). Bezpieczne zakresy osi w ruchu są w rozdziale 8.
- Powrót do starego układu: w `tools/fix_print.py` ustawić `UCHWYT_BARKU = 'stary'` i uruchomić po kolei `build_scaled_cad.py`, `fix_print.py`
  i `zlozenie_zakupy.py`. Silnik wraca wtedy na 91,1 pod J2 i są dwie kolizje: z `2_stojak_prawy_silnik` i z `2_trzymacz_silnika`.
