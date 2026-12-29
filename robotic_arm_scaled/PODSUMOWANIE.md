# Ramię 27/32: podsumowanie stanu

Stan na 29.12.2026. Praca KJ i AB. Szczegóły i powody decyzji są w [RAMIE.md](RAMIE.md). Wymiary w milimetrach.

## 1. W skrócie

- **Teraz drukujemy tylko próbki i przymiary do bazy.** Co można drukować potem, pokazuje [tabela „Druk”](RAMIE.md#druk).
- **W złożeniu nie ma kolizji**, także z płytą bazy, pasami i mocniejszym silnikiem łokcia.
- **Płyty bazy jeszcze nie ciąć:** jej wymiary są ze zdjęć.
- **Silnika łokcia nie zamawiać:** obecny nie ma zapasu przy 100 g.
- **Silnik barku i koło 20 zębów można zamawiać.**

## 2. Co gotowe

| Rzecz | Kto | Gdzie |
|---|---|---|
| 24 poprawione części, stalowe kołki zamiast słabych czopów | KJ | `cad/step/`, `cad/stl/`, [opis](RAMIE.md#2-części) |
| 12 próbek i tulejka łożyska | KJ | `cad/test/`, [opis](RAMIE.md#3-próbki) |
| uchwyt silnika barku i płyta obrotowa z 4 wkładkami | AB | [propozycja_uchwyt_barku](cad/propozycja_uchwyt_barku/README.md) |
| oba złożenia, drugie z zakupami, płytą i pasami | KJ | `cad/robotic_arm_scaled_assembly.step`, `cad/zlozenie_z_zakupami.step` |
| mocowanie do bazy: płyta, 4 pasy, dystanse, przymiary | KJ | `cad/mocowanie_bazy/`, [opis](RAMIE.md#mocowanie-do-bazy-d23) |
| obliczenia: wytrzymałość, momenty, przewracanie bazy | KJ, uchwyt i płyta AB | [wyniki](RAMIE.md#5-wyniki-obliczeń) |
| bezpieczne zakresy osi, wstępne | KJ | [tabela](RAMIE.md#8-otwarte-sprawy-i-pomiary) |
| lista śrub, łożysk i napędów | KJ | [śruby i łożyska](RAMIE.md#4-śruby-wkładki-łożyska-kulki), [reszta](RAMIE.md#6-zakupy-wymagania-i-ilości) |

Zapas 3 mają prawie wszystkie policzone części. Cztery mają 2,6–2,9 (przyjęte, sprawdzi je [próba obciążenia](RAMIE.md#wytrzymałość-mes)), a słupek łożyska w prawym stojaku ok. 2 (wynik niepewny, D25).

## 3. Kto co ma zdecydować

| Decyzja | Kto | Co na nią czeka |
|---|---|---|
| **E-STOP na bazie** (D23): zgoda na przestawienie go poza płytę | zespół | płyta bazy |
| **Łokieć** (D22): mocniejszy silnik 14HS20-1504S czy ok. 50 g ładunku zamiast 100 g | zespół | zakup silnika osi 3 |
| **Prawy stojak** (D25): skos u nasady słupka łożyska | KJ i AB | druk `2_stojak_prawy_silnik` |
| **Zgoda autora oryginału** na użycie i publikację plików (jego repo nie ma licencji). Ustalić, kto pisze | zespół | publikacja plików |
| **Model krańcówek** | zespół | uchwyty krańcówek |
| **ADR o skali 27/32** | zespół, autor do ustalenia | nic |

## 4. Co zostało

| Zadanie | Kto | Kiedy |
|---|---|---|
| wydrukować [próbki](RAMIE.md#3-próbki) i sprawdzić luzy | do ustalenia | teraz |
| [przymiarka na bazie](RAMIE.md#mocowanie-do-bazy-d23): otwory M3, dystanse, nowe miejsce E-STOP-u | do ustalenia | przed cięciem płyty |
| próba barku na 4 N·m, na niej też pasek 6 mm | KJ i AB razem | gdy przyjdzie silnik |
| kontrola w Inventorze (0 z 9 części), najpierw odświeżyć `docs/mes/` | do ustalenia | przed drukiem podstawy, uchwytu i płyty AB |
| przenieść uchwyt i płytę AB do `cad/step/` i `cad/stl/` | do ustalenia | przed ich drukiem |
| przerysować chwytak pod serwa MG92B | do ustalenia | po zmierzeniu serwa |
| obejrzeć oryginał ([lista](RAMIE.md#8-otwarte-sprawy-i-pomiary)) | do ustalenia | przed drukiem koła pośredniego |
| wpisać masy, osie silników i pomiary bazy do URDF | do ustalenia | po pomiarach |

## 5. Do sprawdzenia nawzajem

⏳ = czeka na sprawdzenie. Każdy wpisuje wynik tylko za siebie. Gdy coś się nie zgadza: plik, co mierzysz, jaki wynik.

| Praca AB | AB | KJ |
|---|---|---|
| uchwyt `2_trzymacz_silnika_NEMA17_propozycja.step` | wymiary sprawdzone | przyjęte 22.12, kontrola w Inventorze ⏳ |
| płyta `1_gora_obrotowa_4_wkladki_propozycja.step` | wymiary sprawdzone | przyjęte 22.12, kontrola w Inventorze ⏳ |
| `zlozenie.png` | policzone skryptem | ⏳ |
| `README.md` uchwytu | ⏳ | ⏳ |

| Praca KJ | AB |
|---|---|
| 24 poprawione części i oba złożenia | ⏳ |
| 12 próbek i tulejka | ⏳ |
| obliczenia i mocowanie do bazy | ⏳ |
| wymagania i ilości do zakupów | ⏳ |

Co KJ ma sprawdzić w Inventorze:

- [ ] Uchwyt: otwór Ø25,4 na czop, 4 × Ø4,5 na średnicy 35, 4 × Ø3,88 w rozstawie 42,7 × 62,4.
- [ ] Płyta: 2 nowe otwory Ø4,72 w (−17,0; ±31,2). Razem ze starymi (25,7; ±31,2) pasują do uchwytu.
- [ ] Złożenie: otwory się pokrywają, a przekładnia nie dotyka uchwytu poza kołnierzem.

## 6. Zakupy

Najpierw sprawdzić, czy czegoś nie ma już w kole.

**Można zamawiać**

- [ ] łożyska 607ZZ, 10 szt., i kulki stalowe 4 mm, 300 szt. (potrzeba 201), do nich gęsty smar
- [ ] otwarty pasek GT2 6 mm, 2 m
- [ ] pręt stalowy Ø7 h9, co najmniej 100 mm (na 3 kołki), klej epoksydowy i wiertło Ø7,0
- [ ] filament PLA, 3 kg, i PETG na pasy, ok. 100 g
- [ ] do próbek: małe paczki wkładek M3, M2,5 i M2, po kilka śrub M2, M2,5, M3 i M4, nakrętki M4
- [ ] sterownik TMC2209 z UART i radiatorem, na razie 1 szt.
- [ ] silnik barku `17HS19-1684S-MG5`, 1 szt., i koło GT2 20 zębów do niego: otwór 8, długość 16, 1 szt.
- [ ] silniki NEMA 14: 2 szt. o długości 34 (osie 1 i 4) i 1 szt. 26 (oś 5)
- [ ] serwo MG92B, 1 szt. do zmierzenia

**Wstrzymać**

- silnik łokcia (oś 3), do decyzji D22
- płyta bazy i śruby M3 do ramy, do przymiarki
- paski zamknięte GT2: [1 × 410, 3 × 348, 1 × 260](RAMIE.md#6-zakupy-wymagania-i-ilości), nigdy krótsze; bark po próbie, oś 3 po obejrzeniu oryginału
- komplet wkładek (po próbce 8), rolki napinaczy, reszta serw i krańcówki
- zasilacz 24 V, przetwornica i NUCLEO: najpierw sprawdzić, co jest w kole
