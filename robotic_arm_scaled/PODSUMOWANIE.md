# Ramię 27/32: podsumowanie stanu

Stan na 29.12.2026. Praca KJ i AB. Szczegóły i powody decyzji są w [RAMIE.md](RAMIE.md).

## 1. W skrócie

- **Nie drukować jeszcze całego ramienia.** Najpierw [próbki](RAMIE.md#3-próbki).
- **Ramię da się złożyć, ale po poprawkach.** 23.12 sprawdziliśmy części, montaż, kolizje, obliczenia i zakupy ([otwarte sprawy](RAMIE.md#8-otwarte-sprawy-i-pomiary)).
- **Silnik barku i koło 20 zębów można zamawiać.** Producent potwierdził 26.12, że wał wytrzyma 300 N, a potrzeba najwyżej ok. 160 N ([szczegóły](RAMIE.md#6-zakupy-wymagania-i-ilości)).
- **Nie zamawiać silnika łokcia.** [Nie ma zapasu przy 100 g](RAMIE.md#momenty-napędów).
- **Mocowanie do bazy jest zaprojektowane, jeszcze bez przymiarki.** Płyta leży na obudowie, 4 pasy ściągają ją do ramy środkowej ([opis](RAMIE.md#mocowanie-do-bazy-d23)). Wymiary są ze zdjęć, więc płyty jeszcze nie ciąć.
- **`1_podstawa_duza` jeszcze nie drukować:** czop łożyska osi 1 ma zapas 1,1–1,4 zamiast 3, propozycja to stalowy kołek (D24).
- **Baza jest wystarczająco ciężka.** Waży 4,15–4,65 kg, a [potrzeba ok. 3,05 kg](RAMIE.md#przewracanie-bazy). Bokiem nie hamować mocniej niż 1 m/s².
- **Uchwyt silnika barku i płyta AB są przyjęte** i stoją w obu złożeniach. Kolizji w złożeniu nie ma. W ruchu trzeba pilnować [bezpiecznych zakresów osi](RAMIE.md#8-otwarte-sprawy-i-pomiary).
- **Zapas 3 mają wszystkie policzone części ramienia oprócz pięciu:** cztery mają 2,6–2,9 (przyjęte, sprawdzi je [próba obciążenia](RAMIE.md#wytrzymałość-mes)), a czop osi 1 w podstawie 1,1–1,4. Wynik prawego stojaka jest niepewny.
- **Ustalone 22.12:** ładunek 100 g, pasek barku 6 mm, oś 4 z ograniczonym ruchem ([decyzje D16, D19, D20](RAMIE.md#7-decyzje)).

## 2. Co zrobiliśmy

| Rzecz | Kto | Gdzie leży |
|---|---|---|
| 22 poprawione części | KJ | `cad/step/`, `cad/stl/`, [opis](RAMIE.md#2-części) |
| 11 próbek i tulejka łożyska | KJ | `cad/test/`, tulejka w `cad/stl/`, [opis](RAMIE.md#3-próbki) |
| złożenie ramienia i złożenie z zakupami | KJ | `cad/robotic_arm_scaled_assembly.step`, `cad/zlozenie_z_zakupami.step` |
| MES 8 części nośnych (skrypt) | KJ | `docs/mes/`, [wyniki](RAMIE.md#wytrzymałość-mes) |
| przewracanie bazy | KJ | [wyniki](RAMIE.md#przewracanie-bazy) |
| wymagania do zakupów | KJ | [śruby i łożyska](RAMIE.md#4-śruby-wkładki-łożyska-kulki), [reszta](RAMIE.md#6-zakupy-wymagania-i-ilości) |
| uchwyt silnika barku pod NEMA 17 | AB | [propozycja_uchwyt_barku](cad/propozycja_uchwyt_barku/README.md) |
| płyta obrotowa z 4 wkładkami | AB | jw. |
| MES uchwytu i płyty (skrypt) | AB | jw., [wyniki](RAMIE.md#wytrzymałość-mes) |
| wykrycie problemów z paskiem barku, osią 4 i masą wydruków | AB | rozwiązania: [D19, D20, D21](RAMIE.md#7-decyzje) |

## 3. Do zatwierdzenia

⏳ = czeka na sprawdzenie. Każdy wpisuje wynik tylko za siebie.
Jeśli coś się nie zgadza, napisz, który to plik, co mierzysz i jaki masz wynik.

| Praca AB | AB | KJ |
|---|---|---|
| uchwyt `2_trzymacz_silnika_NEMA17_propozycja.step` | wymiary sprawdzone | przyjęte 22.12, kontrola w Inventorze ⏳ |
| płyta `1_gora_obrotowa_4_wkladki_propozycja.step` | wymiary sprawdzone | przyjęte 22.12, kontrola w Inventorze ⏳ |
| `zlozenie.png` | policzone skryptem | ⏳ |
| `README.md` uchwytu | ⏳ | ⏳ |

Co KJ ma sprawdzić w Inventorze:

- [ ] Uchwyt: otwór Ø25,4 na czop, 4 × Ø4,5 na średnicy 35 mm, 4 × Ø3,88 w rozstawie 42,7 × 62,4 mm.
- [ ] Płyta: 2 nowe otwory Ø4,72 w (−17,0; ±31,2). Razem ze starymi (25,7; ±31,2) pasują do uchwytu.
- [ ] Złożenie: otwory się pokrywają, a przekładnia nie dotyka uchwytu poza kołnierzem.

| Praca KJ | AB |
|---|---|
| 22 poprawione części i oba złożenia | ⏳ |
| 11 próbek i tulejka | ⏳ |
| MES 8 części i przewracanie | ⏳ |
| wymagania i ilości do zakupów | ⏳ |

## 4. Czekamy i do decyzji

- [x] **Silnik barku** `17HS19-1684S-MG5`: StepperOnline odpowiedział 26.12, wał i wymiary pasują, plan B niepotrzebny.
      Montować złączem do góry albo w bok: [RAMIE.md, rozdział 6](RAMIE.md#6-zakupy-wymagania-i-ilości).
- [ ] **Łokieć (D22):** mocniejszy silnik czy ok. 50 g ładunku zamiast 100 g? [Decyzje](RAMIE.md#7-decyzje).
- [ ] **Mocowanie ramienia do bazy (D23):** przymiarka na robocie i miejsce na E-STOP.
- [ ] **Czop osi 1 (D24):** stalowy kołek zamiast czopu z PLA?
- [ ] **Zgoda autora oryginału** na użycie i publikację plików. Jego repo nie ma licencji, a nasze części, także nowa płyta, to przeróbki jego plików.
      Do ustalenia, kto do niego pisze.
- [ ] **ADR o skali 27/32:** do napisania.
- [ ] **Model krańcówek:** do wyboru, od niego zależą uchwyty.

## 5. Do zrobienia

| Zadanie | Kto | Kiedy |
|---|---|---|
| wydrukować [próbki](RAMIE.md#3-próbki) i sprawdzić luzy | do ustalenia | przed drukiem ramienia |
| próba barku na 4 N·m, na niej też pasek 6 mm | KJ i AB razem | gdy przyjdzie silnik |
| poprawić części z [listy otwartych spraw](RAMIE.md#8-otwarte-sprawy-i-pomiary) | do ustalenia | przed drukiem tych części |
| odświeżyć pliki MES w `docs/mes/` | do ustalenia | przed kontrolą w Inventorze |
| sprawdzić MES w Inventorze (0 z 9 części) | do ustalenia | do ustalenia |
| policzyć siły i MES łokcia ([4 części](RAMIE.md#8-otwarte-sprawy-i-pomiary)) | do ustalenia | do ustalenia |
| przerysować chwytak pod serwa MG92B | do ustalenia | po zmierzeniu serwa |
| narysować uchwyty krańcówek | do ustalenia | po wyborze modelu |
| obejrzeć oryginał ([lista](RAMIE.md#8-otwarte-sprawy-i-pomiary)) | do ustalenia | do ustalenia |
| wpisać masy i pomiary bazy do URDF | do ustalenia | do ustalenia |

## 6. Zakupy

Najpierw sprawdzić, czy czegoś nie ma już w kole. Wymagania: RAMIE.md, rozdziały
[4](RAMIE.md#4-śruby-wkładki-łożyska-kulki) i [6](RAMIE.md#6-zakupy-wymagania-i-ilości).

**Można zamawiać**

- [ ] łożyska 607ZZ, 10 szt., i kulki stalowe 4 mm, 300 szt., do nich gęsty smar
- [ ] otwarty pasek GT2 6 mm, 2 m, pręt stalowy Ø7 h9, 1 odcinek, i klej epoksydowy
- [ ] filament PLA, 3 kg
- [ ] do próbek: małe paczki wkładek M3, M2,5 i M2, po kilka śrub M2, M2,5, M3 i M4, nakrętki M4
- [ ] sterownik TMC2209 z UART i radiatorem, na razie 1 szt.
- [ ] silnik barku `17HS19-1684S-MG5`, 1 szt., i koło GT2 20 zębów do niego: otwór 8, długość 16 mm, 1 szt.
- [ ] silniki NEMA 14: 2 szt. o długości 34 mm (osie 1 i 4) i 1 szt. 26 mm (oś 5)
- [ ] serwo MG92B, 1 szt. do zmierzenia

**Wstrzymać**

- silnik łokcia (oś 3), do decyzji D22
- paski zamknięte: równe albo trochę dłuższe, [nigdy krótsze](RAMIE.md#6-zakupy-wymagania-i-ilości); 338 i 342 mm może być trudno kupić
- komplet wkładek (po próbce 8), rolki napinaczy, reszta serw i krańcówki
- zasilacz 24 V, przetwornica i NUCLEO: najpierw sprawdzić, co jest w kole
