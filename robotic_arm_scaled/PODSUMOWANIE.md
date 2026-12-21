# Ramię 27/32: podsumowanie stanu

Stan na 21.12.2026.

**Status: ⏳ czeka na sprawdzenie.** Kacper, zerknij proszę na rozdział [Do zatwierdzenia](#do-zatwierdzenia).

Liczby pochodzą z roboczej wersji ramienia z 20.12. Jej dokumentów i poprawionych części nie ma jeszcze na GitHubie.

## W skrócie

- **Silnik barku** pasuje i można go zamawiać.
- **Uchwyt tego silnika** był do przerysowania. Jest gotowy szkic: [propozycja_uchwyt_barku](cad/propozycja_uchwyt_barku/README.md).
- **MES nie jest skończony.** Skrypt policzył główne części, ale nikt nie potwierdził ich w Inventorze, a łokcia nie liczono.
- **Do decyzji:** szerokość paska barku i to, co zrobić z osią 4.

## Do zatwierdzenia

**Kacper (KJ):** przejrzyj proszę, co jest na tym branchu, i jeśli możesz, sprawdź to niezależnie w Inventorze.
Jeśli coś się nie zgadza, napisz, który to plik, co mierzysz i jaki masz wynik.

| Plik w `cad/propozycja_uchwyt_barku/` | Co to | AB | KJ |
|---|---|---|---|
| `2_trzymacz_silnika_NEMA17_propozycja.step` | nowy uchwyt silnika barku | ✅ wymiary | ⏳ |
| `1_gora_obrotowa_4_wkladki_propozycja.step` | płyta obrotowa z 2 nowymi otworami | ✅ wymiary | ⏳ |
| `zlozenie.png` | uchwyt, płyta i przekładnia razem | policzone skryptem | ⏳ |
| `README.md` | wymiary, siły do MES, montaż | ⏳ | ⏳ |
| `PODSUMOWANIE.md` (ten plik) | stan prac, zakupy, decyzje | ⏳ | ⏳ |

Co sprawdzić (szczegóły i wymiary są w [README szkicu](cad/propozycja_uchwyt_barku/README.md)):

- [ ] Uchwyt: otwór Ø25,4 na czop, 4 × Ø4,5 co 35 mm, 4 × Ø3,88 w rozstawie 42,7 × 62,4 mm.
- [ ] Płyta: 2 nowe otwory Ø4,72 w (−17,0; ±31,2). Razem ze starymi (25,7; ±31,2) pasują do uchwytu.
- [ ] Złożenie: otwory się pokrywają, a przekładnia nie dotyka uchwytu poza kołnierzem.
- [ ] Zakupy: ilości mają sens i nie ma tych rzeczy w kole.
- [ ] Decyzje z rozdziału 3: Twoje zdanie.

## 1. Wytrzymałość (MES)

- [x] 8 części nośnych policzonych skryptem (gmsh + scikit-fem). 7 z nich ma wymagany zapas 3.
- [x] Szkic uchwytu i płyta z 4 wkładkami policzone skryptem. Obie części mają zapas powyżej 3.
- [ ] Kontrola w Inventorze: 0 z 9 części (7 z tabeli, uchwyt i nowa płyta).
- [ ] Łokieć: `3_lokiec_silnik`, `3_lokiec_lacznik`, `4_przejscie_lokiec`, `4_na_wal_silnika`. Brakuje sił do obliczeń.

| Część | Naprężenie | Zapas | Inventor |
|---|---|---|---|
| `1_gora_obrotowa`, stary układ z 2 wkładkami | 13,3 MPa | **1,9, za mało** | nie trzeba, jeśli szkic zostanie przyjęty |
| `1_gora_obrotowa`, szkic z 4 wkładkami | 3,3 MPa | 7,5 (ostrożnie ok. 6) | do zrobienia |
| nowy uchwyt silnika barku, szkic | 4,8 MPa | 5,2 | do zrobienia |
| `4_przedramie_silnik` | 6,5 MPa | 3,8 | do zrobienia |
| `4_przedramie_klapa` | 6,0 MPa | 4,2 | do zrobienia |
| `3_ramie_glowne` | 4,6 MPa | 5,4 | do zrobienia |
| `2_stojak_prawy_silnik` | 2,9 MPa | 8,7 | do zrobienia |
| `3_ramie_klapa` | 2,6 MPa | 9,8 | do zrobienia |
| `2_stojak_lewy` | 1,2 MPa | 21 | do zrobienia |
| `2_zebatka_108` | 0,4 MPa | 59 | do zrobienia |

Warunki: ramię wyciągnięte poziomo, 130 g w chwytaku, PLA w poprzek warstw (25 MPa).

## 2. Zakupy

### Dobrane, można zamawiać

- [x] **Silnik barku** `17HS19-1684S-MG5`, 1 szt. Wał wytrzyma 300 N, potrzeba ok. 160 N.
- [x] **Sterownik TMC2209 z UART**, na razie 1 szt., z radiatorem.
- [x] **Łożyska 607ZZ**, 10 szt.
- [x] **Kulki stalowe 4,00 mm** (tolerancja ±0,01 mm), 250 szt.
- [x] **Wkładki gwintowane**, na początek po małej paczce:
  - M3: średnica 5 mm, długość do 4,2 mm
  - M2,5: otwór 3,4–3,7 mm, długość do 4,2 mm
  - M2: średnica do 3,6 mm, długość do 3,0 mm
- [x] **Pasek GT2 6 mm otwarty**, 2 m, do próbek.
- [x] **Pręt stalowy Ø7 h9**, 1 odcinek, na kołek łożyska barku.
- [x] **Śruby do próbek**: po kilka M2, M2,5, M3, M4 i nakrętki M4.

### Najpierw coś ustalić

- [ ] **Pasek barku** (170 zębów, ok. 340 mm) i **koło 20 zębów** z otworem 8 mm: czekają na decyzję 6 czy 9 mm.
- [ ] **Zasilacz 24 V, min. 5 A**, bezpiecznik i E-STOP: sprawdzić, co jest w kole.
- [ ] **4 silniki NEMA 14**: czekają na decyzję o osi 4.
- [ ] **Serwa MG92B i krańcówki**: wybrać model, bo z wymiarów powstanie chwytak. Kupić na końcu.
- [ ] **Paski osi 3 i śruby napinaczy**: długości poznamy po obejrzeniu oryginału.

## 3. Do decyzji zespołu

- [ ] **Szkic uchwytu silnika barku:** przyjmujemy czy poprawiamy?
- [ ] **Pasek barku 6 czy 9 mm?** Przeniesie 80–116 N, a
      [karta typowego paska GT2 6 mm](https://www.handsontec.com/dataspecs/gt2-belt-B.pdf) zaleca ok. 28 N. Szkic jest pod 6 mm.
- [ ] **Oś 4.** Silnik trzyma najwyżej 0,18 N·m, a 100 g przy dłoni wyciągniętej w bok wymaga 0,24 N·m.
      Ograniczamy ruch czy dajemy silnik z przekładnią?
- [ ] **Zgoda autora oryginału.** Jego repo nie ma licencji, a nowa płyta jest przeróbką jego części (`README.md`, „Ograniczenia”).
- [ ] **Próba barku na 4 N·m** zamiast 3 N·m. Samo utrzymanie 100 g wymaga 2,75 N·m, a z cięższymi wydrukami 3,2–3,5 N·m.

## 4. Co jeszcze sprawdzić

- [ ] Zważyć części w slicerze. Obliczenia zakładają 414 g ruchomych wydruków, szacunek z plików STL to 730–870 g.
- [ ] Zważyć bazę. Potrzeba co najmniej 2,7 kg, a z cięższymi wydrukami do ok. 3,2 kg.
- [ ] Wydrukować próbki i sprawdzić luzy, zanim ktoś wydrukuje całe ramię.
- [ ] Zdobyć brakujące skrypty z `tools/` (m.in. `fix_print.py`, `mes_fem.py`), bo bez nich nie da się poprawić luzów.
