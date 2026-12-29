#!/usr/bin/env python3
"""Poprawki do druku części w skali 27/32 (faza 1: to, co nie zależy od silników).

Użycie (z katalogu robotic_arm_scaled, Windows):
    ..\\.venv\\Scripts\\python.exe tools\\build_scaled_cad.py <katalog 3d_models> .
    ..\\.venv\\Scripts\\python.exe tools\\fix_print.py <katalog 3d_models> .

Skrypt czyta cad/step/*.step, poprawia wybrane części i zapisuje je z powrotem
(STEP + STL), a potem odświeża cad/robotic_arm_scaled_assembly.step. Wymaga
plików prosto z build_scaled_cad.py: drugie uruchomienie na poprawionych
plikach zostanie zatrzymane przez strażnika (patrz RAW_VOLUME).
Co poprawia, opisuje RAMIE.md rozdz. 2. Który uchwyt barku trafia do złożeń, wybiera UCHWYT_BARKU.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_scaled_cad as base  # noqa: E402  (PARTS, load, SCALE, write_step)

from OCP.Bnd import Bnd_Box  # noqa: E402
from OCP.BRep import BRep_Builder  # noqa: E402
from OCP.BRepAdaptor import BRepAdaptor_Surface  # noqa: E402
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse  # noqa: E402
from OCP.BRepBndLib import BRepBndLib  # noqa: E402
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace,  # noqa: E402
                                BRepBuilderAPI_MakeWire, BRepBuilderAPI_Transform)
from OCP.BRepCheck import BRepCheck_Analyzer  # noqa: E402
from OCP.BRepClass3d import BRepClass3d_SolidClassifier  # noqa: E402
from OCP.BRepGProp import BRepGProp, BRepGProp_Face  # noqa: E402
from OCP.BRepMesh import BRepMesh_IncrementalMesh  # noqa: E402
from OCP.BRepPrimAPI import (BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism,  # noqa: E402
                             BRepPrimAPI_MakeRevol, BRepPrimAPI_MakeSphere, BRepPrimAPI_MakeTorus)
from OCP.GC import GC_MakeArcOfCircle, GC_MakeSegment  # noqa: E402
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_Torus  # noqa: E402
from OCP.GeomAPI import GeomAPI_Interpolate  # noqa: E402
from OCP.gp import gp_Ax1, gp_Ax2, gp_Ax3, gp_Circ, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec  # noqa: E402
from OCP.GProp import GProp_GProps  # noqa: E402
from OCP.IFSelect import IFSelect_RetDone  # noqa: E402
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain  # noqa: E402
from OCP.StlAPI import StlAPI_Writer  # noqa: E402
from OCP.STEPControl import STEPControl_Reader  # noqa: E402
from OCP.collections import HArray1_gp_Pnt  # noqa: E402
from OCP.TopAbs import TopAbs_FACE, TopAbs_IN, TopAbs_REVERSED, TopAbs_SOLID, TopAbs_VERTEX  # noqa: E402
from OCP.BRep import BRep_Tool  # noqa: E402
from OCP.TopLoc import TopLoc_Location  # noqa: E402
from OCP.BRepTools import BRepTools  # noqa: E402
from OCP.TopExp import TopExp_Explorer  # noqa: E402
from OCP.TopoDS import TopoDS, TopoDS_Compound  # noqa: E402
from OCP.collections import List_TopoDS_Shape  # noqa: E402

# ---------------------------------------------------------------------------
# LUZY I PARAMETRY DO STROJENIA PO WYDRUKU PRÓBEK (mm)
# ---------------------------------------------------------------------------
LUZ_ZEBA = 0.2          # wrąb GT2 szerszy o tyle niż ząb paska (additional_tooth_width)
LUZ_ZEBA_GLEB = 0.0     # wrąb GT2 głębszy o tyle (additional_tooth_depth); 0 = profil nominalny
KOLNIERZ_NAD_ZEBAMI = 1.5  # o tyle kołnierz wystaje ponad wierzchołki zębów (5_zebatka_54)
GNIAZDO_607_SR = 19.15     # gniazdo łożyska 607 (Ø19): 0,15 luzu, jak w build_scaled_cad.py
GNIAZDO_607_GLEB = 6.06    # głębokość gniazda od czoła części (łożysko ma 6 mm)
LUZ_CZOPU = 0.2           # czop / tulejka w łożysku 607 (otwór 7 mm): Ø 7 - LUZ_CZOPU
PLASKI_WALU_D = 4.5       # wał NEMA 14 (Ø5) z płaskiem: wymiar „D” (od płaska do drugiej strony wału)
LUZ_PLASKA = LUZ_CZOPU    # płask w otworze 4_na_wal_silnika leży na PLASKI_WALU_D + LUZ_PLASKA (zadanie 6, OTWOR_D);
                          # domyślnie ten sam luz co czop łożyska, stroić osobno po probka_nema14
LOZYSKO_607_D, LOZYSKO_607_d, LOZYSKO_607_B = 19.0, 7.0, 6.0  # wymiary łożyska 607
TULEJKA_DL = 6.0          # długość tulejki = szerokość łożyska (decyzja 18.12)

# Siatka STL części zmienianych tutaj: odchyłka 0,02 mm (otwory łożysk w STL nie mogą być
# ciaśniejsze o więcej), kąt 0,5 rad. Slicery (Prusa, Orca, Bambu) czytają też STEP wprost.
STL_TOL, STL_KAT = 0.02, 0.5

# ---------------------------------------------------------------------------
# GT2, skok 2 mm. Zębów nie skalujemy: liczba zębów i profil są nominalne.
# ---------------------------------------------------------------------------
GT2_SKOK = 2.0
GT2_PLD = 0.254          # odległość linii podziałowej paska od wierzchołka zęba koła
GT2_ZAB_SZER = 1.494     # szerokość wrębu (ząb paska) na średnicy zewnętrznej
GT2_ZAB_GLEB = 0.764     # głębokość wrębu
# Połowa wrębu GT2 2 mm (x w poprzek, y w głąb koła), punkty jak w powszechnie
# używanym „Parametric Pulley” (droftarts); druga połowa to odbicie lustrzane.
GT2_POLOWA = [(0.747183, 0.0), (0.647876, 0.037218), (0.598311, 0.130528),
              (0.578556, 0.238423), (0.547158, 0.343077), (0.504649, 0.443762),
              (0.451556, 0.53975), (0.358229, 0.636924), (0.2484, 0.707276),
              (0.127259, 0.750044), (0.0, 0.76447)]

# Koła z zadania 1: nazwa -> (liczba zębów, średnica wieńca bez zębów w oryginale)
KOLA_GT2 = {
    '1_zebatka_108': (108, 79.0),
    '2_zebatka_108': (108, 79.0),
    '3_zebatka_54': (54, 38.0),
    '5_zebatka_54': (54, 38.0),
}
# Kołnierze do podniesienia: nazwa -> (średnica kołnierza w oryginale, liczba zębów koła).
# W 5_zebatka_54 wystawały tylko 0,8 mm ponad zęby. Sprawdzone w złożeniu: do r 20 mm
# nic nie ma (najbliżej 4_przedramie_silnik).
KOLNIERZE = {
    '5_zebatka_54': (42.0, 54),
}

# Nowe części (nie ma ich w build_scaled_cad.py): nazwa -> (plik FCStd w 3d_models, bryła).
# Skalowane 27/32 tutaj, nie wchodzą do złożenia (brak położenia w oryginale).
NOWE = {
    '3_kolo_posrednie_54_27': ('zebatki/zebatka_64_32.FCStd', 'Body001'),
    'tulejka_lozyska_607': ('2_os/slupek_lozysko.FCStd', 'Body'),
}
# Koło pośrednie: (liczba zębów GT2, średnica dna wrębów w oryginale) dla 64 -> 54 i 32 -> 27
KOLO_POSREDNIE = [(54, 38.0), (27, 18.0)]
KOLNIERZ_GORNY_54 = 1.0  # grubość górnego kołnierza wieńca 54 (w oryginale go nie było)

# Zadanie 3. Części z gniazdami 607 do sprawdzenia (koło pośrednie ma je robione w zadaniu 2).
GNIAZDA_607 = ['1_zebatka_108', '2_zebatka_108', '3_zebatka_54', '5_zebatka_54']
# Czopy pod wewnętrzny pierścień łożyska: część -> średnica czopa w oryginale (pod 608, otwór 8 mm).
# Sprawdzone w złożeniu (współosiowe z gniazdem): oś 1, oś 2 (lewa strona), koło pośrednie osi 3.
# Tulejka (slupek_lozysko) z śrubą idzie tam, gdzie jest tylko opora z otworem: oś 2 (prawa), 3, 5, koło pośrednie.
CZOPY = {
    '1_podstawa_duza': 8.0,       # w 1_zebatka_108
    # '2_stojak_lewy' (8,2, w 2_zebatka_108): czop zastąpiony stalowym kołkiem Ø7, patrz KOLEK_STALOWY (zadanie 6)
    '3_ramie_klapa': 8.1,         # w 3_kolo_posrednie_54_27
    'tulejka_lozyska_607': 8.1,   # tulejka na śrubę
}

# Zadanie 4. Bieżnie kulkowe ("lazy susan"): kulki 4 mm zamiast 5 mm.
# U Pasia: jedna część ma rowek (torus R 2,7 + daszek 35° na dnie), druga kieszenie (kule R 2,7) w kołnierzykach,
# które trzymają kulki w równych odstępach. Luz 0,2 mm (2,7 = 5/2 + 0,2). Zostaje: kształt, luz, okrąg i liczba kulek.
KULKA_D = 4.0
LUZ_KULKI = 0.2            # promień rowka i kieszeni = KULKA_D / 2 + LUZ_KULKI
BIEZNIA_R_ORYG = 2.7       # promień rowka i kieszeni w oryginale (kulki 5 mm)
DACH_KAT = 35.0            # półkąt daszka na dnie rowka (stożek), z oryginału
# Kołnierzyk wokół kieszeni (oryginał, mm): szerokość promieniowa, wysokość ponad czoło,
# pół-długość na wewnętrznym brzegu (boki są promieniowe). Zmierzone w plikach FCStd.
KOLNIERZYK = (2.0, 1.5, 3.0)
ROWKI = ['1_gora_podstawy_nie_obrotowa', '1_zebatka_108', '3_zebatka_54', '3_lokiec_lacznik',
         '4_przejscie_przedramie', '4_na_wal_silnika']
# Części z kieszeniami -> (plik FCStd, bryła, czy ma kołnierzyki). Migawki w pogladowe_zlozenie.FCStd
# (z nich robi build) mają tylko pierwszą kieszeń wzoru; pełny wzór (położenia kieszeni) bierzemy z plików FCStd.
KIESZENIE = {
    '1_gora_obrotowa': ('1_os_podstawa/gora_obrotowa.FCStd', 'Body', True),
    '1_gora_podstawy_nie_obrotowa': ('1_os_podstawa/gora_podstawy_nie_obrotowa.FCStd', 'Body', True),
    '3_lokiec_lacznik': ('3_os_ramie/lokiec_3_os.FCStd', 'Body001', True),
    '4_przejscie_lokiec': ('4_os_przedramie/lokiec_przejscie_2_ramie.FCStd', 'Body', False),
    '4_przejscie_przedramie': ('4_os_przedramie/lokiec_przejscie_2_ramie.FCStd', 'Body002', True),
    '4_przedramie_silnik': ('4_os_przedramie/przedramie.FCStd', 'Body', False),
    '4_przedramie_klapa': ('4_os_przedramie/przedramie.FCStd', 'Body001', False),
}
# Kieszenie zasypane: klapa zamyka się z boku, więc 5 kulek nie dało się włożyć. Zostaje 11 kulek w 4_przedramie_silnik
# na łuku 225 stopni, oś 4 jest na nich podparta przy każdym obrocie (RAMIE.md rozdz. 2).
KIESZENIE_BEZ_KULEK = ['4_przedramie_klapa']

# Zadanie 5. Śruby. U Pasia (nazwy operacji w FCStd + łańcuchy otworów w złożeniu): M5 z nakrętką w kanale napinacza,
# M4 / M3 / M2 na wkładkach. Po skalowaniu: M5 -> M4, M4 -> M3, M3 -> M2,5, M2 zostaje M2 (mniejszych się nie stosuje).
# Otworów pod wkładki nie zmieniamy, z jednym wyjątkiem (decyzja N6): oryg. Ø3,0 pod wkładkę M2 po skalowaniu ma
# Ø2,53 i nie pasuje do żadnej wkładki, więc powiększamy go do Ø3,2. Poza tym poprawiamy tylko to, w co nowa śruba,
# nakrętka albo łeb się nie mieści.
LUZ_NAKRETKI = 0.2          # szerokość kanału = rozmiar nakrętki pod klucz + luz (u Pasia M5: 8,0 -> kanał 8,2)
NAKRETKA_M4_S = 7.0         # nakrętka M4 (ISO 4032), rozmiar pod klucz
KANAL_NAKRETKI_ORYG = 8.2   # szerokość kanału w oryginale
KANALY_NAKRETEK = ['1_podstawa_silnik_dol', '2_laczenie_stojakow', '3_ramie_glowne', '4_przedramie_silnik']
LUZ_LBA = 0.2               # gniazdo łba = średnica łba + 2·luz
LEB_M2 = 3.8                # łeb M2 (ISO 4762 / DIN 912)
LEB_M2_WYS = 2.0            # jego wysokość
PRZELOT_M2 = 2.4            # otwór przelotowy M2 (średni wg ISO 273)
# Połączenia M2 (oryg.: gniazdo łba, przelot) w częściach: po skalowaniu łeb i trzpień M2 by nie weszły.
M2_LACZENIA = {
    '3_ramie_glowne': (4.4, 2.6),
    '3_lokiec_silnik': (4.4, 2.6),
    '4_przedramie_klapa': (4.2, 2.4),
}
# N6: otwory pod wkładki M2 (oryg. Ø3,0 -> po skalowaniu Ø2,53) -> Ø3,2; liczba otworów w części (kontrola).
# Chwytak (6_*) ma takie same otwory, ale zostaje do fazy 2. W 3_lokiec_lacznik i 4_przedramie_silnik ścianka obok
# otworu spada do ~0,5 mm (otwór 2 mm od krawędzi): sprawdza to otwór przy krawędzi na probka_wkladki.
WKLADKA_M2_ORYG = 3.0
WKLADKA_M2_OTWOR = 3.2
WKLADKI_M2 = {'3_lokiec_lacznik': 2, '3_ramie_klapa': 4, '4_przedramie_silnik': 4}

# Zadanie 6. Wzmocnienia po MES (RAMIE.md rozdz. 5).
# 4_przedramie_klapa: występ łożyska J5 (Ø8,44) wystaje 9,3 mm z płyty 2,5 mm, a pasek osi 5 ciągnie go wzdłuż
# przedramienia, więc płyta wokół występu się zgina. Nakładka od środka (we wnęce klapy nic nie ma: koło
# 5_zebatka_54 zaczyna się 7 mm dalej, pasek biegnie w jego wieńcu; na zewnątrz obraca się dłoń): płyta grubsza
# o KLAPA_NAKLADKA na |y| <= KLAPA_NAKLADKA_R (do ścianek bocznych), w kopule półkole o tym promieniu wokół osi J5
# (kopuła to przekrój klapy obrócony wokół tej osi), dół z fazką 45° od KLAPA_NAKLADKA_DOL. Zasypuje też szczelinę
# 0,8 mm między górnym żeberkiem występu a płytą (tam było maksimum naprężenia). Na nakładce wokół nasady występu
# kołnierz stożkowy 45° (KLAPA_KOLNIERZ): bez niego maksimum przechodzi do ostrego narożnika występ/nakładka
# (zapas 2,8 zamiast ≥ 3). Kołnierz kończy się przed dnem otworu wkładki w występie (0,5 mm).
KLAPA_NAKLADKA = 2.6        # mm (płyta 2,5 -> 5,1)
KLAPA_NAKLADKA_R = 12.0     # mm; ścianka boczna (łuk, zewnątrz wklęsły) leży przy płycie na |y| 9,9-12,7,
                            # na wierzchu nakładki na |y| 10,8-14,0: brzeg nakładki wchodzi w nią na całej grubości
KLAPA_NAKLADKA_DOL = 136.5  # z dolnej krawędzi nakładki (oś J5: z = 154,9; śruby M2: z = 134,7, |y| = 18,6)
KLAPA_KOLNIERZ = 2.0        # mm, wysokość = szerokość fazki 45° wokół występu Ø8,44 na nakładce
# 2_stojak_lewy (RAMIE.md D2, wariant b): drukowany czop łożyska J2 (Ø6,8 z warstwami w poprzek osi) miał zapas
# tylko 1,4 nawet z zaokrągleniem R0,3 u nasady. Zamiast niego stalowy kołek Ø7 h9 (srebrzanka), wciśnięty albo
# wklejony w otwór nieprzelotowy. Czop jest usuwany do opory (opora Ø8,44 × 0,85 zostaje, na niej opiera się
# pierścień wewnętrzny łożyska), otwór idzie od opory w głąb stojaka. Za dnem zostaje 5,7 mm do tylnej ściany.
# część -> (Ø czopa w oryginale, Ø otworu, głębokość otworu od opory)
KOLEK_STALOWY = {'2_stojak_lewy': (8.2, 7.0, 12.0)}
# To samo na osi 1 i pod kołem pośrednim osi 3 (RAMIE.md D24): czop z PLA miał w nasadzie zapas 0,9-1,4. Tu opora stoi
# na cienkim lejku, więc pod nią dochodzi grubsza nasada. Kończy się KOLEK_NASADA_NIZEJ pod oporą, żeby łożysko
# dotykało tylko opory Ø8,44 (pierścień wewnętrzny).
# Otwory są na wylot: przy nieprzelotowym w klapie róg na dnie miał w MES zapas 2,6, na wylot jest ponad 5.
KOLEK_W_NASADZIE = {'1_podstawa_duza': 11.0, '3_ramie_klapa': 23.0}     # mm kołka w części, od opory łożyska
KOLEK_D, KOLEK_WYSTAJE = 7.0, 6.0       # mm: pręt h9 i otwór na wcisk albo klej; wystaje na szerokość łożyska
KOLEK_NASADA_D, KOLEK_NASADA_NIZEJ = 16.0, 0.5
# 4_na_wal_silnika: otwór na wał silnika osi 4 (Ø5,05, nieprzelotowy, 13,55 mm od czoła piasty) kończył się 21,3 mm
# od kołnierza NEMA 14, a wał ma 24 mm (kolizja w cad/zlozenie_z_zakupami.step). Pogłębienie o 3,7 mm: dno 25,0 mm
# od kołnierza = wał 24 + ok. 1 mm luzu. Ścianka bez zmian (piasta Ø12,66: 3,8 mm wokół otworu), za dnem zostaje
# 27,5 mm pełnej piasty i tarczy, więc przelotowy nie jest potrzebny.
# część -> (Ø otworu, o ile pogłębić)
POGLEBIENIE_OTWORU = {'4_na_wal_silnika': (5.05, 3.7)}
# 4_na_wal_silnika: otwór Ø5,05 był gładkim walcem, więc moment osi 4 przenosiło tylko tarcie wału o plastik.
# Teraz otwór D pod wał NEMA 14 z płaskiem: Ø5,05 z płaskiem na wymiarze PLASKI_WALU_D + LUZ_PLASKA (4,5 + 0,2).
# Płask zaczyna się w głębi: od wejścia (7,75 mm od kołnierza) do POCZATEK_PLASKA_OD_KOLNIERZA otwór jest okrągły,
# dalej do dna płask. Wał 24 mm z typowym płaskiem 15 mm ma płask od ok. 9 mm od kołnierza, więc wchodzi do końca
# (płask w otworze 25,0 - 11,0 = 14 mm, wał potrzebuje płaska >= 13 mm). Płask dokłada materiału w otworze, ścianki
# nie zmniejsza; skrypt sprawdza przekrojami co 1 mm wzdłuż otworu, czy ścianka piasty zostaje >= SCIANKA_PIASTY_MIN.
# część -> Ø otworu (okrągła część profilu D)
OTWOR_D = {'4_na_wal_silnika': 5.05}
DNO_OTWORU_OD_KOLNIERZA = 25.0       # dno otworu po pogłębieniu (POGLEBIENIE_OTWORU, RAMIE.md D6)
POCZATEK_PLASKA_OD_KOLNIERZA = 11.0  # od tego miejsca do dna otwór ma płask
SCIANKA_PIASTY_MIN = 3.0

# Zadanie 7. Rozstawy osi pod paski zamknięte (mm). Pasek ma być o ok. 0,5-0,7 dłuższy niż droga wokół kół, resztę
# wybiera napinacz (rolka Ø9). Osie J1-J6 stoją, przesuwają się silniki osi 1 i 5 oraz koło pośrednie i silnik osi 3.
# O ile przesunąć, skrypt liczy sam: rozstaw zmierzony w częściach minus nowy. Rozstawy od Kacpra (27.12.2026).
ROZSTAW_OS1 = 139.6         # koła 16 i 108, pasek 410: silnik w stronę osi J1
ROZSTAW_OS3_ST2 = 132.9     # koła 27 i 54, pasek 348: koło pośrednie w stronę barku; silnik jedzie razem z nim, więc
                            # stopień 1 (16 i 54, pasek 260) zostaje jak w oryginale
ROZSTAW_OS5 = 138.2         # koła 16 i 54, pasek 348: silnik w stronę łokcia
SCIANKA_MIN = 1.2           # najcieńsza ścianka: 3 obrysy po 0,4
SCIANKA_SRUBY_BARKU = 2.0   # między wnęką silnika osi 3 a śrubą M3 do 2_zebatka_108 (warunek z karty zadania)
LEB_M3 = 5.5                # łeb M3 (ISO 4762)
LUZ_KANALU_LBA = 0.35       # kanał na łeb śruby silnika: promień większy od łba o tyle
# Gdzie części mają stały przekrój, czyli gdzie wolno je skrócić albo dosztukować (s = odległość od osi J1, J2 albo J3
# wzdłuż członu, t = w poprzek). Skrypt sprawdza, czy przekrój po obu stronach cięcia jest ten sam.
# Części podstawy: pasy (t od, t do, s cięcia); wszystko dalej przysuwa się do osi J1.
CIECIA_OS1 = {
    # Po bokach cięcie między uchem śruby M3 a słupkiem wkładek, w środku za szczelinami napinacza: szczeliny stoją.
    '1_podstawa_silnik_dol': [(-60.0, -33.2, 96.0), (-33.2, 33.2, 107.0), (33.2, 60.0, 96.0)],
    '1_gora_podstawy_nakladka': [(-60.0, 60.0, 88.0)],
}
CZESC_SILNIKA_OS1 = '1_gora_podstawy_silnik'   # bez zmian, w złożeniu jedzie z silnikiem
# Części członów: (największe |t|, zakres w poprzek płyty (x złożenia od osi), s początku, s końca przesuwanego odcinka).
# Śruby M2 łączące połówki leżą poza tym zakresem i zostają.
RDZEN_OS3 = {'3_ramie_glowne': (25.5, (-1.0, 40.0), 43.03, 186.0),     # silnik, szczeliny stopnia 1, opora koła pośr.
             '3_ramie_klapa': (25.5, (-40.0, 1.0), 100.0, 186.0)}      # czop koła pośredniego
RDZEN_OS5 = {'4_przedramie_silnik': (30.0, (-30.0, 0.0), 43.03, 125.0)}   # silnik i szczeliny napinacza

# Zadanie 8. Otwory pod kupowane wkładki, głębsze gniazda łbów, grubsze ścianki (decyzje Kacpra z 28.12.2026).
WKLADKA_M25_OTWOR = 4.0     # mm, otwór pod wkładkę M2,5 (Ø zewn. 4,6, długość 4,0)
WKLADKA_M25_SCIANKA = 1.6   # mm, ścianka wokół tego otworu (wyjątek: 5_zebatka_54, ZEBATKA54_SCIANKA)
# wyjątki: część -> (liczba otworów, przyjęta najmniejsza ścianka, co blokuje). Inna cienka ścianka zatrzymuje skrypt.
WKLADKA_M25_WYJATKI = {'4_przejscie_lokiec': (1, 1.37, 'czoło pod 4_przejscie_nakladka')}
# część -> (Ø otworu w oryginale, liczba otworów nieprzelotowych). Przelotów o tej samej średnicy skrypt nie rusza.
WKLADKI_M25 = {'4_na_wal_silnika': (4.0, 4), '4_przejscie_lokiec': (4.0, 4), '2_stojak_prawy_silnik': (4.4, 1),
               '3_lokiec_silnik': (4.0, 1), '3_ramie_glowne': (4.0, 1), '4_przedramie_silnik': (4.0, 1),
               '4_przedramie_klapa': (4.0, 1)}
# 5_zebatka_54: 4 otwory wkładek w uszach zbliżone wzdłuż osi koła, uszy pogrubione tylko do środka. Na zewnątrz nie ma
# miejsca: łuk 4_przedramie_silnik i 4_przedramie_klapa jest 0,59 obok koła. Pogrubienie do środka mija łuk
# 4_przedramie_silnik między uszami (promień 21,09) i kończy się na promieniu ZEBATKA54_LUK_R.
ZEBATKA54_ROZSTAW = 12.56   # mm, rozstaw otworów wzdłuż osi koła (był 13,92); ten sam ma mieć 6_trzymacz_serwa
ZEBATKA54_SCIANKA = 1.0     # mm, ścianka otworu z obu stron (wzdłuż osi koła)
ZEBATKA54_LUK_R = 21.6      # mm, od osi J5: bliżej osi uszy nie są pogrubione
PAS_OS5_POL = 2.95          # mm, pół szerokości środkowego pasa 4_przedramie_silnik tam, gdzie przy j5 od ok. 57 do 88 stopni
                            # wchodzą między ucha (było 4,22; wewnętrzna strona ucha jest teraz na 3,28)
PAS_OS5_R = 21.3            # mm, od osi J5: bliżej pas zostaje cały (grubsze ucha zaczynają się na ZEBATKA54_LUK_R)
ZEBATKA54_PASEK_MIN = 6.3   # mm, szczelina między uszami: ma przejść płaski pasek 6 mm
# Wkładki M3: otwory są Ø4,72 i Ø4,56. Gdy próbka 8 pokaże, że trzeba ciaśniej, wpisać 4.4 (None = bez zmian).
WKLADKA_M3_OTWOR = None
WKLADKI_M3_ORYG = (5.6, 5.4)    # Ø otworów w oryginale
WKLADKI_M3 = {'1_podstawa_duza': 5, '1_podstawa_silnik_dol': 6, '1_zebatka_108': 4, '2_laczenie_stojakow': 3,
              '2_zebatka_108': 4, '3_ramie_glowne': 2, '3_ramie_klapa': 2, '3_zebatka_54': 4, '4_przejscie_lokiec': 2}
# Wkładki M2 (otwór WKLADKA_M2_OTWOR zostaje): nadlewy współosiowe z otworem
WKLADKA_M2_SCIANKA = 1.3    # mm
LACZNIK_KOLNIERZ_Z = 30.97 + 0.30   # mm, w 3_lokiec_lacznik: wierzch kołnierza 3_zebatka_54 (zmierzony w złożeniu) + luz.
                            # Niżej nadlew nie wystaje do środka, więc na ostatnich 0,9 mm otworu ścianka zostaje 0,51
PRZEDRAMIE_M2_GORA = 91.00   # mm, wierzch górnych nadlewów 4_przedramie_silnik (z w układzie pliku): wyżej bok ucha
                            # 5_zebatka_54 przy j5 = -88 miałby mniej niż 0,3 luzu
PRZEDRAMIE_M2_SCIANKA_KULKI = 0.50  # mm, przyjęta ścianka od 2 dolnych otworów do kieszeni kulek bieżni (nie ma miejsca)
LACZNIK_M2_SCIANKA_DNO = 0.50       # mm, przyjęta ścianka w 3_lokiec_lacznik poniżej LACZNIK_KOLNIERZ_Z
PRZEDRAMIE_M2_SCIANKA_GORA = 1.13   # mm, tyle najmniej zostaje przez to nad otworem (w górę), dalej WKLADKA_M2_SCIANKA
GNIAZDO_M2_SCIANKA = 1.2    # mm, wokół gniazd łbów M2x16 (było 0,01 w 3_lokiec_silnik i 0,45 w 3_ramie_glowne)
PRZEKROJE_CO = 0.2          # mm, co tyle wzdłuż osi otworu skrypt mierzy ściankę
ZAPAS_SCIANKI = 0.02        # mm, o tyle nadlewy są grubsze od wymaganej ścianki
# Gniazda łbów: o ile głębsze (mm)
LEB_M25 = 4.5               # łeb M2,5 (ISO 4762), wysokość 2,5
GNIAZDA_OS4_GLEB = 1.5      # 4 śruby 4_przedramie_silnik -> 4_na_wal_silnika: M2,5x12 zamiast x14
GNIAZDA_OS4_POD_LBEM = 2.0  # tyle materiału ma zostać pod łbem
GNIAZDO_TULEJKI_ORYG, GNIAZDO_TULEJKI_GLEBIEJ = 5.8, 0.2    # tulejka_lozyska_607: łeb 2,5 dotykał zębatki
GNIAZDA_M2X16_GLEBIEJ = 1.3   # M2x16 wchodziła we wkładkę tylko 1,5-1,7
GNIAZDA_M2X16 = {'3_ramie_glowne': 4, '3_lokiec_silnik': 2}
GNIAZDO_607_GLEBIEJ = {'1_zebatka_108': 0.6}    # ponad GNIAZDO_607_GLEB: pokrywa osi 1 domykała się z oporem ok. 0,2
# 4_przedramie_silnik: ostry narożnik występu łożyska J5 i jego żeberek ze ścianką (maksimum naprężeń w MES)
# Zaokrąglone są: nasada występu i żeberek oraz karb, w którym górne żeberko wbiega pod kopułę (krawędź ścianka/kopuła).
NAROZNIK_J5_R = 2.0         # mm (R1: zapas 3,1, malejący z siatką)
NAROZNIK_J5_WYGASZENIE = 0.2    # mm, do tylu maleje promień wzdłuż krawędzi ścianka/kopuła, od żeberka do boku części
# Zaokrąglenie rogów dna szczelin na ucha 5_zebatka_54 w 4_przedramie_silnik: (przy ściance x = 9,87, przy środkowym
# pasie x = +-2,95), mm. None = bez zmian. Wariant do decyzji: (1.2, 0.65) to największe promienie, przy których ucho
# ma jeszcze luz 0,30 (najciaśniej przy j5 = -88).
SZCZELINY_OS5_R = (1.2, 0.65)
# Zaokrąglenia i luzy z 29.12.2026 (dokładany materiał, chyba że napisano inaczej)
SLUPEK_607_D = 12.7         # mm, 3_lokiec_silnik: słupek pod łożysko 607 osi 3 (był Ø8,44 na całej wysokości)
SLUPEK_607_SZYJKA = 0.5 * base.SCALE   # 0,42 mm: na tylu pod łożyskiem słupek zostaje Ø8,44 i dotyka tylko pierścienia
                            # wewnętrznego (równo z wierzchem żebra)
SKOS_SLUPKA_J2 = 0.6        # mm, 2_stojak_prawy_silnik: skos 45° u nasady słupka tulejki J2 (RAMIE.md D25). Przy 0,7 do
                            # blaszki łożyska 607, która się obraca, zostaje 0,34, przy 0,6 zostaje 0,41 (ma być min. 0,4)
SKOS_SLUPKA_J2_LUZ = 0.4    # mm, najmniejszy luz skosu do obracającej się części łożyska
LOZYSKO_607_STALE_D = 9.1   # mm, do tej średnicy czoło 607ZZ na pewno się nie obraca (NSK, da max; SKF podaje 11,0)
ZEBRO_LOKCIA_R = (3.0, 15.0)    # mm, końce żebra tego słupka: przy łuku ścianki i na płaskiej podłodze
ZEBRO_LOKCIA_SZER = 10.0    # mm, szerokość tego żebra (była 4,22); szersze wystawałoby obok słupka Ø12,7
ZEBRO_LOKCIA_BOK_R = 1.2    # mm, boczne krawędzie żebra przy podłodze
ZEBERKO_J5_R = 1.0          # mm, żeberka przy osi J5 / występ Ø8,44 (4_przedramie_silnik i 4_przedramie_klapa)
KLAPA_J5_R = 3.5            # mm, nasada występu J5 w 4_przedramie_klapa: zakrywa kołnierz 45° i końce żeber
STOPIEN_OS4_R = 1.2         # mm, 4_przedramie_silnik: stopień i podłoga przy bocznych ściankach, obok łbów śrub osi 4
LBY_OS4_PODCIECIE = 0.35    # mm (wycięte), spód 4_przedramie_silnik nad łbami M2,5 w 4_przejscie_przedramie (luz był 0,03)
LBY_OS4_R = 25.6            # mm, od osi J4: podcięcie na zewnątrz od tego promienia (łby sięgają od 25,95)
ROG_RAMIENIA_R = 1.0        # mm, 3_ramie_glowne: szczelina między nadlewem śruby łokcia a łukiem ścianki, u góry

# Zadanie 9. Uszy do przykręcenia ramienia do płyty bazy (tools/plyta_bazy.py): 6 śrub M4 na wylot.
USZY_R = 96.0               # mm, 1_podstawa_duza: 4 uszy na okręgu tego promienia
USZY_KATY = (45.0, 135.0, 225.0, 315.0)    # stopnie, pod 45° uszy mieszczą się w obrysie 168,75 x 168,75
UCHO_GRUB = 8.0             # mm (6: w MES przy krawędzi podkładki naprężenie większe o ok. 1/3)
UCHO_OTWOR = 4.5            # mm, przelot śruby M4
UCHO_PODKLADKA = 12.0       # mm, podkładka powiększona M4 (DIN 9021)
UCHO_POL_SZER = 8.5         # mm, pół szerokości ucha i promień jego końca
UCHO_BOK_R = 6.0            # mm, łuki w narożnikach ucho / ścianka (w widoku z góry)
UCHO_GORA_R = 5.0           # mm, zaokrąglenie między wierzchem ucha a ścianką; podkładka zaczyna się 0,6 za nim
# 1_podstawa_silnik_dol: 2 uszy po bokach, równo z tylną ścianką. Otwór tak samo daleko od ścianki jak w podstawie.
ZAKLADKA_GRUBIEJ = 2.0      # mm, zakładki M3 do 1_podstawa_duza (było 2,45): w MES przy ściance zapas 1,9 z paskiem osi 1
ZAKLADKA_GNIAZDO = 6.2      # mm, gniazdo na łeb M3 w pogrubieniu: pod łbem bez zmian, dalej M3x6

# ---------------------------------------------------------------------------
# UCHWYT BARKU W ZŁOŻENIACH (nie zmienia części w cad/step ani cad/stl; używa tego też zlozenie_zakupy.py)
# ---------------------------------------------------------------------------
# 'nowy'  = przyjęte części z cad/propozycja_uchwyt_barku (RAMIE.md D18: uchwyt NEMA 17 i płyta z 4 wkładkami),
# 'stary' = 2_trzymacz_silnika i 1_gora_obrotowa z cad/step.
# Po zmianie uruchomić po kolei: build_scaled_cad.py, fix_print.py, zlozenie_zakupy.py.
UCHWYT_BARKU = 'nowy'
PROPOZYCJA = {   # część w złożeniu -> plik w cad/propozycja_uchwyt_barku
    '1_gora_obrotowa': '1_gora_obrotowa_4_wkladki_propozycja',
    '2_trzymacz_silnika': '2_trzymacz_silnika_NEMA17_propozycja',
}
# Otwory płyty pod uchwyt (x; y od środka płyty, mm, README propozycji). Służą tylko do wybrania 4 z 8 otworów
# Ø4,72, dokładne położenie skrypt mierzy w pliku.
OTWORY_POD_UCHWYT = [(-17.0, -31.2), (-17.0, 31.2), (25.7, -31.2), (25.7, 31.2)]
PLYTA_OTWOR_D, UCHWYT_OTWOR_D, UCHWYT_CZOP_D = 4.72, 3.88, 25.4  # Ø: wkładka w płycie, śruba i czop w uchwycie (STEP)
UCHWYT_OTWORY_TOL = 0.05                 # mm: największa odchyłka otworów uchwytu i płyty
UCHWYT_OS_POD_J2 = (102.2, 0.1)          # mm, tolerancja: oś otworu na czop pod osią J2 (RAMIE.md D5)
UCHWYT_KOLNIERZ_OD_PASKA = (9.5, 0.1)    # mm, tolerancja: ścianka pod kołnierz silnika od środka paska

# Strażnik: objętości (mm3) części prosto z build_scaled_cad.py.
RAW_VOLUME = {
    '1_gora_obrotowa': 112272.39, '1_gora_podstawy_nakladka': 7746.53,
    '1_gora_podstawy_nie_obrotowa': 98100.51, '1_gora_podstawy_silnik': 14306.60,
    '1_podstawa_duza': 82191.32, '1_podstawa_silnik_dol': 37848.02,
    '1_zebatka_108': 62783.86, '2_laczenie_stojakow': 15745.14,
    '2_stojak_lewy': 204445.11, '2_stojak_prawy_silnik': 162687.14,
    '2_trzymacz_silnika': 10414.87, '2_zebatka_108': 317167.71,
    '3_lokiec_lacznik': 42296.90, '3_lokiec_silnik': 45356.52,
    '3_ramie_glowne': 103823.04, '3_ramie_klapa': 107432.20,
    '3_zebatka_54': 73322.01, '4_na_wal_silnika': 10607.41,
    '4_przedramie_klapa': 25669.06, '4_przedramie_silnik': 48000.24,
    '4_przejscie_lokiec': 46758.88, '4_przejscie_nakladka': 15811.68,
    '4_przejscie_przedramie': 9521.60, '5_zebatka_54': 15762.13,
    '6_chwytak_nakladka': 9479.23, '6_chwytak_sciana': 14080.21,
    '6_palec_bierny': 10549.84, '6_palec_serwo': 10519.64,
    '6_trzymacz_serwa': 9427.46,
}

PKG = None


# ---------------------------------------------------------------------------
# Narzędzia
# ---------------------------------------------------------------------------
def read_step(path):
    """Wczytuje bryłę z pliku STEP."""
    r = STEPControl_Reader()
    if r.ReadFile(path) != IFSelect_RetDone:
        sys.exit(f'Nie mogę wczytać {path}')
    r.TransferRoots()
    return r.OneShape()


def volume(shape):
    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, g)
    return g.Mass()


def bbox(shape):
    b = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, b, False, False)
    a, c = b.CornerMin(), b.CornerMax()
    return c.X() - a.X(), c.Y() - a.Y(), c.Z() - a.Z()


def solids(shape):
    out, ex = [], TopExp_Explorer(shape, TopAbs_SOLID)
    while ex.More():
        out.append(ex.Current())
        ex.Next()
    return out


def clean(shape):
    """Scala ściany leżące na tej samej powierzchni i zwraca jedną bryłę."""
    u = ShapeUpgrade_UnifySameDomain(shape, True, True, False)
    u.Build()
    s = [x for x in solids(u.Shape()) if abs(volume(x)) > 1e-3]   # bez zdegenerowanych (V = 0) resztek
    if len(s) != 1:
        raise RuntimeError(f'po operacji jest {len(s)} brył zamiast 1')
    return TopoDS.Solid(s[0])


def one_solid(shape):
    """Jedyna bryła wyniku operacji, bez scalania ścian (scalanie między operacjami psuło kolejne odejmowania)."""
    s = [x for x in solids(shape) if abs(volume(x)) > 1e-3]
    if len(s) != 1:
        raise RuntimeError(f'po operacji jest {len(s)} brył zamiast 1')
    return TopoDS.Solid(s[0])


def clean_face(shape):
    """Jedna płaska ściana z wyniku operacji 2D."""
    u = ShapeUpgrade_UnifySameDomain(shape, True, True, False)
    u.Build()
    ex, faces = TopExp_Explorer(u.Shape(), TopAbs_FACE), []
    while ex.More():
        faces.append(TopoDS.Face(ex.Current()))
        ex.Next()
    if len(faces) != 1:
        raise RuntimeError(f'kontur ma {len(faces)} ścian zamiast 1')
    return faces[0]


def cut(shape, tools, fuzzy=0.0):
    """Odejmuje od bryły listę narzędzi naraz (fuzzy: tolerancja sklejania bliskich powierzchni, mm)."""
    a, t = List_TopoDS_Shape(), List_TopoDS_Shape()
    a.Append(shape)
    for x in tools:
        t.Append(x)
    op = BRepAlgoAPI_Cut()
    op.SetArguments(a)
    op.SetTools(t)
    if fuzzy:
        op.SetFuzzyValue(fuzzy)
    op.Build()
    if not op.IsDone():
        raise RuntimeError('odejmowanie nie powiodło się')
    return op.Shape()


def fuse(shape, other):
    op = BRepAlgoAPI_Fuse(shape, other)
    if not op.IsDone():
        raise RuntimeError('sumowanie nie powiodło się')
    return op.Shape()


def ring(r_in, r_out, z0, z1):
    """Pierścień o osi Z."""
    ax = gp_Ax2(gp_Pnt(0, 0, z0), gp_Dir(0, 0, 1))
    outer = BRepPrimAPI_MakeCylinder(ax, r_out, z1 - z0).Shape()
    inner = BRepPrimAPI_MakeCylinder(ax, r_in, z1 - z0).Shape()
    return BRepAlgoAPI_Cut(outer, inner).Shape()


def rotated_z(shape, deg):
    t = gp_Trsf()
    t.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.radians(deg))
    return BRepBuilderAPI_Transform(shape, t, True).Shape()


def is_hole(face):
    """Czy ściana walcowa jest otworem (normalna materiału patrzy w stronę osi)?

    Sama orientacja ściany nie wystarcza: w bryłach z FreeCAD-a bywa odwrócona razem z powierzchnią.
    """
    s = BRepAdaptor_Surface(face)
    u = (s.FirstUParameter() + s.LastUParameter()) / 2
    v = (s.FirstVParameter() + s.LastVParameter()) / 2
    p, n = gp_Pnt(), gp_Vec()
    BRepGProp_Face(face).Normal(u, v, p, n)
    ax = s.Cylinder().Axis()
    o, d = ax.Location(), ax.Direction()
    w = gp_Vec(o, p)
    radial = w - gp_Vec(d) * w.Dot(gp_Vec(d))
    return n.Dot(radial) < 0


def outer_cylinders(shape, d, tol=0.02):
    """Zewnętrzne powierzchnie walcowe o osi Z przez (0,0) i średnicy d: lista (zmin, zmax)."""
    out, ex = [], TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        f = TopoDS.Face(ex.Current())
        s = BRepAdaptor_Surface(f)
        if s.GetType() == GeomAbs_Cylinder and not is_hole(f):
            c = s.Cylinder()
            ax, p = c.Axis().Direction(), c.Axis().Location()
            if (abs(2 * c.Radius() - d) < tol and abs(abs(ax.Z()) - 1) < 1e-6
                    and math.hypot(p.X(), p.Y()) < 1e-3):
                b = Bnd_Box()
                BRepBndLib.AddOptimal_s(f, b, False, False)
                out.append((b.CornerMin().Z(), b.CornerMax().Z()))
        ex.Next()
    return out


# ---------------------------------------------------------------------------
# Zadanie 1: zęby GT2
# ---------------------------------------------------------------------------
def gt2_dims(z):
    """Średnice koła GT2: podziałowa, zewnętrzna, dna wrębu oraz odległość d rogów wrębu od osi."""
    dp = z * GT2_SKOK / math.pi
    do = dp - 2 * GT2_PLD
    w = GT2_ZAB_SZER + LUZ_ZEBA
    d = math.sqrt((do / 2) ** 2 - (w / 2) ** 2)  # rogi wrębu leżą na średnicy zewnętrznej
    df = 2 * (d - GT2_ZAB_GLEB - LUZ_ZEBA_GLEB)
    return dp, do, df, d


def gt2_gap_face(z, zb):
    """Płaski kontur jednego wrębu GT2 (na osi +X) na wysokości zb, z zapasem 0,6 mm na zewnątrz."""
    _, _, _, d = gt2_dims(z)
    sw = (GT2_ZAB_SZER + LUZ_ZEBA) / GT2_ZAB_SZER
    sd = (GT2_ZAB_GLEB + LUZ_ZEBA_GLEB) / GT2_ZAB_GLEB

    def pt(x, y):  # (x w poprzek, y w głąb) -> punkt 3D: promień wzdłuż +X, poprzek wzdłuż +Y
        return gp_Pnt(d - y * sd, x * sw, zb)

    half = GT2_POLOWA
    full = half + [(-x, y) for x, y in reversed(half[:-1])]
    arr = HArray1_gp_Pnt(1, len(full))
    for i, (x, y) in enumerate(full, 1):
        arr.SetValue(i, pt(x, y))
    interp = GeomAPI_Interpolate(arr, False, 1e-7)
    interp.Perform()
    curve = BRepBuilderAPI_MakeEdge(interp.Curve()).Edge()
    a, b = pt(-0.747183, 0.0), pt(0.747183, 0.0)
    a_out, b_out = pt(-0.747183, -0.6), pt(0.747183, -0.6)
    wire = BRepBuilderAPI_MakeWire()
    for e in (BRepBuilderAPI_MakeEdge(b_out, b).Edge(), curve,
              BRepBuilderAPI_MakeEdge(a, a_out).Edge(),
              BRepBuilderAPI_MakeEdge(a_out, b_out).Edge()):
        wire.Add(e)
    return BRepBuilderAPI_MakeFace(wire.Wire(), True).Face()


def gt2_ring(z, z0, z1, r_in):
    """Pierścień z zębami GT2 (z zębów) o osi Z, od r_in do średnicy zewnętrznej, wysokość z0..z1.

    Kontur liczony jest płasko (dokładne krzywe), a potem wyciągany, żeby STEP nie
    dostał przybliżonych krzywych przecięcia.
    """
    _, do, _, _ = gt2_dims(z)
    ax = gp_Ax2(gp_Pnt(0, 0, z0), gp_Dir(0, 0, 1))
    outer = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(ax, do / 2)).Edge()).Wire()
    inner = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(ax, r_in)).Edge()).Wire()
    disk = BRepBuilderAPI_MakeFace(outer, True)
    inner.Reverse()
    disk.Add(inner)
    gap = gt2_gap_face(z, z0)
    profile = clean_face(cut(disk.Face(), [rotated_z(gap, 360.0 * i / z) for i in range(z)]))
    return BRepPrimAPI_MakePrism(profile, gp_Vec(0, 0, z1 - z0)).Shape()


def gt2_gear(shape, z, d_rim_orig):
    """Zastępuje gładki wieniec (Ø d_rim_orig·27/32) wieńcem z zębami GT2."""
    # wieniec bywa jedną ścianą (koła bez zębów) albo wieloma łukami dna wrębów (koło pośrednie)
    # (zaokrąglenie tylko do porównania; do budowy idą dokładne wysokości, inaczej powstają mikrostopnie)
    rims = list({(round(a, 3), round(b, 3)): (a, b)
                 for a, b in outer_cylinders(shape, d_rim_orig * base.SCALE)}.values())
    if len(rims) != 1:
        raise RuntimeError(f'oczekiwano 1 wieńca fi{d_rim_orig * base.SCALE:.2f}, jest {len(rims)}')
    z0, z1 = rims[0]
    r_rim = d_rim_orig * base.SCALE / 2
    _, do, df, _ = gt2_dims(z)
    # usuń stary wieniec (i pozostawiony w nim pojedynczy ząb) tylko między kołnierzami
    r_cut = min(r_rim, df / 2) - 0.2
    shape = cut(shape, [ring(r_cut, do / 2 + 0.5, z0, z1)])
    teeth = gt2_ring(z, z0, z1, r_cut - 0.2)
    info = f'z={z} fi_podz={z * GT2_SKOK / math.pi:.3f} fi_zew={do:.3f} fi_dna={df:.3f} wieniec {z1 - z0:.2f} mm'
    return clean(fuse(shape, teeth)), info


def raise_flanges(shape, d_flange_orig, z):
    """Powiększa kołnierze (Ø d_flange_orig·27/32) do KOLNIERZ_NAD_ZEBAMI ponad wierzchołki zębów."""
    zones = outer_cylinders(shape, d_flange_orig * base.SCALE)
    r_old = d_flange_orig * base.SCALE / 2
    r_new = gt2_dims(z)[1] / 2 + KOLNIERZ_NAD_ZEBAMI
    if not zones or r_new <= r_old:
        raise RuntimeError('nie znaleziono kołnierzy do powiększenia')
    for z0, z1 in zones:
        shape = clean(fuse(shape, ring(r_old - 0.5, r_new, z0, z1)))
    return shape, f'kołnierze fi{2 * r_old:.2f} -> fi{2 * r_new:.2f} ({len(zones)} szt.)'


def zadanie1(parts):
    """Zęby GT2 na kołach 108 i 54, wyższe kołnierze w 5_zebatka_54."""
    notes = {}
    for name, (z, d_rim) in KOLA_GT2.items():
        parts[name], notes[name] = gt2_gear(parts[name], z, d_rim)
    for name, (d_flange, z) in KOLNIERZE.items():
        parts[name], extra = raise_flanges(parts[name], d_flange, z)
        notes[name] += '; ' + extra
    return notes


# ---------------------------------------------------------------------------
# Gniazda łożysk 607
# ---------------------------------------------------------------------------
def inside(shape, p):
    c = BRepClass3d_SolidClassifier(shape, p, 1e-6)
    return c.State() == TopAbs_IN


def along(p, d, s, perp=None, r=0.0):
    """Punkt p + s·d (+ r·perp)."""
    x = [p.X() + s * d.X(), p.Y() + s * d.Y(), p.Z() + s * d.Z()]
    if perp is not None:
        x = [x[0] + r * perp.X(), x[1] + r * perp.Y(), x[2] + r * perp.Z()]
    return gp_Pnt(*x)


def find_seats(shape):
    """Gniazda 607/608 w części: lista słowników z osią, dnem, wejściem i czołem (położenia wzdłuż osi)."""
    # ściany walcowe na tej samej osi i o tej samej średnicy to jedno gniazdo (po cięciu bywa ich kilka)
    groups, ex = {}, TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        f = TopoDS.Face(ex.Current())
        s = BRepAdaptor_Surface(f)
        if s.GetType() == GeomAbs_Cylinder and is_hole(f):
            c = s.Cylinder()
            d = 2 * c.Radius()
            if min(abs(d - 22.0 * base.SCALE), abs(d - GNIAZDO_607_SR)) < 0.03:
                ax = c.Axis()
                dv = gp_Vec(ax.Direction())
                if (dv.X(), dv.Y(), dv.Z()) < (0, 0, 0):  # kierunek bez znaku
                    dv = -dv
                o = gp_Vec(ax.Location().X(), ax.Location().Y(), ax.Location().Z())
                foot = o - dv * o.Dot(dv)  # punkt osi najbliżej początku układu
                key = (round(d, 2),) + tuple(round(q, 2) for q in (foot.X(), foot.Y(), foot.Z(),
                                                                    dv.X(), dv.Y(), dv.Z()))
                s0 = o.Dot(dv) * 1.0
                sign = 1.0 if gp_Vec(ax.Direction()).Dot(dv) > 0 else -1.0
                a, b = sorted((s0 + sign * s.FirstVParameter(), s0 + sign * s.LastVParameter()))
                g = groups.setdefault(key, [gp_Pnt(foot.X(), foot.Y(), foot.Z()), gp_Dir(dv), d, []])
                g[3].append((a, b))
        ex.Next()
    found = {}
    for key, (foot, dirn, d, spans) in groups.items():
        spans.sort()
        merged = [list(spans[0])]
        for a, b in spans[1:]:
            if a <= merged[-1][1] + 1e-3:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        for i, (a, b) in enumerate(merged):
            found[key + (i,)] = (gp_Ax1(foot, dirn), a, b, d)
    seats = []
    for ax, v1, v2, d in found.values():
        p, dirn = ax.Location(), ax.Direction()
        perp = ax.Direction().Crossed(gp_Dir(1, 0, 0) if abs(dirn.X()) < 0.9 else gp_Dir(0, 1, 0))
        r = d / 2
        # dno: tuż za nim (bliżej osi niż ścianka gniazda) jest materiał
        floor_hi = inside(shape, along(p, dirn, v2 + 0.3, perp, 0.8 * r))
        floor_lo = inside(shape, along(p, dirn, v1 - 0.3, perp, 0.8 * r))
        if floor_hi == floor_lo:
            raise RuntimeError('gniazdo bez dna albo bez wejścia, nie poprawiam')
        s_floor, out = (v2, -1.0) if floor_hi else (v1, 1.0)
        s_open = v1 if floor_hi else v2
        # czoło części: idąc od wejścia na zewnątrz, w pierścieniu poza zaokrągleniem wejścia
        rr, s = r + 1.2, s_open
        if not inside(shape, along(p, dirn, s - out * 0.01, perp, rr)):
            raise RuntimeError('nie mogę znaleźć czoła części przy gnieździe')
        step = 0.05
        while inside(shape, along(p, dirn, s + out * step, perp, rr)):
            s += out * step
        lo, hi = s, s + out * step
        for _ in range(30):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if inside(shape, along(p, dirn, mid, perp, rr)) else (lo, mid)
        seats.append(dict(p=p, dirn=dirn, d=d, s_floor=s_floor, s_open=s_open,
                          s_face=(lo + hi) / 2, out=out))
    return seats


def seat_blocked(shape, seat):
    """Objętość (mm3) materiału na drodze łożyska Ø19 wsuwanego od czoła (3 mm przed nim) do dna."""
    out, dirn = seat['out'], seat['dirn']
    start = along(seat['p'], dirn, seat['s_face'] + out * 3.0)
    length = abs(seat['s_face'] - seat['s_floor']) + 3.0 - 0.01
    tool_dir = gp_Dir(-out * dirn.X(), -out * dirn.Y(), -out * dirn.Z())
    bearing = BRepPrimAPI_MakeCylinder(gp_Ax2(start, tool_dir), LOZYSKO_607_D / 2, length).Shape()
    return volume(BRepAlgoAPI_Common(shape, bearing).Shape())


def seats_607(shape):
    """Gniazda 607 wycięte od czoła części: Ø GNIAZDO_607_SR na głębokość GNIAZDO_607_GLEB.

    Usuwa przy tym zaokrąglenie wejścia, które po powiększeniu gniazda zwęża wejście
    poniżej średnicy łożyska. Po zmianie sprawdza, że łożysko wchodzi bez przeszkód.
    Zwraca (bryła, opis).
    """
    seats = find_seats(shape)
    if not seats:
        raise RuntimeError('nie znaleziono gniazd 607')
    tools, info = [], []
    for st in seats:
        out, dirn = st['out'], st['dirn']
        depth_old = abs(st['s_face'] - st['s_floor'])
        blocked_old = seat_blocked(shape, st)
        tool_dir = gp_Dir(-out * dirn.X(), -out * dirn.Y(), -out * dirn.Z())
        r = GNIAZDO_607_SR / 2

        def piece(s_from, length):  # walec od s_from w głąb gniazda
            return BRepPrimAPI_MakeCylinder(gp_Ax2(along(st['p'], dirn, s_from), tool_dir), r, length).Shape()

        if abs(st['d'] - GNIAZDO_607_SR) > 0.01:  # gniazdo jeszcze w starym wymiarze: całe od nowa
            tools.append(piece(st['s_face'] + out * 1.0, 1.0 + GNIAZDO_607_GLEB))
        else:
            # gniazdo ma już właściwą średnicę: narzędzie nie może pokrywać się z jego ścianą
            # (wspólne powierzchnie psują operację), więc tylko wejście i ewentualne pogłębienie za dnem
            entry = abs(st['s_open'] - st['s_face'])
            if entry > 1e-4:
                tools.append(piece(st['s_face'] + out * 1.0, 1.0 + entry))
            extra = GNIAZDO_607_GLEB - depth_old
            if extra > 1e-4:
                tools.append(piece(st['s_floor'], extra))
        info.append(f'gniazdo 607 gł. od czoła {depth_old:.2f} -> {max(depth_old, GNIAZDO_607_GLEB):.2f}, '
                    f'przeszkoda na wejściu {blocked_old:.2f} mm3')
    shape = clean(cut(shape, tools))
    for st in find_seats(shape):
        if seat_blocked(shape, st) > 1e-3:
            raise RuntimeError('po poprawce łożysko nadal nie wchodzi do gniazda')
    return shape, '; '.join(info) + ' -> po poprawce wejścia wolne'


# ---------------------------------------------------------------------------
# Zadanie 2: koło pośrednie 54/27
# ---------------------------------------------------------------------------
def zadanie2(parts):
    """Koło pośrednie osi 3 z zebatka_64_32: GT2 54 i 27 zębów, gniazda 607."""
    name, notes = '3_kolo_posrednie_54_27', []
    s = parts[name]
    (z54, d54) = KOLO_POSREDNIE[0]
    rim54 = outer_cylinders(s, d54 * base.SCALE)[0]  # wieniec 54: kołnierz tylko od dołu
    for z, d_rim in KOLO_POSREDNIE:
        s, n = gt2_gear(s, z, d_rim)
        notes.append(n)
    # górny kołnierz wieńca 54: zabiera górne KOLNIERZ_GORNY_54 mm wieńca
    _, do, df, _ = gt2_dims(z54)
    r_fl = do / 2 + KOLNIERZ_NAD_ZEBAMI
    top = rim54[1]
    s = clean(fuse(s, ring(df / 2 - 0.5, r_fl, top - KOLNIERZ_GORNY_54, top)))
    notes.append(f'górny kołnierz wieńca 54: fi{2 * r_fl:.2f} x {KOLNIERZ_GORNY_54:.1f} mm, '
                 f'pasek ma {top - KOLNIERZ_GORNY_54 - rim54[0]:.2f} mm wieńca')
    s, n = seats_607(s)
    notes.append(n)
    parts[name] = s
    return {name: '; '.join(notes)}


# ---------------------------------------------------------------------------
# Zadanie 3: łożyska 607 (gniazda i czopy)
# ---------------------------------------------------------------------------
def axis_ring(p, dirn, s0, s1, r_in, r_out):
    """Pierścień o osi (p, dirn) między położeniami s0 < s1 wzdłuż osi."""
    ax = gp_Ax2(along(p, dirn, s0), dirn)
    outer = BRepPrimAPI_MakeCylinder(ax, r_out, s1 - s0).Shape()
    if r_in <= 0:
        return outer
    return BRepAlgoAPI_Cut(outer, BRepPrimAPI_MakeCylinder(ax, r_in, s1 - s0).Shape()).Shape()


def resize_pins(shape, d_orig, d_new):
    """Zmienia średnicę czopów (Ø d_orig·27/32) na d_new. Wolny koniec czopu jest dłuższy o 1 mm w narzędziu,
    żeby nie zostawić stopnia na fazie. Zwraca (bryła, liczba czopów, długość)."""
    d_old = d_orig * base.SCALE
    found, ex = {}, TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        f = TopoDS.Face(ex.Current())
        a = BRepAdaptor_Surface(f)
        if a.GetType() == GeomAbs_Cylinder and not is_hole(f) and abs(2 * a.Cylinder().Radius() - d_old) < 0.03:
            ax = a.Cylinder().Axis()
            v1, v2 = sorted((a.FirstVParameter(), a.LastVParameter()))
            c = along(ax.Location(), ax.Direction(), (v1 + v2) / 2)
            found.setdefault(tuple(round(q, 1) for q in (c.X(), c.Y(), c.Z())), (ax, v1, v2))
        ex.Next()
    if not found:
        raise RuntimeError(f'nie znaleziono czopa fi{d_old:.2f}')
    r_old, r_new = d_old / 2, d_new / 2
    lengths = []
    for ax, v1, v2 in found.values():
        p, dirn = ax.Location(), ax.Direction()
        perp = dirn.Crossed(gp_Dir(1, 0, 0) if abs(dirn.X()) < 0.9 else gp_Dir(0, 1, 0))
        free1 = not inside(shape, along(p, dirn, v1 - 0.05, perp, r_old + 0.2))
        free2 = not inside(shape, along(p, dirn, v2 + 0.05, perp, r_old + 0.2))
        s0, s1 = v1 - (1.0 if free1 else 0.0), v2 + (1.0 if free2 else 0.0)
        if r_new < r_old:
            shape = clean(cut(shape, [axis_ring(p, dirn, s0, s1, r_new, r_old + 0.3)]))
        else:
            shape = clean(fuse(shape, axis_ring(p, dirn, v1, v2, r_old - 0.3, r_new)))
        lengths.append(v2 - v1)
    return shape, len(found), lengths


def zadanie3(parts):
    """Gniazda 607 bez zwężenia na wejściu, czopy i tulejki Ø 7 - LUZ_CZOPU."""
    notes = {}
    for name in GNIAZDA_607:
        s = parts[name]
        seats = find_seats(s)
        bad = [st for st in seats if seat_blocked(s, st) > 1e-3
               or abs(st['s_face'] - st['s_floor']) < GNIAZDO_607_GLEB - 0.01]
        if bad:
            parts[name], notes[name] = seats_607(s)
        else:
            print(f'  {name}: {len(seats)} gniazd(a) 607 w porządku (łożysko wchodzi, gł. >= {GNIAZDO_607_GLEB})')
    d_new = LOZYSKO_607_d - LUZ_CZOPU
    for name, d_orig in CZOPY.items():
        parts[name], n, lengths = resize_pins(parts[name], d_orig, d_new)
        note = (f'czop fi{d_orig * base.SCALE:.2f} -> fi{d_new:.2f} ({n} szt., dł. '
                + ', '.join(f'{x:.2f}' for x in lengths) + ' mm)')
        notes[name] = notes[name] + '; ' + note if name in notes else note
    # tulejka = szerokość łożyska (zasada z oryginału: 7 mm przy 608), wydłużona od płaskiego dołu (z = 0)
    name = 'tulejka_lozyska_607'
    s = parts[name]
    bore = min(2 * BRepAdaptor_Surface(f).Cylinder().Radius() for f in faces(s)
               if BRepAdaptor_Surface(f).GetType() == GeomAbs_Cylinder and is_hole(f))
    zmin = min_z(s)
    h0 = bbox(s)[2]
    extra = TULEJKA_DL - h0
    if abs(extra) > 1e-6:
        s = clean(fuse(s, ring(bore / 2, (LOZYSKO_607_d - LUZ_CZOPU) / 2, zmin - extra, zmin)))
        t = gp_Trsf()
        t.SetTranslation(gp_Vec(0, 0, extra))
        s = TopoDS.Solid(BRepBuilderAPI_Transform(s, t, True).Shape())
    parts[name] = s
    notes[name] += f'; długość {h0:.2f} -> {TULEJKA_DL:.2f} mm (= szerokość łożyska)'
    return notes


def faces(shape):
    out, ex = [], TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        out.append(TopoDS.Face(ex.Current()))
        ex.Next()
    return out


def min_z(shape):
    b = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, b, False, False)
    return b.CornerMin().Z()


# ---------------------------------------------------------------------------
# Zadanie 4: bieżnie kulkowe pod kulki 4 mm
# ---------------------------------------------------------------------------
def fuse_many(shape, tools):
    a, t = List_TopoDS_Shape(), List_TopoDS_Shape()
    a.Append(shape)
    for x in tools:
        t.Append(x)
    op = BRepAlgoAPI_Fuse()
    op.SetArguments(a)
    op.SetTools(t)
    op.Build()
    if not op.IsDone():
        raise RuntimeError('sumowanie nie powiodło się')
    return op.Shape()


def vertices(shape):
    out, ex = [], TopExp_Explorer(shape, TopAbs_VERTEX)
    while ex.More():
        out.append(BRep_Tool.Pnt_s(TopoDS.Vertex(ex.Current())))
        ex.Next()
    return out


class Frame:
    """Układ bieżni: oś (O, Z), promień R okręgu środków kulek, U kierunek promieniowy, Zm w stronę materiału."""

    def __init__(self, O, Z, R, Zm_sign=1.0):
        self.O, self.Z, self.R = O, gp_Vec(Z.X(), Z.Y(), Z.Z()).Normalized(), R
        a = gp_Vec(1, 0, 0) if abs(self.Z.X()) < 0.9 else gp_Vec(0, 1, 0)
        self.U = self.Z.Crossed(a).Normalized()
        self.Zm = self.Z.Multiplied(Zm_sign)

    def xh(self, p):
        w = gp_Vec(self.O, p)
        h = w.Dot(self.Zm)
        return (w - self.Zm.Multiplied(h)).Magnitude() - self.R, h

    def pnt(self, x, h):
        v = self.U.Multiplied(self.R + x) + self.Zm.Multiplied(h)
        return gp_Pnt(self.O.X() + v.X(), self.O.Y() + v.Y(), self.O.Z() + v.Z())


def groove_solid(fr, ro, apex, h_f, ext):
    """Bryła obrotowa rowka: łuk ro wokół środka kulki, daszek DACH_KAT ze szczytem w apex (h w stronę materiału).
    Zamknięta płaszczyzną czoła h_f (ext = 0) albo przedłużona o ext na zewnątrz (narzędzie do wycinania)."""
    b = math.radians(DACH_KAT)
    s = apex * math.cos(b) - math.sqrt((apex * math.cos(b)) ** 2 - apex ** 2 + ro ** 2)
    xv, hv = s * math.sin(b), apex - s * math.cos(b)
    xe = math.sqrt(ro ** 2 - h_f ** 2)

    def arc(p0, p1):
        a0, a1 = math.atan2(p0[1], p0[0]), math.atan2(p1[1], p1[0])
        m = (a0 + a1) / 2
        return GC_MakeArcOfCircle(fr.pnt(*p0), fr.pnt(ro * math.cos(m), ro * math.sin(m)), fr.pnt(*p1)).Value()

    def seg(p0, p1):
        return GC_MakeSegment(fr.pnt(*p0), fr.pnt(*p1)).Value()

    A, B, C, D, E = (-xe, h_f), (-xv, hv), (0.0, apex), (xv, hv), (xe, h_f)
    curves = [arc(A, B), seg(B, C), seg(C, D), arc(D, E)]
    if ext > 0:
        E2, A2 = (xe, h_f - ext), (-xe, h_f - ext)
        curves += [seg(E, E2), seg(E2, A2), seg(A2, A)]
    else:
        curves += [seg(E, A)]
    w = BRepBuilderAPI_MakeWire()
    for c in curves:
        w.Add(BRepBuilderAPI_MakeEdge(c).Edge())
    face = BRepBuilderAPI_MakeFace(w.Wire(), True).Face()
    return BRepPrimAPI_MakeRevol(face, gp_Ax1(fr.O, gp_Dir(fr.Z)), 2 * math.pi).Shape()


def find_grooves(shape):
    """Rowki z oryginału: pary ścian torusa o promieniu BIEZNIA_R_ORYG·skala. Zwraca listę (Frame, apex, h_f)."""
    ro = BIEZNIA_R_ORYG * base.SCALE
    groups = {}
    for f in faces(shape):
        s = BRepAdaptor_Surface(f)
        if s.GetType() != GeomAbs_Torus or abs(s.Torus().MinorRadius() - ro) > 0.01:
            continue
        t = s.Torus()
        l, d = t.Axis().Location(), t.Axis().Direction()
        k = (round(l.X(), 2), round(l.Y(), 2), round(l.Z(), 2), round(t.MajorRadius(), 2))
        groups.setdefault(k, (l, d, t.MajorRadius(), []))[3].append(f)
    out = []
    for l, d, R, fs in groups.values():
        fr = Frame(l, d, R)
        pts = [fr.xh(p) for f in fs for p in vertices(f)]
        top = [p for p in pts if abs(p[0]) < 1.0]      # połączenie łuku z daszkiem
        edge = [p for p in pts if abs(p[0]) > 1.5]     # brzeg rowka na czole
        if not top or not edge:
            raise RuntimeError('nie rozpoznano profilu rowka')
        sign = 1.0 if top[0][1] > 0 else -1.0
        fr = Frame(l, d, R, sign)
        xv, hv = abs(top[0][0]), abs(top[0][1])
        apex = hv + xv / math.tan(math.radians(DACH_KAT))
        h_f = sum(abs(p[1]) for p in edge) / len(edge)
        out.append((fr, apex, h_f))
    return out


def regroove(shape, name):
    """Rowek R 2,7·skala -> R (KULKA_D/2 + LUZ_KULKI), ten sam środek łuku, czoło i proporcje daszka."""
    ro_old = BIEZNIA_R_ORYG * base.SCALE
    ro_new = KULKA_D / 2 + LUZ_KULKI
    notes = []
    for fr, apex, h_f in find_grooves(shape):
        v0 = volume(shape)
        old = groove_solid(fr, ro_old, apex, h_f, 0)
        fill = groove_solid(fr, ro_old + 0.01, apex + 0.01, h_f, 0)   # zachodzi 0,01 mm w materiał
        shape = one_solid(fuse(shape, fill))
        dv = volume(shape) - v0
        if abs(dv - volume(old)) > 0.03 * volume(old):
            raise RuntimeError(f'{name}: zasypanie rowka dodało {dv:.1f} mm3, rowek ma {volume(old):.1f}')
        shape = one_solid(cut(shape, [groove_solid(fr, ro_new, apex * ro_new / ro_old, h_f, 0.3)]))
        notes.append(f'rowek R{fr.R:.2f}: promień {ro_old:.3f} -> {ro_new:.2f}')
    if not notes:
        raise RuntimeError(f'{name}: nie znaleziono rowka')
    return clean(shape), notes


def circle_3pts(pts):
    """Oś i promień okręgu przez środki kieszeni (wzór jest dokładny, wystarczą 3 dobrze rozłożone punkty)."""
    p0 = pts[0]
    p1 = max(pts, key=lambda p: p.Distance(p0))
    u = gp_Vec(p0, p1)
    p2 = max(pts, key=lambda p: gp_Vec(p0, p).Crossed(u).Magnitude())
    a, b = gp_Vec(p0, p1), gp_Vec(p0, p2)
    n = a.Crossed(b)
    # środek okręgu opisanego na trójkącie (względem p0)
    c = (b.Crossed(n).Multiplied(a.SquareMagnitude()) + n.Crossed(a).Multiplied(b.SquareMagnitude())) \
        .Multiplied(1 / (2 * n.SquareMagnitude()))
    O = gp_Pnt(p0.X() + c.X(), p0.Y() + c.Y(), p0.Z() + c.Z())
    return O, gp_Dir(n), O.Distance(p0)


def face_offset(shape, c, Zv):
    """Odległość od środka kieszeni do czoła części wzdłuż osi i strona materiału (+1/-1)."""
    for sign in (1.0, -1.0):
        d = Zv.Multiplied(sign)
        if inside(shape, gp_Pnt(c.X() + d.X(), c.Y() + d.Y(), c.Z() + d.Z())):
            lo, hi = 0.0, 1.0
            for _ in range(30):
                m = (lo + hi) / 2
                q = gp_Pnt(c.X() + d.X() * m, c.Y() + d.Y() * m, c.Z() + d.Z() * m)
                lo, hi = (lo, m) if inside(shape, q) else (m, hi)
            return hi, sign
    return None, None


def pocket_full(shape, c):
    """Czy w kieszeni o środku c jest materiał (część wspólna z kulą R 1 mm)."""
    return volume(BRepAlgoAPI_Common(shape, BRepPrimAPI_MakeSphere(c, 1.0).Shape()).Shape()) > 1e-3


def pocket_sphere(fr, c, r):
    """Kula kieszeni z osią wzdłuż osi bieżni i szwem w płaszczyźnie promieniowej (tak samo dla każdej kieszeni).
    Kula z domyślną osią Z dawała w 1_gora_podstawy_nie_obrotowa 12 kieszeni z nieprzyciętą sferą (zła bryła)."""
    w = gp_Vec(fr.O, c)
    radial = w - fr.Z.Multiplied(w.Dot(fr.Z))
    return BRepPrimAPI_MakeSphere(gp_Ax2(c, gp_Dir(fr.Z), gp_Dir(radial)), r).Shape()


def cut_pockets(shape, name, fr, cs, r):
    """Wycina kule; kieszeń, którą operacja zbiorcza po cichu pominęła (zdarzyło się w 1_gora_obrotowa, kieszeń
    naprzeciw zarodka), wycina pojedynczo z tolerancją fuzzy 0,001 mm (potem 0,01)."""
    shape = one_solid(cut(shape, [pocket_sphere(fr, c, r) for c in cs]))
    for c in cs:
        for fz in (1e-3, 1e-2):
            if not pocket_full(shape, c):
                break
            shape = one_solid(cut(shape, [pocket_sphere(fr, c, r)], fuzzy=fz))
        if pocket_full(shape, c):
            raise RuntimeError(f'{name}: kieszeń nie została wycięta')
    return shape


def repocket(shape, name, centers_orig, kolnierzyk, ro_new):
    """Kieszenie: zasypuje zarodek z migawki, dokłada kołnierzyki i wycina kule ro_new w miejscach z FCStd."""
    S = base.SCALE
    ro_old = BIEZNIA_R_ORYG * S
    cs = [gp_Pnt(p.X() * S, p.Y() * S, p.Z() * S) for p in centers_orig]
    O, n, R = circle_3pts(cs)
    Zv = gp_Vec(n.X(), n.Y(), n.Z())
    offs = [face_offset(shape, c, Zv) for c in cs]
    good = sorted(o for o in offs if o[0] is not None)
    h_f, sign = good[len(good) // 2]
    if sum(1 for o in offs if o[0] is not None and abs(o[0] - h_f) < 0.01 and o[1] == sign) < len(cs) - 2:
        raise RuntimeError(f'{name}: czoło przy kieszeniach nie jest płaskie: {offs[:5]}')
    fr = Frame(O, n, R, sign)
    def angle(p):
        u = gp_Vec(fr.O, p)
        return math.atan2(u.Dot(fr.Z.Crossed(fr.U)), u.Dot(fr.U))

    def adiff(a1, a2):
        return abs((a1 - a2 + math.pi) % (2 * math.pi) - math.pi)

    angs = [angle(c) for c in cs]
    pitch = min(adiff(a1, a2) for i, a1 in enumerate(angs) for a2 in angs[i + 1:])
    # zarodek kieszeni z migawki (kula R 2,7·skala): musi leżeć w jednym z miejsc wzoru
    seeds = {}
    for f in faces(shape):
        s = BRepAdaptor_Surface(f)
        if s.GetType() == GeomAbs_Sphere and abs(s.Sphere().Radius() - ro_old) < 0.01:
            c = s.Sphere().Location()
            seeds[(round(c.X(), 3), round(c.Y(), 3), round(c.Z(), 3))] = c
    for c in seeds.values():
        x, h = fr.xh(c)
        if abs(x) > 0.05 or abs(h) > 0.05 or min(adiff(angle(c), a) for a in angs) > 0.002:
            raise RuntimeError(f'{name}: kieszeń z migawki nie leży w miejscu wzoru ({x:.3f}, {h:.3f})')
    # 0. zarodek (kieszeń z migawki): zastąpić obróconym fragmentem części z miejsca sąsiedniej kieszeni
    #    (w migawce sąsiednie miejsca są jeszcze pełne), zanim cokolwiek innego zmienimy
    for c in seeds.values():
        a_s = angle(c)
        a_nb = min((a for a in angs if adiff(a, a_s) > 0.5 * pitch), key=lambda a: adiff(a, a_s))
        nb = [q for q in cs if adiff(angle(q), a_nb) < 1e-6][0]
        t = None
        for a in (a_s - a_nb, a_nb - a_s):
            tt = gp_Trsf()
            tt.SetRotation(gp_Ax1(fr.O, gp_Dir(fr.Z)), a)
            if nb.Transformed(tt).Distance(c) < 0.01:
                t = tt
        if t is None:
            raise RuntimeError(f'{name}: nie trafiono obrotem w zarodek')
        donor = BRepBuilderAPI_Transform(shape, t, True).Shape()
        region = BRepPrimAPI_MakeSphere(c, ro_old + 0.05).Shape()
        patch = BRepAlgoAPI_Common(donor, region).Shape()
        shape = clean(fuse(one_solid(cut(shape, [region])), patch))
        if pocket_full(shape, c) is False:
            raise RuntimeError(f'{name}: zarodek nie został zasypany')
    # 1. zarodek kołnierzyka z migawki (wystaje ponad czoło) -> zdjąć
    w, hc, half = (k * S for k in KOLNIERZYK)
    plane = fr.pnt(-R, h_f)          # punkt osi na płaszczyźnie czoła
    v0 = volume(shape)
    ring = axis_ring(plane, gp_Dir(fr.Zm.Reversed()), 0.002, hc + 0.3, R - w / 2 - 0.3, R + w / 2 + 0.3)
    # szew walca obrócony między kieszenie (szew przechodzący przez środek kieszeni psuł potem jej wycięcie)
    rs = gp_Trsf()
    rs.SetRotation(gp_Ax1(fr.O, gp_Dir(fr.Z)), angs[0] + pitch / 2 - 1.234)
    ring = BRepBuilderAPI_Transform(ring, rs, True).Shape()
    shape = one_solid(cut(shape, [ring]))
    removed = v0 - volume(shape)
    if removed > 2 * w * hc * 2 * half:
        raise RuntimeError(f'{name}: nad czołem przy kieszeniach zdjęto {removed:.1f} mm3 (za dużo, coś tam jest)')
    # 2. kołnierzyki: pierścień w ± pół-kąta wokół każdej kieszeni, od czoła na zewnątrz
    if kolnierzyk:
        th = math.atan(half / (R - w / 2))
        u0 = gp_Vec(fr.O, cs[0])
        u0 = (u0 - fr.Zm.Multiplied(u0.Dot(fr.Zm))).Normalized()
        fr0 = Frame(fr.O, gp_Dir(fr.Z), R, 1.0)
        fr0.Zm = fr.Zm
        rot = gp_Trsf()
        rot.SetRotation(gp_Ax1(fr.O, gp_Dir(fr.Z)), -th)
        fr0.U = u0.Transformed(rot)
        top = h_f + 0.01            # 0,01 mm w materiał: zakładka zamiast styku płaszczyzn
        pts = [fr0.pnt(-w / 2, top), fr0.pnt(w / 2, top), fr0.pnt(w / 2, h_f - hc), fr0.pnt(-w / 2, h_f - hc)]
        wire = BRepBuilderAPI_MakeWire()
        for i in range(4):
            wire.Add(BRepBuilderAPI_MakeEdge(pts[i], pts[(i + 1) % 4]).Edge())
        sector = BRepPrimAPI_MakeRevol(BRepBuilderAPI_MakeFace(wire.Wire(), True).Face(),
                                       gp_Ax1(fr.O, gp_Dir(fr.Z)), 2 * th).Shape()
        collars = []
        for c in cs:
            u = gp_Vec(fr.O, c)
            u = (u - fr.Zm.Multiplied(u.Dot(fr.Zm))).Normalized()
            ang = math.atan2(u0.Crossed(u).Dot(fr.Z), u0.Dot(u))
            t = gp_Trsf()
            t.SetRotation(gp_Ax1(fr.O, gp_Dir(fr.Z)), ang)
            collars.append(BRepBuilderAPI_Transform(sector, t, True).Shape())
        shape = clean(fuse_many(shape, collars))
    if name in KIESZENIE_BEZ_KULEK:
        if any(pocket_full(shape, c) is False for c in cs):
            raise RuntimeError(f'{name}: kieszeń nie została zasypana')
        return one_solid(shape), f'{len(cs)} kieszeni zasypanych, bez kulek (zdjęto {removed:.1f} mm3 nad czołem)', None
    # 3. kieszenie
    shape = cut_pockets(shape, name, fr, cs, ro_new)
    if any(pocket_full(shape, c) for c in cs):
        shape = cut_pockets(shape, name, fr, cs, ro_new)
    note = (f'{len(cs)} kieszeni R{ro_new:.2f} na okręgu R{R:.2f}' + (' w kołnierzykach' if kolnierzyk else '')
            + (f' (zarodek z migawki zastąpiony: {len(seeds)}, zdjęto {removed:.1f} mm3 nad czołem)'))
    for fa in faces(shape):
        a = BRepAdaptor_Surface(fa)
        if a.GetType() == GeomAbs_Sphere:
            u0, u1, v0, v1 = BRepTools.UVBounds_s(fa)
            if u1 - u0 > 6.28 and v1 - v0 > 3.14:
                raise RuntimeError(f'{name}: nieprzycięta sfera kieszeni (zła bryła)')
    # bez scalania ścian na końcu: scalone sfery kieszeni (zakres u > 2π) po zapisie do STEP
    # odwracały się w kulki materiału
    return one_solid(shape), note, (fr, h_f, cs)


def pocket_centers(fcstd, body):
    s = base.load(fcstd, body).Located(TopLoc_Location())
    out = {}
    for f in faces(s):
        a = BRepAdaptor_Surface(f)
        if a.GetType() == GeomAbs_Sphere and abs(a.Sphere().Radius() - BIEZNIA_R_ORYG) < 0.01:
            c = a.Sphere().Location()
            out[(round(c.X(), 4), round(c.Y(), 4), round(c.Z(), 4))] = c
    return list(out.values())


def zadanie4(parts):
    notes = {}
    ro_new = KULKA_D / 2 + LUZ_KULKI
    for name in ROWKI:
        parts[name], n = regroove(parts[name], name)
        notes[name] = '; '.join(n)
    for name, (fcstd, body, kol) in KIESZENIE.items():
        parts[name], note, _ = repocket(parts[name], name, pocket_centers(fcstd, body), kol, ro_new)
        notes[name] = notes[name] + '; ' + note if name in notes else note
    return notes


# ---------------------------------------------------------------------------
# Zadanie 5: śruby (kanały nakrętek, połączenia M2)
# ---------------------------------------------------------------------------
def widen_slots(shape, name, w_old, w_new):
    """Kanał między dwiema równoległymi ścianami (szerokość w_old) poszerzany symetrycznie do w_new."""
    pl = []
    for f in faces(shape):
        a = BRepAdaptor_Surface(f)
        if a.GetType() != GeomAbs_Plane:
            continue
        g = GProp_GProps()
        BRepGProp.SurfaceProperties_s(f, g)
        if g.Mass() > 150:
            continue
        u = (a.FirstUParameter() + a.LastUParameter()) / 2
        v = (a.FirstVParameter() + a.LastVParameter()) / 2
        pt, nv = gp_Pnt(), gp_Vec()
        BRepGProp_Face(f).Normal(u, v, pt, nv)      # na zewnątrz materiału, czyli do środka kanału
        pl.append((nv.Normalized(), g.CentreOfMass(), f))
    walls = []
    for i in range(len(pl)):
        for j in range(i + 1, len(pl)):
            a, b = pl[i], pl[j]
            if a[0].Dot(b[0]) > -0.9999:
                continue
            w = gp_Vec(a[1], b[1])
            dist = w.Dot(a[0])
            if dist <= 0 or abs(dist - w_old) > 0.05 or (w - a[0].Multiplied(dist)).Magnitude() > 4:
                continue
            walls += [a, b]
    if not walls:
        raise RuntimeError(f'{name}: nie znaleziono kanału nakrętki')
    d = (w_new - w_old) / 2
    tools = [BRepPrimAPI_MakePrism(f, n.Multiplied(-d)).Shape() for n, _, f in walls]
    return one_solid(cut(shape, tools)), len(walls) // 2


def enlarge_holes(shape, name, d_old, d_new, coaxial_with=None, ext=0.3, min_depth=0.0):
    """Powiększa otwory Ø d_old do d_new (tylko te współosiowe z otworem Ø coaxial_with, jeśli podano).
    Narzędzie wychodzi ext mm poza koniec otworu, jeśli za nim jest pusto. Otwory płytsze niż min_depth pomija
    (gniazdo głębokie na 0,03 mm to tylko ślad: łeb i tak leży na powierzchni)."""
    if coaxial_with is not None and not isinstance(coaxial_with, (tuple, list)):
        coaxial_with = (coaxial_with,)
    holes = []
    for f in faces(shape):
        a = BRepAdaptor_Surface(f)
        if a.GetType() == GeomAbs_Cylinder and is_hole(f):
            holes.append((2 * a.Cylinder().Radius(), a.Cylinder().Axis(), f))
    out = 0
    done = []
    for d, ax, f in holes:
        if abs(d - d_old) > 0.02:
            continue
        p, dirn = ax.Location(), ax.Direction()
        key = None
        for q, dq in done:
            w = gp_Vec(q, p)
            if abs(gp_Vec(dq).Dot(gp_Vec(dirn))) > 0.999 and (w - gp_Vec(dq).Multiplied(w.Dot(gp_Vec(dq)))).Magnitude() < 0.05:
                key = q
        if key is not None:
            continue
        if coaxial_with is not None:
            ok = False
            for d2, ax2, _ in holes:
                w = gp_Vec(p, ax2.Location())
                if min(abs(d2 - cw) for cw in coaxial_with) < 0.02 \
                        and abs(gp_Vec(dirn).Dot(gp_Vec(ax2.Direction()))) > 0.999 \
                        and (w - gp_Vec(dirn).Multiplied(w.Dot(gp_Vec(dirn)))).Magnitude() < 0.05:
                    ok = True
            if not ok:
                continue
        done.append((p, dirn))
        # zakres wzdłuż osi: wszystkie ściany tego otworu
        ts = []
        for d3, ax3, f3 in holes:
            w = gp_Vec(p, ax3.Location())
            if abs(d3 - d_old) < 0.02 and abs(gp_Vec(dirn).Dot(gp_Vec(ax3.Direction()))) > 0.999 \
                    and (w - gp_Vec(dirn).Multiplied(w.Dot(gp_Vec(dirn)))).Magnitude() < 0.05:
                ts += [gp_Vec(p, v).Dot(gp_Vec(dirn)) for v in vertices(f3)]
        s0, s1 = min(ts), max(ts)
        if s1 - s0 < min_depth:
            continue
        perp = gp_Dir(gp_Vec(dirn).Crossed(gp_Vec(1, 0, 0) if abs(dirn.X()) < 0.9 else gp_Vec(0, 1, 0)))
        r_probe = d_old / 2 + 0.05
        if not inside(shape, along(p, dirn, s0 - 0.15, perp, r_probe)):
            s0 -= ext
        if not inside(shape, along(p, dirn, s1 + 0.15, perp, r_probe)):
            s1 += ext
        shape = one_solid(cut(shape, [axis_ring(p, dirn, s0, s1, 0, d_new / 2)]))
        out += 1
    return shape, out


def zadanie5(parts):
    S = base.SCALE
    notes = {}
    w_new = NAKRETKA_M4_S + LUZ_NAKRETKI
    for name in KANALY_NAKRETEK:
        parts[name], n = widen_slots(parts[name], name, KANAL_NAKRETKI_ORYG * S, w_new)
        notes[name] = f'kanał nakrętki {KANAL_NAKRETKI_ORYG * S:.2f} -> {w_new:.2f} (nakrętka M4) x{n}'
    head = LEB_M2 + 2 * LUZ_LBA
    for name, (d_head, d_clear) in M2_LACZENIA.items():
        s, n1 = enlarge_holes(parts[name], name, d_head * S, head, coaxial_with=d_clear * S, min_depth=0.3)
        s, n2 = enlarge_holes(s, name, d_clear * S, PRZELOT_M2, coaxial_with=(head, d_head * S))
        if n1 == 0 or n2 < n1:
            raise RuntimeError(f'{name}: połączenia M2: łby {n1}, przeloty {n2}')
        parts[name] = s
        note = (f'M2: gniazdo łba fi{d_head * S:.2f} -> {head:.2f} (x{n1}), przelot fi{d_clear * S:.2f} -> '
                f'{PRZELOT_M2:.2f} (x{n2})')
        notes[name] = notes[name] + '; ' + note if name in notes else note
    for name, k in WKLADKI_M2.items():
        s, n = enlarge_holes(parts[name], name, WKLADKA_M2_ORYG * S, WKLADKA_M2_OTWOR)
        if n != k:
            raise RuntimeError(f'{name}: otwory pod wkładki M2: {n}, oczekiwano {k}')
        parts[name] = s
        note = f'otwory pod wkładki M2 fi{WKLADKA_M2_ORYG * S:.2f} -> {WKLADKA_M2_OTWOR:.2f} (x{n}, N6)'
        notes[name] = notes[name] + '; ' + note if name in notes else note
    return notes


def nakladka_klapy(shape):
    """Nakładka na płycie 4_przedramie_klapa wokół występu łożyska J5 (patrz KLAPA_NAKLADKA)."""
    wyst = [BRepAdaptor_Surface(f) for f in faces(shape)]
    wyst = [(a, f) for a, f in zip(wyst, faces(shape)) if a.GetType() == GeomAbs_Cylinder and not is_hole(f)
            and abs(2 * a.Cylinder().Radius() - 10.0 * base.SCALE) < 0.03
            and abs(a.Cylinder().Axis().Direction().X()) > 0.999]
    if len(wyst) != 1:
        raise RuntimeError(f'4_przedramie_klapa: występ łożyska J5: {len(wyst)} ścian')
    a, f = wyst[0]
    b = Bnd_Box()
    BRepBndLib.Add_s(f, b)
    x0 = b.CornerMin().X()                      # płyta od środka (nasada występu)
    c = a.Cylinder().Axis().Location()
    y0, z0 = c.Y(), c.Z()
    t, r, zd = KLAPA_NAKLADKA, KLAPA_NAKLADKA_R, KLAPA_NAKLADKA_DOL
    xa = x0 - 0.1                               # zachodzi 0,1 mm w płytę
    prof = [(xa, zd), (x0 + t, zd + t + 0.1), (x0 + t, z0), (xa, z0)]
    w = BRepBuilderAPI_MakeWire()
    for p, q in zip(prof, prof[1:] + prof[:1]):
        w.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(p[0], y0 - r, p[1]), gp_Pnt(q[0], y0 - r, q[1])).Edge())
    prism = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(w.Wire()).Face(), gp_Vec(0, 2 * r, 0)).Shape()
    dysk = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(xa, y0, z0), gp_Dir(1, 0, 0)), r, x0 + t - xa).Shape()
    k, rw = KLAPA_KOLNIERZ, a.Cylinder().Radius()
    stozek = BRepPrimAPI_MakeCone(gp_Ax2(gp_Pnt(x0 + t - 0.1, y0, z0), gp_Dir(1, 0, 0)), rw + k + 0.1, rw,
                                  k + 0.1).Shape()
    v0 = volume(shape)
    s = clean(fuse(fuse(fuse(shape, prism), dysk), stozek))
    return s, f'nakładka {t:.1f} mm na płycie przy J5 (płyta {x0:.2f} -> {x0 + t:.2f}, |y| <= {r:.0f}, ' \
              f'z >= {zd:.1f}) + kołnierz 45° {k:.1f} mm wokół występu, +{(volume(s) - v0) / 1000:.2f} cm3'


def otwor_na_kolek(shape, d_orig, d_otw, gleb):
    """Usuwa drukowany czop Ø d_orig·27/32 (od opory do wolnego końca, z zaokrągleniem końca) i wycina otwór
    nieprzelotowy Ø d_otw na głębokość gleb od opory, w osi czopu."""
    d_old = d_orig * base.SCALE
    p, dirn, v1, v2 = czop_od_opory(shape, d_old)
    # czop (z zaokrągleniem końca) wycięty pierścieniem do r_old + 0,3, od opory do 1 mm za koniec
    shape = clean(cut(shape, [axis_ring(p, dirn, v1, v2 + 1.0, 0.0, d_old / 2 + 0.3)]))
    # otwór: od 1 mm przed oporą (tam już pusto) do gleb w głąb
    shape = one_solid(clean(cut(shape, [axis_ring(p, dirn, v1 - gleb, v1 + 1.0, 0.0, d_otw / 2)])))
    o = along(p, dirn, v1)
    return shape, (f'czop fi{d_old:.2f} x {v2 - v1:.2f} usunięty, otwór na stalowy kołek fi{d_otw:.1f} x '
                   f'{gleb:.0f} mm od opory ({o.X():.2f}, {o.Y():.2f}, {o.Z():.2f})')


def czop_od_opory(shape, d_old):
    """Jedyny czop o średnicy d_old: (punkt osi, kierunek od opory do wolnego końca, s opory, s końca walca)."""
    found = []
    for f in faces(shape):
        a = BRepAdaptor_Surface(f)
        if a.GetType() == GeomAbs_Cylinder and not is_hole(f) and abs(2 * a.Cylinder().Radius() - d_old) < 0.03:
            found.append((a.Cylinder().Axis(), *sorted((a.FirstVParameter(), a.LastVParameter()))))
    if len(found) != 1:
        raise RuntimeError(f'czop fi{d_old:.2f}: znaleziono {len(found)} (oczekiwano 1)')
    ax, v1, v2 = found[0]
    p, dirn = ax.Location(), ax.Direction()
    perp = dirn.Crossed(gp_Dir(1, 0, 0) if abs(dirn.X()) < 0.9 else gp_Dir(0, 1, 0))
    r_old = d_old / 2
    free1 = not inside(shape, along(p, dirn, v1 - 0.05, perp, r_old + 0.2))
    free2 = not inside(shape, along(p, dirn, v2 + 0.05, perp, r_old + 0.2))
    if free1 == free2:
        raise RuntimeError('czop: nie da się ustalić, który koniec jest wolny')
    if free1:                     # oś od nasady w stronę wolnego końca
        dirn, v1, v2 = dirn.Reversed(), -v2, -v1
    return p, dirn, v1, v2


def poglebienie(shape, d, extra):
    """Pogłębia jedyny nieprzelotowy otwór Ø d o extra mm (dno płaskie jak wcześniej)."""
    found = []
    for f in faces(shape):
        a = BRepAdaptor_Surface(f)
        if a.GetType() == GeomAbs_Cylinder and is_hole(f) and abs(2 * a.Cylinder().Radius() - d) < 0.01:
            found.append((a.Cylinder().Axis(), *sorted((a.FirstVParameter(), a.LastVParameter()))))
    if len(found) != 1:
        raise RuntimeError(f'otwór fi{d:.2f}: znaleziono {len(found)} (oczekiwano 1)')
    ax, v1, v2 = found[0]
    p, dirn = ax.Location(), ax.Direction()
    pelny1 = inside(shape, along(p, dirn, v1 - 0.05))
    pelny2 = inside(shape, along(p, dirn, v2 + 0.05))
    if pelny1 == pelny2:
        raise RuntimeError(f'otwór fi{d:.2f}: nie da się ustalić, gdzie jest dno')
    if pelny1:                    # oś od wejścia w stronę dna
        dirn, v1, v2 = dirn.Reversed(), -v2, -v1
    if not inside(shape, along(p, dirn, v2 + extra + 0.5)):
        raise RuntimeError(f'otwór fi{d:.2f}: po pogłębieniu o {extra} przebiłby ściankę')
    shape = one_solid(clean(cut(shape, [axis_ring(p, dirn, v2 - 1.0, v2 + extra, 0.0, d / 2)])))
    return shape, f'otwór fi{d:.2f} pogłębiony {v2 - v1:.2f} -> {v2 - v1 + extra:.2f} mm'


def otwor_nieprzelotowy(shape, d):
    """Jedyny nieprzelotowy otwór Ø d: (punkt na osi, kierunek od wejścia do dna, s wejścia, s dna).
    Otwór może mieć kilka współosiowych ścian walcowych (np. otwór D: część okrągła i łuk przy płasku):
    zakres wzdłuż osi to suma ich zakresów."""
    found = []
    for f in faces(shape):
        a = BRepAdaptor_Surface(f)
        if a.GetType() == GeomAbs_Cylinder and is_hole(f) and abs(2 * a.Cylinder().Radius() - d) < 0.01:
            found.append((a.Cylinder().Axis(), *sorted((a.FirstVParameter(), a.LastVParameter()))))
    if not found:
        raise RuntimeError(f'otwór fi{d:.2f}: nie znaleziono')
    ax, v1, v2 = found[0]
    p, dirn = ax.Location(), ax.Direction()
    for ax_i, a1, a2 in found[1:]:     # pozostałe ściany: muszą leżeć na tej samej osi
        q = ax_i.Location()
        w = gp_Vec(p, q)
        if abs(abs(ax_i.Direction().Dot(dirn)) - 1) > 1e-6 or w.Crossed(gp_Vec(dirn)).Magnitude() > 1e-3:
            raise RuntimeError(f'otwór fi{d:.2f}: znaleziono {len(found)} ściany nie na jednej osi (oczekiwano 1 otwór)')
        sgn = 1.0 if ax_i.Direction().Dot(dirn) > 0 else -1.0
        s0 = w.Dot(gp_Vec(dirn))
        v1, v2 = min(v1, s0 + sgn * a1, s0 + sgn * a2), max(v2, s0 + sgn * a1, s0 + sgn * a2)
    pelny1 = inside(shape, along(p, dirn, v1 - 0.05))
    pelny2 = inside(shape, along(p, dirn, v2 + 0.05))
    if pelny1 == pelny2:
        raise RuntimeError(f'otwór fi{d:.2f}: nie da się ustalić, gdzie jest dno')
    if pelny1:
        dirn, v1, v2 = dirn.Reversed(), -v2, -v1
    return p, dirn, v1, v2


def scianka_wokol_otworu(shape, p, dirn, s, r_otw):
    """Najmniejsza grubość materiału wokół otworu w przekroju prostopadłym do osi w s: odległość krawędzi otworu
    (krawędzie przekroju do r_otw od osi) od pozostałych krawędzi przekroju."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pln
    from OCP.TopAbs import TopAbs_EDGE
    o = along(p, dirn, s)
    sec = BRepAlgoAPI_Section(shape, gp_Pln(o, dirn))
    sec.Build()
    b = BRep_Builder()
    otw, reszta = TopoDS_Compound(), TopoDS_Compound()
    b.MakeCompound(otw)
    b.MakeCompound(reszta)
    n_otw = n_reszta = 0
    ex = TopExp_Explorer(sec.Shape(), TopAbs_EDGE)
    while ex.More():
        e = TopoDS.Edge(ex.Current())
        c = BRepAdaptor_Curve(e)
        m = c.Value((c.FirstParameter() + c.LastParameter()) / 2)
        r = gp_Vec(o, m).Crossed(gp_Vec(dirn)).Magnitude()
        if r <= r_otw + 0.01:
            b.Add(otw, e)
            n_otw += 1
        else:
            b.Add(reszta, e)
            n_reszta += 1
        ex.Next()
    if not n_otw or not n_reszta:
        raise RuntimeError(f'przekrój w s = {s:.2f}: brak krawędzi otworu albo obrysu')
    dist = BRepExtrema_DistShapeShape(otw, reszta)
    return dist.Value()


def otwor_d(shape, d, plaski, dl_plaska):
    """Otwór D: w nieprzelotowy otwór Ø d dokłada materiał poza cięciwą w odległości plaski od przeciwnej strony
    otworu (płask), od dna na długości dl_plaska (bliżej wejścia otwór zostaje okrągły). Zwraca też najmniejszą
    ściankę piasty z przekrojów co 1 mm."""
    p, dirn, v1_otw, v2 = otwor_nieprzelotowy(shape, d)
    if not 0 < dl_plaska <= v2 - v1_otw:
        raise RuntimeError(f'płask {dl_plaska} mm nie mieści się w otworze głębokości {v2 - v1_otw:.2f} mm')
    v1 = v2 - dl_plaska                 # początek płaska (s od osi otworu)
    r = d / 2
    c = plaski - r                      # odległość płaska od osi
    if not 0 < c < r:
        raise RuntimeError(f'płask {plaski} nie pasuje do otworu fi{d}')
    v0 = volume(shape)
    # wycinek koła (poza cięciwą) jako pryzmat od początku płaska do 0,5 mm za dnem (tam pełny materiał); walec r + 0,05,
    # żeby łuk wycinka wchodził w ściankę otworu zamiast się z nią pokrywać
    perp = dirn.Crossed(gp_Dir(1, 0, 0) if abs(dirn.X()) < 0.9 else gp_Dir(0, 1, 0))
    side = dirn.Crossed(perp)
    o = along(p, dirn, v1)
    corner = gp_Pnt(o.X() + perp.X() * c - side.X() * (r + 1), o.Y() + perp.Y() * c - side.Y() * (r + 1),
                    o.Z() + perp.Z() * c - side.Z() * (r + 1))
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    box = BRepPrimAPI_MakeBox(gp_Ax2(corner, dirn, perp), r + 1 - c, 2 * (r + 1), v2 - v1 + 0.5).Shape()
    walec = BRepPrimAPI_MakeCylinder(gp_Ax2(o, dirn), r + 0.05, v2 - v1 + 0.5).Shape()
    seg = BRepAlgoAPI_Common(box, walec).Shape()
    shape = one_solid(clean(fuse(shape, seg)))
    dv = volume(shape) - v0
    pole = r * r * math.acos(c / r) - c * math.sqrt(r * r - c * c)
    if abs(dv - pole * (v2 - v1)) > 0.5:
        raise RuntimeError(f'otwór D: przyrost objętości {dv:.2f} mm3 zamiast {pole * (v2 - v1):.2f}')
    gleb = v2 - v1_otw
    ss = [0.3] + [float(k) for k in range(1, int(gleb))] + [gleb - 0.3]
    ss += [v1 - v1_otw - 0.3, v1 - v1_otw + 0.3]   # tuż przed i tuż za początkiem płaska
    sc = min(scianka_wokol_otworu(shape, p, dirn, v1_otw + s, r) for s in ss)
    if sc < SCIANKA_PIASTY_MIN:
        raise RuntimeError(f'otwór D: ścianka piasty {sc:.2f} mm < {SCIANKA_PIASTY_MIN} mm')
    return shape, (f'otwór D: fi{d:.2f} z płaskiem na {plaski:.2f} (płask {c:.3f} mm od osi) od dna na długości '
                   f'{dl_plaska:.2f} mm (okrągły pierwsze {v1 - v1_otw:.2f} mm z {gleb:.2f} mm), +{dv:.1f} mm3; '
                   f'najcieńsza ścianka piasty w przekrojach co 1 mm: {sc:.2f} mm')


def zadanie6(parts):
    """Wzmocnienia po MES i złożeniu z zakupami: nakładka klapy przedramienia przy J5, stalowy kołek zamiast
    czopu stojaka, głębszy otwór na wał osi 4 z płaskiem (otwór D)."""
    notes = {}
    parts['4_przedramie_klapa'], notes['4_przedramie_klapa'] = nakladka_klapy(parts['4_przedramie_klapa'])
    for name, (d_orig, d_otw, gleb) in KOLEK_STALOWY.items():
        parts[name], notes[name] = otwor_na_kolek(parts[name], d_orig, d_otw, gleb)
    for name, (d, extra) in POGLEBIENIE_OTWORU.items():
        parts[name], notes[name] = poglebienie(parts[name], d, extra)
    for name, d in OTWOR_D.items():   # po pogłębieniu: płask na całej głębokości
        parts[name], note = otwor_d(parts[name], d, PLASKI_WALU_D + LUZ_PLASKA,
                                    DNO_OTWORU_OD_KOLNIERZA - POCZATEK_PLASKA_OD_KOLNIERZA)
        notes[name] = notes[name] + '; ' + note if name in notes else note
    return notes


# ---------------------------------------------------------------------------
# Zadanie 7: rozstawy osi pod paski zamknięte
# ---------------------------------------------------------------------------
def os_kola(name):
    """Punkt na osi koła zębatego w złożeniu (środek wieńca)."""
    return gp_Pnt(*pasmo_zebow(name)[0])


def uklad_czlonu(p, q, z):
    """Położenie złożenie -> układ członu: początek p, X (s) w stronę q, Z = kierunek z (oś kół), Y (t) w poprzek."""
    t = gp_Trsf()
    t.SetTransformation(gp_Ax3(p, z, gp_Dir(gp_Vec(p, q))))
    return t


def uklad_czesci(name, u):
    """Położenie część -> układ członu u, z osiami dokładnie wzdłuż osi pliku części. Oś w złożeniu oryginału bywa
    odchylona od osi części o tysięczne stopnia: przesuwanie wzdłuż niej zostawiało na cięciu mikrostopień."""
    tr = u.Multiplied(polozenie(name))
    m = [[tr.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)]
    r = [[float(round(x)) for x in w] for w in m]
    if max(abs(a - b) for v, w in zip(m, r) for a, b in zip(v, w)) > 1e-3:
        raise RuntimeError(f'{name}: osie części nie leżą wzdłuż członu')
    o = gp_Pnt(0, 0, 0).Transformed(tr.Inverted())      # początek układu członu we współrzędnych części
    o = (o.X(), o.Y(), o.Z())
    out = gp_Trsf()
    out.SetValues(*(x for w in r for x in (*w, -sum(a * b for a, b in zip(w, o)))))
    return out


def osie_otworow(shape, tr, d, tol=0.02):
    """Osie otworów Ø d równoległych do Z układu tr: lista (s, t) bez powtórzeń."""
    out = []
    for a, b in konce_otworow(shape, d):
        a, b = a.Transformed(tr), b.Transformed(tr)
        if math.hypot(a.X() - b.X(), a.Y() - b.Y()) < 1e-3 \
                and all(math.dist(o, (a.X(), a.Y())) > tol for o in out):
            out.append((a.X(), a.Y()))
    return out


def skrzynka(tr, s0, s1, t0, t1, z0, z1):
    """Prostopadłościan podany w układzie członu, przeniesiony do układu części (tr: część -> układ członu)."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    box = BRepPrimAPI_MakeBox(gp_Pnt(s0, t0, z0), gp_Pnt(s1, t1, z1)).Shape()
    return BRepBuilderAPI_Transform(box, tr.Inverted(), True).Shape()


def przesuniety(shape, tr, d):
    """Kopia bryły przesunięta o d w stronę początku układu członu (wzdłuż -s)."""
    t = gp_Trsf()
    t.SetTranslation(gp_Vec(-d, 0, 0).Transformed(tr.Inverted()))
    return BRepBuilderAPI_Transform(shape, t, True).Shape()


def clean_bez_kul(shape):
    """Jak clean, ale nie scala kieszeni bieżni: scalone sfery psuły bryłę po zapisie do STEP (patrz repocket)."""
    from OCP.TopAbs import TopAbs_EDGE
    u = ShapeUpgrade_UnifySameDomain(shape, True, True, False)
    for f in faces(shape):
        if BRepAdaptor_Surface(f).GetType() == GeomAbs_Sphere:
            ex = TopExp_Explorer(f, TopAbs_EDGE)
            while ex.More():
                u.KeepShape(ex.Current())
                ex.Next()
    u.Build()
    return one_solid(u.Shape())


def wspolna(a, b):
    return BRepAlgoAPI_Common(a, b).Shape()


def ten_sam_przekroj(shape, tr, s0, s1, t0, t1, z0, z1, name):
    """Sprawdza, że plasterki 0,1 mm przy s0 i s1 mają tę samą objętość i środek (przekrój się zgadza)."""
    w = []
    for s in (s0, s1):
        g = GProp_GProps()
        BRepGProp.VolumeProperties_s(wspolna(shape, skrzynka(tr, s - 0.05, s + 0.05, t0, t1, z0, z1)), g)
        c = g.CentreOfMass().Transformed(tr)
        w.append((g.Mass(), c.X() - s, c.Y(), c.Z()))
    if w[0][0] < 0.1 or max(abs(a - b) for a, b in zip(*w)) > 2e-3:
        raise RuntimeError(f'{name}: przekroje w s = {s0:.2f} i {s1:.2f} są różne: {w}')


def skroc(shape, name, tr, pasy, d):
    """Usuwa z każdego pasa (t0, t1, s cięcia) odcinek długości d i dosuwa resztę do osi (s maleje)."""
    v0, ubytek, kawalki, big = volume(shape), 0.0, [], 300.0
    for t0, t1, s in pasy:
        ten_sam_przekroj(shape, tr, s, s + d, t0, t1, -big, big, name)
        ubytek += volume(wspolna(shape, skrzynka(tr, s, s + d, t0, t1, -big, big)))
        kawalki.append(wspolna(shape, skrzynka(tr, -big, s, t0, t1, -big, big)))
        kawalki.append(przesuniety(wspolna(shape, skrzynka(tr, s + d, big, t0, t1, -big, big)), tr, d))
    wynik = clean(fuse_many(kawalki[0], kawalki[1:]))
    if abs(v0 - ubytek - volume(wynik)) > 0.05:
        raise RuntimeError(f'{name}: po skróceniu V = {volume(wynik):.2f} zamiast {v0 - ubytek:.2f} mm3')
    return wynik


def przesun_rdzen(shape, name, tr, rdzen, d):
    """Przesuwa środkowy odcinek części o d w stronę osi s = 0. Z przodu znika d stałego przekroju, z tyłu zostaje
    d oryginału (musi mieć ten sam przekrój, co koniec przesuwanego odcinka)."""
    tm, (z0, z1), sa, sb = rdzen
    ten_sam_przekroj(shape, tr, sb - d, sb, -tm, tm, z0, z1, name)
    v0 = volume(shape)
    ubytek = volume(wspolna(shape, skrzynka(tr, sa, sa + d, -tm, tm, z0, z1)))
    przyrost = volume(wspolna(shape, skrzynka(tr, sb - d, sb, -tm, tm, z0, z1)))
    srodek = przesuniety(wspolna(shape, skrzynka(tr, sa + d, sb, -tm, tm, z0, z1)), tr, d)
    wynik = clean_bez_kul(fuse(cut(shape, [skrzynka(tr, sa, sb - d, -tm, tm, z0, z1)]), srodek))
    if abs(v0 - ubytek + przyrost - volume(wynik)) > 0.05:
        raise RuntimeError(f'{name}: po przesunięciu V = {volume(wynik):.2f} zamiast {v0 - ubytek + przyrost:.2f} mm3')
    return wynik


def plaszczyzny_s(shape, tr, s, tol=0.05):
    """Płaskie ściany prostopadłe do osi członu blisko s: lista (s, t0, t1, z0, z1, normalna +1/-1, ściana)."""
    out = []
    for f in faces(shape):
        a = BRepAdaptor_Surface(f)
        if a.GetType() != GeomAbs_Plane or abs(a.Plane().Axis().Direction().Transformed(tr).X()) < 0.99999:
            continue
        p, n = gp_Pnt(), gp_Vec()
        BRepGProp_Face(f).Normal((a.FirstUParameter() + a.LastUParameter()) / 2,
                                 (a.FirstVParameter() + a.LastVParameter()) / 2, p, n)
        p = p.Transformed(tr)
        if abs(p.X() - s) < tol:
            b = Bnd_Box()
            BRepBndLib.AddOptimal_s(BRepBuilderAPI_Transform(f, tr, True).Shape(), b, False, False)
            q, r = b.CornerMin(), b.CornerMax()
            out.append((p.X(), q.Y(), r.Y(), q.Z(), r.Z(), 1.0 if n.Transformed(tr).X() > 0 else -1.0, f))
    return out


def przedluz_wneke_silnika(shape, name, tr, wneka, d):
    """Wnęka na korpus silnika po przesunięciu o d wchodzi w lity początek części: wycina brakujący odcinek.
    wneka: przednia ściana wnęki przed przesunięciem (z plaszczyzny_s). Zwraca (bryła, s tej ściany po zmianie)."""
    v0 = volume(shape)
    # narzędzie ze ściany wnęki, a nie z jej wymiarów: boki leżą wtedy dokładnie w płaszczyznach wnęki
    narz = BRepPrimAPI_MakePrism(wneka[6], gp_Vec(-d, 0, 0).Transformed(tr.Inverted())).Shape()
    ubytek = volume(wspolna(shape, narz))
    wynik = clean_bez_kul(cut(shape, [narz]))
    if ubytek < 1.0 or abs(v0 - ubytek - volume(wynik)) > 0.05:
        raise RuntimeError(f'{name}: wnęka silnika: ubytek {v0 - volume(wynik):.2f} zamiast {ubytek:.2f} mm3')
    return wynik, wneka[0] - d


def porownaj_otwory(stara, nowa, name, tr, d, ile_przesunietych):
    """Każdy otwór ma tę samą oś i średnicę co przed zmianą albo jest przesunięty dokładnie o d wzdłuż członu."""
    def otwory(shape):
        out = []
        for f in faces(shape):
            a = BRepAdaptor_Surface(f)
            if a.GetType() != GeomAbs_Cylinder or not is_hole(f) or 2 * a.Cylinder().Radius() > 26.0:
                continue
            ax = a.Cylinder().Axis().Transformed(tr)
            k = gp_Vec(ax.Direction())
            o = gp_Vec(ax.Location().X(), ax.Location().Y(), ax.Location().Z())
            o = o - k * o.Dot(k)
            w = (2 * a.Cylinder().Radius(), o.X(), o.Y(), o.Z(), abs(k.X()), abs(k.Y()), abs(k.Z()))
            if all(math.dist(w, q) > 0.01 for q in out):
                out.append(w)
        return out
    a, b = otwory(stara), otwory(nowa)
    stoi = [w for w in a if any(math.dist(w, q) < 0.002 for q in b)]
    jedzie = [w for w in a if w not in stoi
              and any(math.dist((w[0], w[1] - d) + w[2:], q) < 0.002 for q in b)]
    if len(stoi) + len(jedzie) != len(a) or len(b) != len(a) or len(jedzie) != ile_przesunietych:
        raise RuntimeError(f'{name}: otwory: było {len(a)}, jest {len(b)}, bez zmian {len(stoi)}, przesunięte o {d:.3f}: '
                           f'{len(jedzie)} (oczekiwano {ile_przesunietych})')
    return f'osie otworów: {len(stoi)} bez zmian, {len(jedzie)} przesunięte o {d:.3f}'


def przesuniecie_os1():
    """O ile silnik osi 1 przysuwa się do osi J1: rozstaw w oryginale (27/32) minus ROZSTAW_OS1. Kierunek: +y."""
    if 'os1' not in _PRZESUNIECIA:
        fcstd, body, _ = base.PARTS[CZESC_SILNIKA_OS1]
        raw = base.scaled(base.load(fcstd, body).Located(TopLoc_Location()))
        (a, _), = konce_otworow(raw, 30.0 * base.SCALE)      # otwór na czop silnika, w oryginale Ø30
        a, o = a.Transformed(polozenie_oryginalu(CZESC_SILNIKA_OS1)), os_kola('1_zebatka_108')
        if abs(a.X() - o.X()) > 0.01 or a.Y() > o.Y():
            raise RuntimeError('silnik osi 1 nie leży na prostej x = 0 po stronie -y')
        _PRZESUNIECIA['os1'] = math.hypot(a.X() - o.X(), a.Y() - o.Y()) - ROZSTAW_OS1
    return _PRZESUNIECIA['os1']


_PRZESUNIECIA = {}


def os_kola_posredniego(klapa, tr_klapy):
    """Oś koła pośredniego osi 3 z czopu Ø(7 - LUZ_CZOPU) w 3_ramie_klapa, w układzie tr_klapy."""
    osie = []
    for f in faces(klapa):
        a = BRepAdaptor_Surface(f)
        if a.GetType() == GeomAbs_Cylinder and abs(2 * a.Cylinder().Radius() - (LOZYSKO_607_d - LUZ_CZOPU)) < 0.01 \
                and not is_hole(f):
            osie.append(a.Cylinder().Axis().Location().Transformed(tr_klapy))
    if len(osie) != 1:
        raise RuntimeError(f'3_ramie_klapa: {len(osie)} czopów koła pośredniego zamiast 1')
    return osie[0]


def silnik_i_wneka(shape, name, tr, d_czopu, s_wneki):
    """(s osi silnika, przednia ściana wnęki z plaszczyzny_s); silnik ma leżeć na linii t = 0."""
    os_s = osie_otworow(shape, tr, d_czopu)
    wn = [w for w in plaszczyzny_s(shape, tr, s_wneki) if w[5] > 0 and w[2] - w[1] > 30.0]
    if len(os_s) != 1 or abs(os_s[0][1]) > 0.01 or len(wn) != 1:
        raise RuntimeError(f'{name}: silnik {os_s}, wnęka {wn}')
    return os_s[0][0], wn[0]


def zadanie7(parts):
    """Silniki osi 1 i 5 oraz koło pośrednie z silnikiem osi 3 w rozstawach pod paski zamknięte (ROZSTAW_*)."""
    notes = {}
    j1, j2, j3, j5 = (os_kola(n) for n in ('1_zebatka_108', '2_zebatka_108', '3_zebatka_54', '5_zebatka_54'))

    # --- oś 1: podstawa silnika i nakładka krótsze, płytka silnika jedzie w złożeniu (polozenie) ---
    d1 = przesuniecie_os1()
    u1 = uklad_czlonu(gp_Pnt(j1.X(), j1.Y(), 0), gp_Pnt(j1.X(), j1.Y() - 100, 0), gp_Dir(0, 0, 1))
    for name, pasy in CIECIA_OS1.items():
        stara, tr = parts[name], uklad_czesci(name, u1)
        parts[name] = skroc(stara, name, tr, pasy, d1)
        # podstawa: 3 pary otworów wkładek; nakładka: 2 śruby (przelot i łeb) i 1 z 2 otworów Ø3,54
        op = porownaj_otwory(stara, parts[name], name, tr, d1, {'1_podstawa_silnik_dol': 6}.get(name, 5))
        notes[name] = f'krótsza o {d1:.3f} (rozstaw osi 1 {ROZSTAW_OS1 + d1:.3f} -> {ROZSTAW_OS1}); {op}'

    # --- oś 3: koło pośrednie i silnik w stronę barku ---
    p2, p3 = gp_Pnt(0, j2.Y(), j2.Z()), gp_Pnt(0, j3.Y(), j3.Z())
    u3, l3 = uklad_czlonu(p2, p3, gp_Dir(1, 0, 0)), p2.Distance(p3)
    tr = {n: uklad_czesci(n, u3) for n in RDZEN_OS3}
    pos = os_kola_posredniego(parts['3_ramie_klapa'], tr['3_ramie_klapa'])
    if abs(pos.Y()) > 0.01:
        raise RuntimeError(f'koło pośrednie {pos.Y():.3f} mm od prostej J2-J3')
    d3 = ROZSTAW_OS3_ST2 - (l3 - pos.X())        # o tyle koło ma się oddalić od łokcia, czyli zbliżyć do barku
    name = '3_ramie_glowne'
    stara = parts[name]
    s_sil, wneka = silnik_i_wneka(stara, name, tr[name], 30.0 * base.SCALE, 54.0 * base.SCALE)
    przod = min(w[0] for w in plaszczyzny_s(stara, tr[name], 46.0 * base.SCALE))
    blok = min(w[0] for w in plaszczyzny_s(stara, tr[name], RDZEN_OS3[name][2]))
    rdzen = RDZEN_OS3[name][:2] + (blok,) + RDZEN_OS3[name][3:]
    s = przesun_rdzen(stara, name, tr[name], rdzen, d3)
    s, s_wn = przedluz_wneke_silnika(s, name, tr[name], wneka, d3)
    # przesuwają się: 4 śruby i czop silnika, oś koła pośredniego, 4 końce szczelin stopnia 1 (po 2 średnice)
    op = porownaj_otwory(stara, s, name, tr[name], d3, 4 + 1 + 1 + 8)
    # łby 2 śrub silnika bliższych barku zachodziłyby na lity blok: kanał od strony podziału ramienia aż do łba
    r_kan = LEB_M3 / 2 + LUZ_KANALU_LBA
    bliskie = [o for o in osie_otworow(s, tr[name], 3.40) if o[0] < s_sil - d3]
    z_lba = min(b.Transformed(tr[name]).Z() for o in konce_otworow(s, 3.40) for b in o)
    if len(bliskie) != 2:
        raise RuntimeError(f'{name}: {len(bliskie)} śrub silnika po stronie barku zamiast 2')
    v0, kanaly = volume(s), []
    for a, b in bliskie:
        walec = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(a, b, -1.0), gp_Dir(0, 0, 1)), r_kan, z_lba + 1.0).Shape()
        kanaly.append(BRepBuilderAPI_Transform(walec, tr[name].Inverted(), True).Shape())
    ubytek = sum(volume(wspolna(s, k)) for k in kanaly)
    s = one_solid(clean(cut(s, kanaly)))
    if min(volume(wspolna(s, k)) for k in kanaly) < -1e-3 or max(volume(wspolna(s, k)) for k in kanaly) > 1e-3 \
            or ubytek < 1.0 or abs(v0 - ubytek - volume(s)) > 0.05:
        raise RuntimeError(f'{name}: kanały łbów: ubytek {v0 - volume(s):.2f} zamiast {ubytek:.2f} mm3')
    sciana_kan = bliskie[0][0] - r_kan - przod
    # ścianki: wnęka i kanał do czoła przy 2_zebatka_108, wnęka i kanał do śrub M3 (Ø3,88 wzdłuż ramienia)
    sruby = [(a.Transformed(tr[name]).Y(), a.Transformed(tr[name]).Z()) for a, _ in konce_otworow(s, 4.6 * base.SCALE)]
    do_sruby = min(min(math.hypot(max(abs(t) - wneka[2], 0), max(wneka[3] - z, 0)),
                       abs(abs(t) - abs(bliskie[0][1])) - r_kan) for t, z in sruby) - 2.3 * base.SCALE
    if len(sruby) != 2 or min(s_wn - przod, sciana_kan) < SCIANKA_MIN or do_sruby < SCIANKA_SRUBY_BARKU:
        raise RuntimeError(f'{name}: ścianki przy barku: {s_wn - przod:.2f}, {sciana_kan:.2f}, do śruby M3 {do_sruby:.2f}')
    parts[name] = s
    notes[name] = (f'silnik i koło pośrednie o {d3:.3f} w stronę barku (stopień 2: {ROZSTAW_OS3_ST2 - d3:.3f} -> '
                   f'{ROZSTAW_OS3_ST2}, stopień 1: {pos.X() - s_sil:.3f}); 2 kanały Ø{2 * r_kan:.1f} na łby śrub silnika '
                   f'({v0 - volume(s):.1f} mm3); ścianka wnęka-czoło {s_wn - przod:.2f}, kanał-czoło {sciana_kan:.2f}, '
                   f'wnęka/kanał-śruba M3 {do_sruby:.2f}; {op}')
    name = '3_ramie_klapa'
    stara = parts[name]
    parts[name] = przesun_rdzen(stara, name, tr[name], RDZEN_OS3[name], d3)
    pos2 = os_kola_posredniego(parts[name], tr[name])
    if abs(l3 - pos2.X() - ROZSTAW_OS3_ST2) > 1e-3 or abs(pos2.Y()) > 0.01:
        raise RuntimeError(f'koło pośrednie wyszło {l3 - pos2.X():.3f} od J3')
    notes[name] = (f'czop koła pośredniego o {d3:.3f} w stronę barku; '
                   + porownaj_otwory(stara, parts[name], name, tr[name], d3, 0))

    # --- oś 5: silnik w stronę łokcia ---
    name = '4_przedramie_silnik'
    p3, p5 = gp_Pnt(j5.X(), j3.Y(), j3.Z()), gp_Pnt(j5.X(), j5.Y(), j5.Z())
    u5 = uklad_czesci(name, uklad_czlonu(p3, p5, gp_Dir(1, 0, 0)))
    stara = parts[name]
    s_sil, wneka = silnik_i_wneka(stara, name, u5, base.PILOT[25.0][0], 54.0 * base.SCALE)
    d5 = ROZSTAW_OS5 - (p3.Distance(p5) - s_sil)
    przod = min(w[0] for w in plaszczyzny_s(stara, u5, 46.0 * base.SCALE))
    blok = min(w[0] for w in plaszczyzny_s(stara, u5, RDZEN_OS5[name][2]))
    rdzen = RDZEN_OS5[name][:2] + (blok,) + RDZEN_OS5[name][3:]
    s = przesun_rdzen(stara, name, u5, rdzen, d5)
    s, s_wn = przedluz_wneke_silnika(s, name, u5, wneka, d5)
    # najcieńsza ścianka: od wnęki do kieszeni kulek na czole (kula KULKA_D / 2 + LUZ_KULKI)
    dno = max(a.Sphere().Location().Transformed(u5).X() + a.Sphere().Radius()
              for a in (BRepAdaptor_Surface(f) for f in faces(s)) if a.GetType() == GeomAbs_Sphere)
    leb = min(o[0] for o in osie_otworow(s, u5, 3.40)) - LEB_M3 / 2 - blok
    if s_wn - dno < SCIANKA_MIN or leb < LUZ_KANALU_LBA:
        raise RuntimeError(f'{name}: ścianka wnęka-kieszeń kulki {s_wn - dno:.2f}, luz łba śruby silnika {leb:.2f}')
    parts[name] = s
    op = porownaj_otwory(stara, s, name, u5, d5, 4 + 1 + 8)
    notes[name] = (f'silnik i szczeliny napinacza o {d5:.3f} w stronę łokcia (rozstaw {ROZSTAW_OS5 - d5:.3f} -> '
                   f'{ROZSTAW_OS5}); ścianka wnęka-czoło {s_wn - przod:.2f}, wnęka-kieszeń kulki {s_wn - dno:.2f}, luz łba '
                   f'śruby silnika do czoła {leb:.2f}; {op}')
    return notes


# ---------------------------------------------------------------------------
# Zadanie 8: otwory pod wkładki, gniazda łbów, ścianki
# ---------------------------------------------------------------------------
def scal(shape):
    """Scalenie ścian bez psucia kieszeni bieżni (patrz clean_bez_kul)."""
    kule = any(BRepAdaptor_Surface(f).GetType() == GeomAbs_Sphere for f in faces(shape))
    return clean_bez_kul(shape) if kule else clean(shape)


def otwory_z_dnem(shape, d, przeloty=False):
    """Otwory Ø d z dnem (także dno z mniejszym otworem w środku, np. gniazdo łba): lista (punkt osi, kierunek od
    wejścia do dna, s wejścia, s dna). Wycinków walca (szczeliny napinaczy) nie zwraca, przeloty tylko na żądanie."""
    grupy = []
    for f in faces(shape):
        a = BRepAdaptor_Surface(f)
        if a.GetType() != GeomAbs_Cylinder or abs(2 * a.Cylinder().Radius() - d) > 0.02 or not is_hole(f):
            continue
        ax = a.Cylinder().Axis()
        s = [gp_Vec(ax.Location(), v).Dot(gp_Vec(ax.Direction())) for v in vertices(f)]
        for g in grupy:
            p, k = g[0], gp_Vec(g[1])
            w = gp_Vec(p, ax.Location())
            if abs(k.Dot(gp_Vec(ax.Direction()))) > 0.99999 and w.Crossed(k).Magnitude() < 0.01:
                zn = 1.0 if k.Dot(gp_Vec(ax.Direction())) > 0 else -1.0
                g[2] += [w.Dot(k) + zn * q for q in s]
                break
        else:
            grupy.append([ax.Location(), ax.Direction(), s])
    out = []
    for p, k, s in grupy:
        s0, s1, r = min(s), max(s), d / 2
        u = k.Crossed(gp_Dir(1, 0, 0) if abs(k.X()) < 0.9 else gp_Dir(0, 1, 0))
        v = k.Crossed(u)
        kier = [gp_Dir(gp_Vec(u) * math.cos(t) + gp_Vec(v) * math.sin(t)) for t in (i * math.pi / 6 for i in range(12))]

        def pelne(s_, r_):
            return sum(inside(shape, along(p, k, s_, q, r_)) for q in kier)
        if max(pelne(s0 + x * (s1 - s0), r + 0.005) for x in (0.6, 0.9, 0.4, 0.1)) < 12:
            continue                                   # nie cały walec dookoła
        dno0, dno1 = pelne(s0 - 0.05, r - 0.15) >= 11, pelne(s1 + 0.05, r - 0.15) >= 11
        if dno0 != dno1:
            out.append((p, k, s0, s1) if dno1 else (p, k.Reversed(), -s1, -s0))
        elif przeloty and not dno0:
            out.append((p, k, s0, s1))
    return out


def walec_osi(p, dirn, s0, s1, r):
    return axis_ring(p, dirn, s0, s1, 0, r)


def nadlew(p, dirn, s0, s1, r0, r1=None, stozek=True):
    """Walec R r0 wzdłuż osi otworu od s0 do s1, za nim stożek 45° schodzący do r1 (nawis na wydruku, brak ostrego progu)."""
    w = walec_osi(p, dirn, s0, s1, r0)
    r1 = r0 / 4 if r1 is None else r1
    if not stozek:
        return w
    return fuse(w, BRepPrimAPI_MakeCone(gp_Ax2(along(p, dirn, s1), dirn), r0, r1, r0 - r1).Shape())


def pudelko(x0, x1, y0, y1, z0, z1):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    return BRepPrimAPI_MakeBox(gp_Pnt(x0, y0, z0), gp_Pnt(x1, y1, z1)).Shape()


def dodaj(shape, name, tools):
    """Dokłada bryły i sprawdza, że objętość urosła tyle, ile wystawało poza część (tools nie mogą na siebie zachodzić)."""
    v0 = volume(shape)
    ma_dojsc = sum(volume(t) - volume(wspolna(shape, t)) for t in tools)
    shape = one_solid(fuse_many(shape, tools))
    if abs(volume(shape) - v0 - ma_dojsc) > 0.05 + 5e-4 * ma_dojsc:      # człon względny: dokładność całkowania
        raise RuntimeError(f'{name}: doszło {volume(shape) - v0:.2f} mm3 zamiast {ma_dojsc:.2f}')
    return shape


def wytnij(shape, name, tools):
    """Odejmuje bryły i sprawdza ubytek objętości oraz to, że po cięciu nic w tych miejscach nie zostało."""
    v0 = volume(shape)
    ubytek = sum(volume(wspolna(shape, t)) for t in tools)
    shape = one_solid(cut(shape, tools))
    zostalo = max(volume(wspolna(shape, t)) for t in tools)
    if ubytek < 0.05 or abs(v0 - ubytek - volume(shape)) > 0.05 or zostalo > 1e-3:
        raise RuntimeError(f'{name}: ubyło {v0 - volume(shape):.2f} mm3 zamiast {ubytek:.2f}, zostało {zostalo:.3f}')
    return shape


def najcienszej(shape, otwory, r):
    """Najmniejsza ścianka wokół otworów o promieniu r: przekroje co PRZEKROJE_CO, od wejścia do dna. Mierzy na wycinku
    wokół otworu, więc wynik jest ograniczony do 6 mm."""
    wynik = 99.0
    for p, k, s0, s1 in otwory:
        wycinek = wspolna(shape, walec_osi(p, k, s0, s1, r + 6.0))
        n = max(2, math.ceil((s1 - s0) / PRZEKROJE_CO))
        wynik = min([wynik] + [scianka_wokol_otworu(wycinek, p, k, s0 + (s1 - s0) * (i + 0.5) / n, r) for i in range(n)])
    return wynik


def wymagaj(name, opis, sciana, minimum):
    """Zatrzymuje skrypt, gdy ścianka jest cieńsza od wymaganej (albo od przyjętego, nazwanego wyjątku)."""
    if sciana < minimum - 0.005:
        raise RuntimeError(f'{name}: {opis}: ścianka {sciana:.2f}, wymagane {minimum:.2f}')


def policz(name, otwory, ile, opis):
    if len(otwory) != ile:
        raise RuntimeError(f'{name}: {opis}: {len(otwory)} otworów zamiast {ile}')
    return otwory


def wkladki_m25(shape, name, d_orig, ile):
    """Otwory pod wkładki M2,5 Ø d_orig·27/32 -> WKLADKA_M25_OTWOR. 4_przejscie_lokiec dostaje nadlewy: ścianka
    WKLADKA_M25_SCIANKA. Nadlew nie wychodzi na czoło pod 4_przejscie_nakladka, więc tam ścianka zależy od tego czoła."""
    d_old, d = d_orig * base.SCALE, WKLADKA_M25_OTWOR
    otw = policz(name, otwory_z_dnem(shape, d_old), ile, f'wkładki M2,5 fi{d_old:.2f}')
    przed = najcienszej(shape, otw, d_old / 2)
    if name == '4_przejscie_lokiec':
        r = d / 2 + WKLADKA_M25_SCIANKA + ZAPAS_SCIANKI
        gora = max(v.Z() for v in vertices(shape))          # czoło pod 4_przejscie_nakladka
        for p, k, s0, s1 in otw:
            shape = dodaj(shape, name, [cut(nadlew(p, k, s0, s1 + 0.5, r), [pudelko(-99, 99, -99, 99, gora, 99)])])
    shape = scal(wytnij(shape, name, [walec_osi(p, k, s0 - 0.3, s1, d / 2) for p, k, s0, s1 in otw]))
    scianki = sorted(najcienszej(shape, [o], d / 2) for o in otw)
    ile_wyj, przyjeta, blokuje = WKLADKA_M25_WYJATKI.get(name, (0, 0.0, ''))
    for i, sc in enumerate(scianki):
        wymagaj(name, 'wkładka M2,5', sc, przyjeta if i < ile_wyj else WKLADKA_M25_SCIANKA)
    po = scianki[0]
    if ile_wyj:
        po_opis = f', wyjątek ({blokuje}, x{ile_wyj}), pozostałe {scianki[ile_wyj]:.2f}'
    else:
        po_opis = ''
    return shape, f'wkładki M2,5: fi{d_old:.2f} -> {d:.2f} (x{ile}), ścianka {przed:.2f} -> {po:.2f}{po_opis}'


def uszy_zebatki54(shape, name):
    """4 otwory wkładek M2,5 w uszach: Ø4, rozstaw wzdłuż osi koła (Z) ZEBATKA54_ROZSTAW, uszy grubsze do środka."""
    d_old, d = 4.0 * base.SCALE, WKLADKA_M25_OTWOR
    otw = policz(name, otwory_z_dnem(shape, d_old), 4, 'wkładki M2,5 w uszach')
    xs = [along(p, k, s0) for p, k, s0, _ in otw]           # środki otworów na czole pod 6_trzymacz_serwa
    zs = sorted({round(q.Z(), 3) for q in xs})
    if len(zs) != 2 or any(abs(k.Y() + 1) > 1e-6 for _, k, _, _ in otw):
        raise RuntimeError(f'{name}: otwory w uszach nie leżą w 2 rzędach: {zs}')
    srodek, rozstaw = sum(zs) / 2, zs[1] - zs[0]
    v = vertices(shape)
    gora, x_ucha, z0, z1 = max(q.Y() for q in v), 21.0 * base.SCALE, min(q.Z() for q in v), max(q.Z() for q in v)
    r, sc = d / 2, ZEBATKA54_SCIANKA
    # stare otwory zasypać, uszy pogrubić do środka: od zewnętrznej krawędzi ucha do ścianki otworu, z fazą 45° od
    # strony środka ucha (prowadzi pasek), bliżej osi niż ZEBATKA54_LUK_R nic
    shape = dodaj(shape, name, [walec_osi(p, k, s0, s1 + 0.01, d_old / 2 + 0.01) for p, k, s0, s1 in otw])
    luk = walec_osi(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1), z0 - 1, z1 + 1, ZEBATKA54_LUK_R)

    def wewnetrzne(bryla):      # płaszczyzny uszu od strony paska, z naroży na zewnętrznej krawędzi ucha
        return sorted({round(q.Z(), 6) for q in vertices(bryla) if z0 + 1 < q.Z() < z1 - 1
                       and abs(q.Y() - gora) < 1e-3 and abs(abs(q.X()) - x_ucha) < 1e-3})
    wewn = wewnetrzne(shape)
    if len(wewn) != 2:
        raise RuntimeError(f'{name}: wewnętrzne płaszczyzny uszu: {wewn}')
    klocki = []
    for sx in (-1, 1):
        for znak, plask in ((1, wewn[0]), (-1, wewn[1])):
            otw_z = srodek - znak * ZEBATKA54_ROZSTAW / 2
            gr = znak * (otw_z + znak * (r + sc) - plask)   # o tyle ucho rośnie do środka
            xo = min(abs(q.X()) for q in xs)
            a = [(x_ucha, plask - znak * 0.1), (xo - r - sc - gr - 0.1, plask - znak * 0.1), (xo - r - sc, plask + znak * gr),
                 (x_ucha, plask + znak * gr)]
            w = BRepBuilderAPI_MakeWire()
            for i in range(4):
                (xa, za), (xb, zb) = a[i], a[(i + 1) % 4]
                w.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(sx * xa, gora, za), gp_Pnt(sx * xb, gora, zb)).Edge())
            klocek = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(w.Wire()).Face(), gp_Vec(0, -(gora - 10.0), 0)).Shape()
            klocki.append(cut(klocek, [luk]))
    shape = dodaj(shape, name, klocki)
    nowe = [(gp_Pnt(q.X(), gora, srodek + math.copysign(ZEBATKA54_ROZSTAW / 2, q.Z() - srodek)), gp_Dir(0, -1, 0), 0.0,
             s1 - s0) for q, (_, _, s0, s1) in zip(xs, otw)]
    shape = scal(wytnij(shape, name, [walec_osi(p, k, -0.3, s1, r) for p, k, _, s1 in nowe]))
    sciana = najcienszej(shape, nowe, r)
    plaskie = wewnetrzne(shape)
    szczelina = plaskie[1] - plaskie[0] if len(plaskie) == 2 else 0.0
    if sciana < sc - 0.005 or szczelina < ZEBATKA54_PASEK_MIN or abs(max(q.Z() for q in vertices(shape)) - z1) > 1e-6:
        raise RuntimeError(f'{name}: uszy: ścianka {sciana:.2f}, szczelina {szczelina:.2f}')
    return shape, (f'uszy: wkładki M2,5 fi{d_old:.2f} -> {d:.2f}, rozstaw {rozstaw:.2f} -> {ZEBATKA54_ROZSTAW:.2f}, '
                   f'ścianka {sciana:.2f}, szczelina na pasek {szczelina:.2f}')


def scianki_m2_lacznik(shape, name):
    """3_lokiec_lacznik: 2 otwory wkładek M2 w ściance 4,22 dostają nadlewy (ścianka WKLADKA_M2_SCIANKA)."""
    r_o = WKLADKA_M2_OTWOR / 2
    otw = policz(name, otwory_z_dnem(shape, WKLADKA_M2_OTWOR), 2, 'wkładki M2')
    przed = najcienszej(shape, otw, r_o)
    r = r_o + WKLADKA_M2_SCIANKA + ZAPAS_SCIANKI
    # od środka nadlew kończy się nad kołnierzem 3_zebatka_54
    wn = [a.Cylinder() for a in (BRepAdaptor_Surface(f) for f in faces(shape)) if a.GetType() == GeomAbs_Cylinder
          and abs(2 * a.Cylinder().Radius() - 70.0 * base.SCALE) < 0.03]
    if not wn:
        raise RuntimeError(f'{name}: nie znaleziono wewnętrznej ściany fi{70.0 * base.SCALE:.2f}')
    o, rw = wn[0].Axis().Location(), wn[0].Radius() + 0.05      # 0,05 w głąb ściany, żeby powierzchnie się nie pokrywały
    srodek = [walec_osi(gp_Pnt(o.X(), o.Y(), 0), gp_Dir(0, 0, 1), 0, LACZNIK_KOLNIERZ_Z, rw),
              pudelko(o.X() - rw, o.X() + rw, o.Y() - 20, o.Y(), 0, LACZNIK_KOLNIERZ_Z)]
    shape = dodaj(shape, name, [cut(nadlew(p, k, s0, s1 + 0.3, r), srodek) for p, k, s0, s1 in otw])
    shape = scal(wytnij(shape, name, [walec_osi(p, k, s0 - 0.3, s1, r_o) for p, k, s0, s1 in otw]))
    gora = [(p, k, s0, s0 + along(p, k, s0).Z() - LACZNIK_KOLNIERZ_Z) for p, k, s0, _ in otw]
    po, dol = najcienszej(shape, gora, r_o), najcienszej(shape, otw, r_o)
    wymagaj(name, 'wkładka M2 nad kołnierzem 3_zebatka_54', po, WKLADKA_M2_SCIANKA)
    wymagaj(name, 'wkładka M2 przy dnie', dol, LACZNIK_M2_SCIANKA_DNO)
    return shape, (f'ścianka przy wkładkach M2 {przed:.2f} -> {po:.2f} na głębokości {gora[0][3] - gora[0][2]:.2f}, '
                   f'niżej {dol:.2f}')


def scianki_m2_przedramie(shape, name):
    """4_przedramie_silnik: 4 otwory wkładek M2 (oś X) dostają nadlewy. Przy dolnych dwóch nadlew omija podłogę (tam są
    kieszenie kulek), więc od strony kieszeni ścianka zostaje cienka: podaje ją opis."""
    r_o = WKLADKA_M2_OTWOR / 2
    otw = policz(name, otwory_z_dnem(shape, WKLADKA_M2_OTWOR), 4, 'wkładki M2')
    przed = najcienszej(shape, otw, r_o)
    r = r_o + WKLADKA_M2_SCIANKA + ZAPAS_SCIANKI
    z_podlogi = min(v.Z() for v in vertices(shape)) + 5.0 * base.SCALE
    for p, k, s0, s1 in otw:
        n = nadlew(p, k, s0, s1 + 0.1, r)     # dłuższy wchodziłby w szczelinę na ucha 5_zebatka_54
        if p.Z() < 0:
            y = abs(p.Y())
            a, b = sorted(math.copysign(q, p.Y()) for q in (0.0, y))
            n = cut(n, [pudelko(-99, 99, a, b, -99, z_podlogi)])
        else:
            n = cut(n, [pudelko(-99, 99, -99, 99, PRZEDRAMIE_M2_GORA, 999)])
        shape = dodaj(shape, name, [n])
    shape = scal(wytnij(shape, name, [walec_osi(p, k, s0 - 0.3, s1, r_o) for p, k, s0, s1 in otw]))
    gorne = najcienszej(shape, [o for o in otw if o[0].Z() > 0], r_o)
    dolne = najcienszej(shape, [o for o in otw if o[0].Z() < 0], r_o)
    wymagaj(name, 'górna wkładka M2, w górę (ucho 5_zebatka_54)', gorne, PRZEDRAMIE_M2_SCIANKA_GORA)
    wymagaj(name, 'dolna wkładka M2, do kieszeni kulki', dolne, PRZEDRAMIE_M2_SCIANKA_KULKI)
    # wyjątki dotyczą tylko tych dwóch miejsc: po zasłonięciu ich na próbę wszędzie indziej ma być pełna ścianka
    for p, k, s0, s1 in otw:
        x0, x1 = sorted((along(p, k, s0).X(), along(p, k, s1).X()))
        if p.Z() > 0:
            zaslona = pudelko(x0, x1, p.Y() - 1.6, p.Y() + 1.6, p.Z(), PRZEDRAMIE_M2_GORA + 2.0)
        else:
            y0, y1 = sorted((p.Y() - math.copysign(5.0, p.Y()), p.Y()))
            zaslona = pudelko(x0, x1, y0, y1, z_podlogi - 5.0 * base.SCALE, p.Z())
        probna = cut(fuse(shape, zaslona), [walec_osi(p, k, s0 - 0.3, s1, r_o)])
        wymagaj(name, 'wkładka M2 poza nazwanym wyjątkiem', najcienszej(probna, [(p, k, s0, s1)], r_o), WKLADKA_M2_SCIANKA)
    return shape, f'ścianka przy wkładkach M2 {przed:.2f} -> {gorne:.2f} (górne), do kieszeni kulek {dolne:.2f} (dolne)'


def gniazda_m2x16(shape, name, ile):
    """Gniazda łbów M2x16 głębsze o GNIAZDA_M2X16_GLEBIEJ, z nadlewami: ścianka GNIAZDO_M2_SCIANKA na całej głębokości."""
    d, dl = LEB_M2 + 2 * LUZ_LBA, GNIAZDA_M2X16_GLEBIEJ
    otw = policz(name, otwory_z_dnem(shape, d), ile, 'gniazda łbów M2x16')
    przed = najcienszej(shape, otw, d / 2)
    r1, narz = d / 2 + GNIAZDO_M2_SCIANKA + ZAPAS_SCIANKI, []
    for p, k, s0, s1 in otw:
        koniec = max(gp_Vec(p, v).Dot(gp_Vec(k)) for v in vertices(shape))
        if name == '3_lokiec_silnik':     # do końca części: dalej idzie nadlew R r2 w 3_lokiec_lacznik
            r2 = WKLADKA_M2_OTWOR / 2 + WKLADKA_M2_SCIANKA + ZAPAS_SCIANKI
            n = fuse(nadlew(p, k, s0, s1 + dl + 0.5, r1, r2), walec_osi(p, k, s1 + dl + 0.5, koniec, r2))
            wejscie = s0 - 0.3
        else:                             # wycięte równo z wejściem: dalej podcięłoby wklęsły łuk części
            n, wejscie = nadlew(p, k, s0, s1 + dl, r1), s0
        shape = dodaj(shape, name, [n])
        narz.append(fuse(walec_osi(p, k, wejscie, s1 + dl, d / 2),
                         walec_osi(p, k, s1 + dl, koniec + 0.3, PRZELOT_M2 / 2)))
    shape = scal(wytnij(shape, name, narz))
    nowe = policz(name, otwory_z_dnem(shape, d), ile, 'gniazda łbów M2x16 po zmianie')
    # dna porównane parami (ta sama oś): wejście może się zmienić, bo nadlew wyrównuje je na wklęsłym łuku
    for p, k, s0, s1 in otw:
        dna = [gp_Vec(p, along(q, w, b)).Dot(gp_Vec(k)) for q, w, a, b in nowe
               if gp_Vec(p, along(q, w, b)).Crossed(gp_Vec(k)).Magnitude() < 0.01]
        if len(dna) != 1 or abs(dna[0] - s1 - dl) > 0.01:
            raise RuntimeError(f'{name}: dno gniazda M2 {dna} zamiast {s1 + dl:.2f}')
    po = najcienszej(shape, nowe, d / 2)
    wymagaj(name, 'gniazdo łba M2x16', po, GNIAZDO_M2_SCIANKA)
    return shape, f'gniazda łbów M2x16 głębsze o {dl} (x{ile}), ścianka przy gnieździe {przed:.2f} -> {po:.2f}'


def gniazda_osi4(shape, name):
    """Gniazda łbów M2,5 na 4 przelotach Ø3,38 (oś Z) od środka części. Dwa leżą 0,67 od krawędzi podziału z klapą:
    zamiast tak cienkiej ścianki gniazdo jest otwarte do tej krawędzi (klapa ją zamyka)."""
    d, gl = LEB_M25 + 2 * LUZ_LBA, GNIAZDA_OS4_GLEB
    osie = {}
    for a, b in konce_otworow(shape, 4.0 * base.SCALE):
        if math.hypot(a.X() - b.X(), a.Y() - b.Y()) < 1e-3:
            osie[round(a.X(), 1), round(a.Y(), 1)] = (a.X(), a.Y(), min(a.Z(), b.Z()), max(a.Z(), b.Z()))
    if len(osie) != 4:
        raise RuntimeError(f'{name}: {len(osie)} przelotów M2,5 zamiast 4')
    x_kraw, narz = min(v.X() for v in vertices(shape)), []
    for x, y, z0, z1 in osie.values():
        n = walec_osi(gp_Pnt(x, y, 0), gp_Dir(0, 0, 1), z1 - gl, z1 + 0.3, d / 2)
        if x - d / 2 - x_kraw < SCIANKA_MIN:
            n = fuse(n, pudelko(x_kraw - 0.3, x, y - d / 2, y + d / 2, z1 - gl, z1 + 0.3))
        narz.append(n)
        if z1 - gl - z0 < GNIAZDA_OS4_POD_LBEM:
            raise RuntimeError(f'{name}: pod łbem M2,5 zostaje {z1 - gl - z0:.2f}')
    shape = scal(wytnij(shape, name, narz))
    return shape, f'gniazda łbów M2,5 fi{d:.1f} x {gl} na 4 przelotach, pod łbem {z1 - gl - z0:.2f}'


def pas_osi5(shape, name):
    """Zwęża środkowy pas przy osi J5 (oś X) w miejscu, w które wchodzą pogrubione ucha 5_zebatka_54."""
    luk = [a.Cylinder() for a in (BRepAdaptor_Surface(f) for f in faces(shape) if abs(bbox(f)[0] - 10.0 * base.SCALE) < 0.01)
           if a.GetType() == GeomAbs_Cylinder and abs(a.Cylinder().Radius() - 25.0 * base.SCALE) < 0.02]
    if len(luk) != 1:
        raise RuntimeError(f'{name}: środkowy pas przy J5: {len(luk)} łuków')
    c, r_zew, pol = luk[0].Axis().Location(), luk[0].Radius(), 5.0 * base.SCALE
    # dno szczelin na ucha: płaszczyzny między pasem a bokami części
    dno = min(v.Z() for v in vertices(shape) if abs(abs(v.X()) - pol) < 0.01 and abs(abs(v.Y()) - r_zew) < 0.01 and v.Z() > 0)
    narz = []
    for x0, x1 in ((-pol, -PAS_OS5_POL), (PAS_OS5_POL, pol)):
        pier = axis_ring(gp_Pnt(0, c.Y(), c.Z()), gp_Dir(1, 0, 0), x0, x1, PAS_OS5_R, 40.0)
        for y0, y1 in ((-r_zew, -15.0), (15.0, r_zew)):
            narz.append(wspolna(pier, pudelko(x0, x1, y0, y1, dno, c.Z())))
    v0 = volume(shape)
    shape = scal(wytnij(shape, name, narz))
    return shape, f'środkowy pas przy J5 {2 * pol:.2f} -> {2 * PAS_OS5_POL:.2f} poza promieniem {PAS_OS5_R} ({volume(shape) - v0:.0f} mm3)'


def zakres_z(shape):
    z = [v.Z() for v in vertices(shape)]
    return min(z), max(z)


def zakres_y(shape):
    y = [v.Y() for v in vertices(shape)]
    return min(y), max(y)


def krawedzie(shape):
    """Różne krawędzie bryły: lista (krawędź, 5 punktów na niej)."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.TopAbs import TopAbs_EDGE
    out, ex = [], TopExp_Explorer(shape, TopAbs_EDGE)
    while ex.More():
        e = TopoDS.Edge(ex.Current())
        if not any(e.IsSame(o) for o, _ in out):
            k = BRepAdaptor_Curve(e)
            u0, u1 = k.FirstParameter(), k.LastParameter()
            out.append((e, [k.Value(u0 + t * (u1 - u0)) for t in (0.0, 0.25, 0.5, 0.75, 1.0)]))
        ex.Next()
    return out


def scianka_z_kopula(xc, rm, r1, x_sc, z_osi, grub, r_max, dol):
    """Ścianka przy J5 (oś X na wysokości z_osi): płaska x = x_sc, od promienia, na którym zaczyna się kopuła, łuk r1
    wokół (xc, rm). Górą obrócona o 180°, w dół wyciągnięta o dol. Grubość grub. Zwraca (bryła, promień krawędzi)."""
    def p(x, r):
        return gp_Pnt(x, 0, z_osi + r)

    def odcinek(a, b):
        return BRepBuilderAPI_MakeEdge(p(*a), p(*b)).Edge()

    def luk(r, a, b):
        fi = [math.atan2(q[1] - rm, q[0] - xc) % (2 * math.pi) for q in (a, b)]
        m = sum(fi) / 2
        return BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(p(*a), p(xc + r * math.cos(m), rm + r * math.sin(m)), p(*b)).Value()).Edge()
    r2, x_t = r1 - grub, x_sc + grub
    a = (x_sc, rm - math.sqrt(r1 ** 2 - (xc - x_sc) ** 2))
    b, c = ((xc - math.sqrt(r ** 2 - (rm - r_max) ** 2), r_max) for r in (r1, r2))
    d = (x_t, rm - math.sqrt(r2 ** 2 - (xc - x_t) ** 2))
    w = BRepBuilderAPI_MakeWire()
    for e in (odcinek((x_sc, 0), a), luk(r1, a, b), odcinek(b, c), luk(r2, c, d), odcinek(d, (x_t, 0)), odcinek((x_t, 0), (x_sc, 0))):
        w.Add(e)
    profil = BRepBuilderAPI_MakeFace(w.Wire()).Face()
    os_x = gp_Ax1(gp_Pnt(0, 0, z_osi), gp_Dir(1, 0, 0))

    def obrocony(kat):
        tr = gp_Trsf()
        tr.SetRotation(os_x, kat)
        return BRepBuilderAPI_Transform(profil, tr, True).Shape()
    boki = [BRepPrimAPI_MakePrism(obrocony(k), gp_Vec(0, 0, -dol)).Shape() for k in (-math.pi / 2, math.pi / 2)]
    return one_solid(fuse_many(BRepPrimAPI_MakeRevol(obrocony(-math.pi / 2), os_x, math.pi).Shape(), boki)), a[1]


def naroznik_j5(shape, name, promien):
    """Zaokrągla (dokłada materiał) nasadę występu łożyska J5 i jego żeberek oraz karb pod kopułą.

    Górne żeberko wbiega w wklęsłą krawędź, na której płaska ścianka przechodzi w kopułę (torus). Zaokrąglenie samej
    nasady kończyło się tam ostro. W pliku części żeberka łączą się z występem stopniami 0,04 mm, na których
    zaokrąglanie zawodzi, dlatego ścianka z kopułą, żeberka i występ są tu zbudowane od nowa z wymiarów zmierzonych
    w części, zaokrąglone i dodane do niej."""
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
    S, x_sc = base.SCALE, 22.0 * base.SCALE                   # x_sc: ścianka, z której wyrasta występ
    pow_ = [(BRepAdaptor_Surface(f), f) for f in faces(shape)]
    walce = [(a, f) for a, f in pow_ if a.GetType() == GeomAbs_Cylinder]
    wyst = [a for a, _ in walce if abs(2 * a.Cylinder().Radius() - 10.0 * S) < 0.03
            and abs(a.Cylinder().Axis().Direction().X()) > 0.999]
    luki = [(a, f) for a, f in walce if abs(2 * a.Cylinder().Radius() - 30.0 * S) < 0.03
            and abs(a.Cylinder().Axis().Direction().Y()) > 0.999]
    torusy = sorted((a.Torus() for a, _ in pow_ if a.GetType() == GeomAbs_Torus), key=lambda q: -q.MinorRadius())
    if len(wyst) != 1 or len(luki) != 2 or len(torusy) != 2:
        raise RuntimeError(f'{name}: występ J5: {len(wyst)} walców, {len(luki)} łuków żeberek, {len(torusy)} torusów kopuły')
    c, r_w, kop = wyst[0].Cylinder().Axis().Location(), wyst[0].Cylinder().Radius(), torusy[0]
    x_cz = min(v.X() for _, f in luki for v in vertices(f))   # koniec żeberek (przy łożysku)
    gr = max(v.Y() for _, f in luki for v in vertices(f))     # pół grubości żeberka
    sciana, r_kr = scianka_z_kopula(kop.Axis().Location().X(), kop.MajorRadius(), kop.MinorRadius(), x_sc, c.Z(), 1.5, 15.0, 20.0)
    osie, h = [a.Cylinder().Axis().Location() for a, _ in luki], r_kr + 0.88     # h: żeberko kończy się w ściance
    zeb = cut(pudelko(x_cz, x_sc + 1.0, -gr, gr, c.Z() - h, c.Z() + h),
              [walec_osi(gp_Pnt(o.X(), 0, o.Z()), gp_Dir(0, 1, 0), -9, 9, 15.0 * S) for o in osie])
    zeb = max(solids(zeb), key=volume)                        # bez okruchów po drugiej stronie łuków
    oska = gp_Pnt(x_cz, c.Y(), c.Z())
    pom = clean(fuse(sciana, fuse(zeb, walec_osi(oska, gp_Dir(1, 0, 0), 0, x_sc + 1.0 - x_cz, r_w))))
    srodek = walec_osi(oska, gp_Dir(1, 0, 0), -1.0, 20.0, 3.0)        # jest tam otwór wkładki
    wystaje = volume(cut(pom, [srodek, shape]))
    if wystaje > 0.05:
        raise RuntimeError(f'{name}: ścianka pomocnicza przy J5 wystaje poza część o {wystaje:.2f} mm3')
    op, ile = BRepFilletAPI_MakeFillet(pom), dict(nasada=0, karb=0, kopula=0)
    for e, q in krawedzie(pom):
        r = [math.hypot(w.Y() - c.Y(), w.Z() - c.Z()) for w in q]
        na_sciance = all(abs(w.X() - x_sc) < 1e-3 for w in q)
        if na_sciance and all(abs(x - r_kr) < 0.01 for x in r):           # krawędź ścianka/kopuła: promień wygaszony
            od_zeberka = abs(q[0].Y()) < abs(q[-1].Y())
            op.Add(*((promien, NAROZNIK_J5_WYGASZENIE) if od_zeberka else (NAROZNIK_J5_WYGASZENIE, promien)), e)
            ile['kopula'] += 1
        elif na_sciance and max(r) < r_kr + 1.0 and max(abs(w.Y()) for w in q) < r_kr - 1.0:
            op.Add(promien, e)
            ile['nasada'] += 1
        elif (not na_sciance and max(abs(w.Y()) for w in q) < gr + 0.01 and min(r) > r_kr - 0.2 and max(r) < r_kr + 0.3
              and x_sc - 1.0 < min(w.X() for w in q) and q[2].Z() > c.Z()):         # żeberko / kopuła
            op.Add(promien, e)
            ile['karb'] += 1
    if ile != dict(nasada=7, karb=3, kopula=2):
        raise RuntimeError(f'{name}: krawędzie do zaokrąglenia przy J5: {ile}')
    try:
        op.Build()
        ok = op.IsDone() and BRepCheck_Analyzer(op.Shape()).IsValid() and volume(op.Shape()) > volume(pom)
    except Exception:          # OCCT rzuca różne wyjątki, gdy promień się nie mieści
        ok = False
    if not ok:
        raise RuntimeError(f'{name}: zaokrąglenie R{promien} przy J5 nie powiodło się')
    # wygaszony promień przedłuża się w dół po prostych krawędziach: ucięty 1 mm nad osią, jeszcze na łuku (ucięty na
    # końcu łuku dawał niepoprawną ścianę po zapisie do STEP)
    boki = [pudelko(0, x_sc + 0.1, *sorted((sg * 7.0, sg * 16.0)), c.Z() - 21.0, c.Z() + 1.0) for sg in (-1, 1)]
    v0, przyrost = volume(shape), cut(op.Shape(), [srodek] + boki)
    # powierzchnie bryły pomocniczej pokrywają się ze ścianką części, a na takich sumowanie potrafi zawieść: wynik ma
    # zawierać w całości starą część i przyrost, i nic ponadto
    wynik = one_solid(fuse(shape, one_solid(przyrost)))
    reszta = [volume(cut(q, [wynik])) for q in (shape, przyrost)] + [volume(cut(wynik, [shape, przyrost]))]
    dv = volume(wynik) - v0
    if max(abs(q) for q in reszta) > 1e-3 or abs(dv - volume(cut(przyrost, [shape]))) > 0.2:
        raise RuntimeError(f'{name}: suma przy J5 niedokładna: {[round(q, 3) for q in reszta]}, +{dv:.2f} mm3')
    shape = scal(wynik)
    return shape, f'narożnik występu J5 i karb pod kopułą zaokrąglone R{promien:.1f} (+{dv:.1f} mm3)'


def szczeliny_osi5(shape, name, r_scianka, r_pas):
    """Zaokrągla (dokłada materiał) rogi dna szczelin na ucha 5_zebatka_54: przy ściance i przy środkowym pasie."""
    wys = 25.0 * base.SCALE                                    # zewnętrzny promień pasa i boku części
    x_sz = 11.7 * base.SCALE                                   # ścianka od strony silnika: x = 9,87
    dno = min(v.Z() for v in vertices(shape) if abs(abs(v.X()) - PAS_OS5_POL) < 0.01 and v.Z() > 0)
    narz = []
    for y0, y1 in ((-wys, -22.0 * base.SCALE), (22.0 * base.SCALE, wys)):
        for x, zn, r in ((x_sz, -1, r_scianka), (PAS_OS5_POL, 1, r_pas), (-PAS_OS5_POL, -1, r_pas)):
            x0, x1 = sorted((x - zn * 0.3, x + zn * r))        # 0,3 w głąb materiału, żeby powierzchnie się nie pokrywały
            narz.append(one_solid(cut(pudelko(x0, x1, y0, y1, dno - 0.3, dno + r),
                                      [walec_osi(gp_Pnt(x + zn * r, 0, dno + r), gp_Dir(0, 1, 0), -30.0, 30.0, r)])))
    v0 = volume(shape)
    shape = scal(dodaj(shape, name, narz))
    dv, ma = volume(shape) - v0, sum((1 - math.pi / 4) * r ** 2 * 3.0 * base.SCALE * 2 for r in (r_scianka, r_pas, r_pas))
    if abs(dv - ma) > 0.05 + 0.02 * ma:
        raise RuntimeError(f'{name}: zaokrąglenie szczelin dodało {dv:.2f} mm3 zamiast {ma:.2f}')
    return shape, f'rogi dna szczelin na ucha: R{r_scianka} przy ściance, R{r_pas} przy pasie (+{dv:.1f} mm3)'


def slupek_607(shape, name):
    """Słupek pod łożysko 607 osi 3 (oś Z) grubszy: SLUPEK_607_D, przy samym łożysku zostaje stara średnica."""
    r_st = 5.0 * base.SCALE
    st = [(f, BRepAdaptor_Surface(f).Cylinder()) for f in faces(shape) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Cylinder]
    st = [(f, c) for f, c in st if abs(c.Radius() - r_st) < 0.02 and not is_hole(f)]
    if len(st) != 1:
        raise RuntimeError(f'{name}: {len(st)} słupków fi{2 * r_st:.2f} zamiast 1')
    f, c = st[0]
    o, (z0, z1) = c.Axis().Location(), zakres_z(f)
    otw = [q for q in otwory_z_dnem(shape, WKLADKA_M25_OTWOR) if math.hypot(q[0].X() - o.X(), q[0].Y() - o.Y()) < 0.05]
    (p, k, a, b), = policz(name, otw, 1, 'wkładka M2,5 w słupku')
    n = walec_osi(gp_Pnt(o.X(), o.Y(), 0), gp_Dir(0, 0, 1), z0 - 0.3, z1 - SLUPEK_607_SZYJKA, SLUPEK_607_D / 2)
    v0 = volume(shape)
    shape = scal(dodaj(shape, name, [cut(n, [walec_osi(p, k, a - 0.3, b, WKLADKA_M25_OTWOR / 2)])]))
    return shape, (f'słupek 607 fi{2 * r_st:.2f} -> {SLUPEK_607_D} do {SLUPEK_607_SZYJKA} pod łożyskiem '
                   f'(+{volume(shape) - v0:.0f} mm3)')


def skos_slupka_j2(shape, name, c):
    """2_stojak_prawy_silnik: skos 45° x c w ostrym rogu między słupkiem tulejki J2 (Ø8,44) a ścianką stojaka."""
    r = 5.0 * base.SCALE
    st = [f for f in faces(shape) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Cylinder and not is_hole(f)
          and abs(BRepAdaptor_Surface(f).Cylinder().Radius() - r) < 0.02]
    if len(st) != 1:
        raise RuntimeError(f'{name}: {len(st)} słupków fi{2 * r:.2f} zamiast 1')
    ax = BRepAdaptor_Surface(st[0]).Cylinder().Axis()
    p, d = ax.Location(), ax.Direction()
    s = [gp_Vec(p, v).Dot(gp_Vec(d)) for v in vertices(st[0])]
    s_sc, s_cz = min(s), max(s)                                # ścianka i czoło słupka (opór łożyska)
    bok = gp_Ax2(p, d).XDirection()
    if not inside(shape, along(p, d, s_sc - 0.1, bok, r + c)):
        s_sc, s_cz, d = -s_cz, -s_sc, d.Reversed()
    wys = s_cz - s_sc
    if not inside(shape, along(p, d, s_sc - 0.1, bok, r + c)) or c >= wys:
        raise RuntimeError(f'{name}: skos {c} nie pasuje do słupka o wysokości {wys:.2f}')
    luz = (LOZYSKO_607_STALE_D / 2 + wys - r - c) / math.sqrt(2)   # od skosu do krawędzi części obrotowej łożyska
    if luz < SKOS_SLUPKA_J2_LUZ:
        raise RuntimeError(f'{name}: od skosu {c} do łożyska tylko {luz:.2f}')
    stozek = BRepPrimAPI_MakeCone(gp_Ax2(along(p, d, s_sc - 0.05), d), r + c + 0.05, r, c + 0.05).Shape()
    v0 = volume(shape)
    shape = scal(dodaj(shape, name, [cut(stozek, [walec_osi(p, d, s_sc - 1, s_cz, 3.0)])]))
    dv, ma = volume(shape) - v0, math.pi * c ** 2 * (r + c / 3)
    if abs(dv - ma) > 0.02 * ma:
        raise RuntimeError(f'{name}: skos słupka dodał {dv:.2f} mm3 zamiast {ma:.2f}')
    return shape, f'skos 45° x {c} u nasady słupka J2 (+{dv:.1f} mm3), luz do łożyska {luz:.2f}'


def zebro_lokcia(shape, name, r_scianka, r_podloga, szer, r_bok):
    """3_lokiec_silnik: żebro słupka 607 poszerzone do szer, końce przechodzą łukiem w ściankę (r_scianka) i w podłogę
    (r_podloga), boki w podłogę (r_bok). Boczna stopa kończy się razem z żebrem, więc nie zostaje ostry róg."""
    S = base.SCALE
    walce = [(f, BRepAdaptor_Surface(f).Cylinder()) for f in faces(shape) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Cylinder]
    luki = {round(c.Axis().Location().Y(), 2): (f, c) for f, c in walce if abs(c.Axis().Direction().X()) > 0.999 and abs(c.Radius() - 55.0 * S) < 0.02}
    st = [c.Axis().Location() for f, c in walce if abs(c.Radius() - SLUPEK_607_D / 2) < 0.01 and not is_hole(f)]
    if len(luki) != 2 or not st:
        raise RuntimeError(f'{name}: żebro słupka 607: {len(luki)} łuków, {len(st)} słupków')
    x = [v.X() for f, _ in luki.values() for v in vertices(f)]
    stara, x_s, z_p, narz = max(x) - min(x), (min(x) + max(x)) / 2, 5.0 * S, []
    x0, x1 = x_s - szer / 2 - r_bok, x_s + szer / 2 + r_bok
    if x1 - x0 >= SLUPEK_607_D:
        raise RuntimeError(f'{name}: żebro {szer} ze stopą R{r_bok} szersze od słupka')
    os_sl, z_g = st[0], zakres_z(shape)[1]
    ramie = max(zakres_z(f)[1] for f, c in walce if abs(c.Radius() - SLUPEK_607_D / 2) < 0.01 and not is_hole(f))
    for i, klucz in enumerate(sorted(luki)):
        c = luki[klucz][1]
        cy, cz, rb = c.Axis().Location().Y(), c.Axis().Location().Z(), c.Radius()
        if i == 0:                                             # koniec na podłodze: łuk styczny do niej i do łuku żebra
            r, pz = r_podloga, z_p + r_podloga
            py = cy + math.sqrt((rb - r) ** 2 - (cz - pz) ** 2)
            pod = [(py, z_p), (py, z_p - 0.5)]
        else:                                                  # koniec przy ściance (łuk R 18·S, środek na wysokości z = 0)
            r, r_l = r_scianka, 18.0 * S
            r_osi = st[0].Y() + math.sqrt((40.0 * S - math.sqrt(r_l ** 2 - z_p ** 2)) ** 2 - (szer / 2) ** 2)
            wy = r_osi + math.sqrt(r_l ** 2 - z_p ** 2)        # środek łuku ścianki w płaszczyźnie boku żebra
            a, b, d = r_l + r, rb - r, math.hypot(cy - wy, cz)
            t = (a ** 2 - b ** 2 + d ** 2) / (2 * d)
            h, uy, uz = math.sqrt(a ** 2 - t ** 2), (cy - wy) / d, cz / d
            py, pz = min((wy + t * uy + zn * h * uz, t * uz - zn * h * uy) for zn in (-1, 1))
            jy, jz = (py - wy) / a, pz / a
            pod = [(wy + jy * r_l, jz * r_l), (wy + jy * (r_l - 1.0), jz * (r_l - 1.0)),
                   (wy - math.sqrt((r_l - 1.0) ** 2 - (z_p - 0.5) ** 2), z_p - 0.5)]      # w głąb ścianki i podłogi
        d = math.hypot(py - cy, pz - cz)
        na_zebrze = (cy + (py - cy) / d * rb, cz + (pz - cz) / d * rb)
        koniec = profil_z_lukiem([*pod, (na_zebrze[0], z_p - 0.5), na_zebrze], (py, pz), r,
                                 lambda y, z: gp_Pnt(x0, y, z), gp_Vec(x1 - x0, 0, 0))
        # reszta żebra: od końca do osi słupka, pod łukiem R rb
        trzon = cut(pudelko(x0, x1, *sorted((na_zebrze[0], os_sl.Y())), z_p - 0.5, ramie - 0.05),
                    [walec_osi(gp_Pnt(0, cy, cz), gp_Dir(1, 0, 0), x0 - 1, x1 + 1, rb)])
        narz.append(fuse(max(solids(trzon), key=volume), koniec))
    # przekrój w poprzek żebra: szer, przy podłodze wklęsłe stopy R r_bok
    y0, y1 = zakres_y(shape)
    obok = [walec_osi(gp_Pnt(x_s + zn * (szer / 2 + r_bok), 0, z_p + r_bok), gp_Dir(0, 1, 0), y0, y1, r_bok) for zn in (-1, 1)]
    obok += [pudelko(*sorted((x_s + zn * szer / 2, x_s + zn * (szer / 2 + r_bok + 1))), y0, y1, z_p + r_bok, z_g + 1) for zn in (-1, 1)]
    otw = [q for q in otwory_z_dnem(shape, WKLADKA_M25_OTWOR) if math.hypot(q[0].X() - os_sl.X(), q[0].Y() - os_sl.Y()) < 0.05]
    (p, k, a, b), = policz(name, otw, 1, 'wkładka M2,5 w słupku')
    n = cut(fuse(*narz), [*obok, walec_osi(p, k, a - 0.3, b, WKLADKA_M25_OTWOR / 2)])
    v0 = volume(shape)
    shape = scal(dodaj(shape, name, solids(n)))
    return shape, (f'żebro słupka 607 {stara:.2f} -> {szer}, boki R{r_bok}, końce R{r_scianka} i R{r_podloga} '
                   f'(+{volume(shape) - v0:.1f} mm3)')


def profil_z_lukiem(punkty, srodek, r, na_3d, wektor):
    """Bryła z wielokąta (punkty 2D), którego ostatni bok (ostatni punkt -> pierwszy) jest wklęsłym łukiem o promieniu r
    wokół srodek. na_3d(a, b) zamienia punkt 2D na gp_Pnt, wektor to wyciągnięcie."""
    w = BRepBuilderAPI_MakeWire()
    for a, b in zip(punkty, punkty[1:]):
        w.Add(BRepBuilderAPI_MakeEdge(na_3d(*a), na_3d(*b)).Edge())
    a, b = punkty[-1], punkty[0]
    kier = (a[0] + b[0] - 2 * srodek[0], a[1] + b[1] - 2 * srodek[1])
    d = math.hypot(*kier)
    m = (srodek[0] + r * kier[0] / d, srodek[1] + r * kier[1] / d)
    w.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(na_3d(*a), na_3d(*m), na_3d(*b)).Value()).Edge())
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(w.Wire(), True).Face(), wektor).Shape()


def wystep_j5(shape, name):
    """Oś występu łożyska J5 (walec Ø8,44 wzdłuż X)."""
    for a in (BRepAdaptor_Surface(f) for f in faces(shape)):
        if (a.GetType() == GeomAbs_Cylinder and abs(a.Cylinder().Radius() - 5.0 * base.SCALE) < 0.015
                and abs(a.Cylinder().Axis().Direction().X()) > 0.999):
            return a.Cylinder().Axis().Location()
    raise RuntimeError(f'{name}: brak występu J5')


def zeberka_j5(shape, name, r):
    """Zaokrągla R r cztery wklęsłe krawędzie żeberko / występ łożyska J5. Wypełnienie kończy się na łuku żeberka."""
    r_w, gr, c = 5.0 * base.SCALE, 2.0 * base.SCALE, wystep_j5(shape, name)
    walce = [BRepAdaptor_Surface(f).Cylinder() for f in faces(shape) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Cylinder]
    luki = {(round(q.Axis().Location().X(), 2), round(q.Axis().Location().Z(), 2)): q for q in walce
            if abs(q.Axis().Direction().Y()) > 0.999 and 9.0 < q.Radius() < 13.0
            and 12.0 < abs(q.Axis().Location().Z() - c.Z()) < 18.0}
    if len(luki) != 2:
        raise RuntimeError(f'{name}: {len(luki)} łuków żeberek J5 zamiast 2')
    zn = -1 if c.X() < 0 else 1                                # w klapie ścianka jest po stronie -X
    scianka = 22.0 * base.SCALE - (KLAPA_NAKLADKA if zn < 0 else 0)
    x0, x1 = sorted((zn * 9.62, zn * (scianka + 0.3)))         # 9,62: wolny koniec żeberka
    sy, sz = gr + r, math.sqrt((r_w + r) ** 2 - (gr + r) ** 2)
    j = (sy / (r_w + r), sz / (r_w + r))
    pr = [(j[0] * r_w, j[1] * r_w), (j[0] * (r_w - 0.3), j[1] * (r_w - 0.3)),
          (gr - 0.3, math.sqrt(r_w ** 2 - gr ** 2) - 0.5), (gr - 0.3, sz), (gr, sz)]
    obok = [walec_osi(gp_Pnt(q.Axis().Location().X(), 0, q.Axis().Location().Z()), gp_Dir(0, 1, 0), -20, 20, q.Radius())
            for q in luki.values()]
    narz = []
    for zy in (-1, 1):
        for zz in (-1, 1):
            def na_3d(y, z, zy=zy, zz=zz):
                return gp_Pnt(x0, c.Y() + zy * y, c.Z() + zz * z)
            narz.append(one_solid(cut(profil_z_lukiem(pr, (sy, sz), r, na_3d, gp_Vec(x1 - x0, 0, 0)), obok)))
    v0 = volume(shape)
    shape = scal(dodaj(shape, name, narz))
    return shape, f'żeberka / występ J5 zaokrąglone R{r} (+{volume(shape) - v0:.1f} mm3)'


def nasada_klapy(shape, name, r):
    """4_przedramie_klapa: nasada występu J5 z promieniem r zamiast kołnierza 45°; przykrywa ostre końce żeber."""
    r_w, c, x_sc = 5.0 * base.SCALE, wystep_j5(shape, name), -(22.0 * base.SCALE - KLAPA_NAKLADKA)
    pier = axis_ring(gp_Pnt(x_sc, c.Y(), c.Z()), gp_Dir(1, 0, 0), -0.3, r, r_w - 0.3, r_w + r)
    tor = BRepPrimAPI_MakeTorus(gp_Ax2(gp_Pnt(x_sc + r, c.Y(), c.Z()), gp_Dir(1, 0, 0)), r_w + r, r).Shape()
    v0 = volume(shape)
    shape = scal(dodaj(shape, name, [max(solids(cut(pier, [tor])), key=volume)]))
    return shape, f'nasada występu J5 R{r} (+{volume(shape) - v0:.1f} mm3)'


def gniazda_m2_klapy(shape, name):
    """4_przedramie_klapa: płaskie gniazdo łba przy wszystkich 4 śrubach M2x5 (2 wchodziły łbem w boczną ściankę)."""
    d, sruby = LEB_M2 + 2 * LUZ_LBA, []
    for a, b in konce_otworow(shape, PRZELOT_M2):
        if not any(math.hypot(a.Y() - y, a.Z() - z) < 0.05 for _, y, z in sruby):
            sruby.append((min(a.X(), b.X()), a.Y(), a.Z()))       # x od strony łba
    if len(sruby) != 4 or max(q[0] for q in sruby) - min(q[0] for q in sruby) > 0.01:
        raise RuntimeError(f'{name}: śruby M2: {sruby}')

    def gniazdo(x, y, z):
        return walec_osi(gp_Pnt(0, y, z), gp_Dir(1, 0, 0), x - LEB_M2_WYS - 0.5, x, d / 2)
    brak = [q for q in sruby if volume(wspolna(shape, gniazdo(*q))) > 0.05]
    shape = scal(wytnij(shape, name, [gniazdo(*q) for q in brak]))
    for x, y, z in sruby:      # dno: pełny pierścień pod łbem
        pod = axis_ring(gp_Pnt(0, y, z), gp_Dir(1, 0, 0), x, x + 0.2, PRZELOT_M2 / 2 + 0.01, d / 2)
        if volume(pod) - volume(wspolna(shape, pod)) > 0.01:
            raise RuntimeError(f'{name}: dno gniazda łba M2 przy y={y:.2f}, z={z:.2f} nie jest pełne')
    return shape, f'gniazda łbów M2 fi{d:.1f}: dodane {len(brak)}, razem {len(sruby)}'


def stopien_osi4(shape, name, r):
    """4_przedramie_silnik: krawędzie przy bocznych ściankach obok łbów śrub osi 4 (stopień nad dolnymi wkładkami M2,
    jego skośny koniec i podłoga). Zaokrąglone na bryle pomocniczej: podłoga, ścianka i stopień z wymiarów części."""
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
    S = base.SCALE
    y_sc, x0, x1 = 22.0 * S, min(v.X() for v in vertices(shape)), 15.5 * S
    z_p = min(v.Z() for v in vertices(shape)) + 5.0 * S
    skos = [f for f in faces(shape) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane
            and abs(abs(BRepAdaptor_Surface(f).Plane().Axis().Direction().Y()) - 0.8) < 0.01 and zakres_z(f)[1] < z_p + 4.0]
    if len(skos) != 2:
        raise RuntimeError(f'{name}: {len(skos)} skosów stopnia zamiast 2')
    z_st = zakres_z(skos[0])[1]
    w = [(v.X(), abs(v.Y())) for v in vertices(skos[0]) if abs(v.Z() - z_st) < 0.02]
    (xa, ya), (xb, yb) = min(w), max(w)
    otw = [o for o in otwory_z_dnem(shape, WKLADKA_M2_OTWOR) if o[0].Z() < 0]
    narz = []
    for zn in (-1, 1):
        def bryla(xy0, xy1, za, zb, zn=zn):
            return pudelko(xy0[0], xy1[0], *sorted((zn * xy0[1], zn * xy1[1])), za, zb)
        w = BRepBuilderAPI_MakeWire()
        pk = [(x0 - 2, ya), (xa, ya), (xb, yb), (xb, y_sc + 1.0), (x0 - 2, y_sc + 1.0)]
        for a, b in zip(pk, pk[1:] + pk[:1]):
            if math.dist(a, b) > 1e-6:
                w.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(a[0], zn * a[1], z_p - 1.0), gp_Pnt(b[0], zn * b[1], z_p - 1.0)).Edge())
        stop = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(w.Wire(), True).Face(), gp_Vec(0, 0, z_st - z_p + 1.0)).Shape()
        pom = fuse_many(bryla((x0 - 2, 12.0), (x1 + 2, y_sc + 1.5), z_p - 1.5, z_p),
                        [bryla((x0 - 2, y_sc), (x1 + 2, y_sc + 1.5), z_p - 1.5, z_p + 8.0), stop])
        pom = one_solid(clean(pom))
        op, ile = BRepFilletAPI_MakeFillet(pom), 0
        for e, q in krawedzie(pom):
            y, z = [abs(a.Y()) for a in q], [a.Z() for a in q]
            na_sciance = max(abs(a - y_sc) for a in y) < 1e-3 and z_p - 0.01 < min(z) and max(z) < z_st + 0.01
            pod_skosem = max(abs(a - z_p) for a in z) < 1e-3 and ya - 0.01 < min(y) and max(y) < y_sc + 0.01
            if na_sciance or pod_skosem:
                op.Add(r, e)
                ile += 1
        op.Build()
        if ile != 5 or not op.IsDone() or not BRepCheck_Analyzer(op.Shape()).IsValid():
            raise RuntimeError(f'{name}: zaokrąglenie stopnia osi 4 nie powiodło się ({ile} krawędzi)')
        n = wspolna(op.Shape(), bryla((x0, 13.5), (x1 + 0.2, y_sc + 0.5), z_p - 0.5, z_p + 7.0))
        narz.append(one_solid(cut(n, [walec_osi(q, k, a - 0.3, b, WKLADKA_M2_OTWOR / 2) for q, k, a, b in otw])))
    v0 = volume(shape)
    shape = scal(dodaj(shape, name, narz))
    return shape, f'stopień i podłoga obok łbów osi 4 zaokrąglone R{r} (+{volume(shape) - v0:.1f} mm3)'


def luz_lbow_osi4(shape, name):
    """Podcina spód 4_przedramie_silnik tam, gdzie przy obrocie osi 4 przechodzi nad łbami M2,5 w 4_przejscie_przedramie."""
    z0, v0 = zakres_z(shape)[0], volume(shape)
    pier = axis_ring(gp_Pnt(0, 0, z0), gp_Dir(0, 0, 1), -0.5, LBY_OS4_PODCIECIE, LBY_OS4_R, 40.0)
    shape = scal(wytnij(shape, name, [pier]))
    return shape, f'spód podcięty o {LBY_OS4_PODCIECIE} od promienia {LBY_OS4_R} ({volume(shape) - v0:.0f} mm3): łby M2,5'


def rog_ramienia(shape, name, r):
    """3_ramie_glowne: ostra szczelina między bokiem nadlewu śruby M3 łokcia a łukiem ścianki, przy górnym końcu (z obu
    stron części). Wypełniona do wierzchu nadlewu, przejście w łuk R r."""
    S = base.SCALE
    r_l, szer, z1 = 18.0 * S, 80.0 * S, zakres_z(shape)[1]     # łuk ścianki, szerokość i koniec części
    nad = [f for f in faces(shape) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane and zakres_z(f)[1] > z1 - 0.01
           and all(abs(v.Y() - 7.8 * S) < 0.01 for v in vertices(f))]
    if len(nad) != 2:
        raise RuntimeError(f'{name}: {len(nad)} nadlewów śrub łokcia zamiast 2')
    z0, y_n, y_p = zakres_z(nad[0])[0], vertices(nad[0])[0].Y(), 5.0 * S
    x_b, sy = math.sqrt(r_l ** 2 - y_p ** 2), y_n + r          # bok nadlewu (od osi łuku) i środek zaokrąglenia
    sx = math.sqrt((r_l + r) ** 2 - sy ** 2)
    if sx > x_b - 0.05:
        raise RuntimeError(f'{name}: R{r} nie mieści się obok nadlewu')
    j = (sx / (r_l + r), sy / (r_l + r))
    pr = [(j[0] * r_l, j[1] * r_l), (j[0] * (r_l - 0.7), j[1] * (r_l - 0.7)), (x_b - 1.5, y_p - 0.3), (x_b + 0.3, y_p - 0.3),
          (x_b + 0.3, y_n), (sx, y_n)]
    narz = []
    for os_x, zn in ((0.0, 1), (szer, -1)):
        def na_3d(x, y, os_x=os_x, zn=zn):
            return gp_Pnt(os_x + zn * x, y, z0)
        narz.append(profil_z_lukiem(pr, (sx, sy), r, na_3d, gp_Vec(0, 0, z1 - z0)))
    v0 = volume(shape)
    shape = scal(dodaj(shape, name, narz))
    return shape, f'szczeliny obok nadlewów śrub łokcia wypełnione, R{r} (+{volume(shape) - v0:.1f} mm3)'


def glebsze_gniazdo_607(shape, name, o_ile):
    """Gniazdo łożyska 607 głębsze o o_ile niż teraz, razem z podcięciem Ø12,66 w dnie: bez tego pierścień wewnętrzny
    łożyska miałby do dna 0,09 zamiast 0,69."""
    st, = find_seats(shape)
    d_podc = 15.0 * base.SCALE
    (p, k0, _, dno), = policz(name, otwory_z_dnem(shape, d_podc), 1, 'podcięcie dna gniazda 607')
    out, k = st['out'], st['dirn']
    w_glab = gp_Dir(-out * k.X(), -out * k.Y(), -out * k.Z())
    gniazdo = BRepPrimAPI_MakeCylinder(gp_Ax2(along(st['p'], k, st['s_floor']), w_glab), st['d'] / 2, o_ile).Shape()
    shape = scal(wytnij(shape, name, [fuse(gniazdo, walec_osi(p, k0, dno - 0.01, dno + o_ile, d_podc / 2))]))
    nowe, = find_seats(shape)
    g0, g1 = abs(st['s_face'] - st['s_floor']), abs(nowe['s_face'] - nowe['s_floor'])
    if abs(g1 - g0 - o_ile) > 0.005 or seat_blocked(shape, nowe) > 1e-3:
        raise RuntimeError(f'{name}: gniazdo 607 {g0:.2f} -> {g1:.2f}')
    return shape, f'gniazdo 607 głębsze {g0:.2f} -> {g1:.2f}'


def wkladki_m3(shape, name, ile, d_new):
    """Otwory pod wkładki M3 (Ø4,72 i Ø4,56) zmniejszone do d_new: zasypane i wycięte od nowa."""
    otw = [(d * base.SCALE,) + o for d in WKLADKI_M3_ORYG
           for o in otwory_z_dnem(shape, d * base.SCALE, przeloty=True)]
    policz(name, otw, ile, 'wkładki M3')
    if not 0 < d_new < min(o[0] for o in otw):
        raise RuntimeError(f'{name}: otwór M3 {d_new} nie jest mniejszy od obecnych')
    shape = dodaj(shape, name, [walec_osi(p, k, s0, s1, d / 2 + 0.01) for d, p, k, s0, s1 in otw])
    shape = scal(wytnij(shape, name, [walec_osi(p, k, s0 - 0.3, s1, d_new / 2) for _, p, k, s0, s1 in otw]))
    policz(name, otwory_z_dnem(shape, d_new, przeloty=True), ile, 'wkładki M3 po zmianie')
    return shape, f'wkładki M3 -> fi{d_new:.2f} (x{ile})'


def zadanie8(parts):
    """Otwory wkładek M2,5, ścianki przy wkładkach M2, głębsze gniazda łbów i łożyska 607, narożnik J5."""
    notes = {}

    def zrob(name, fun, *arg):
        parts[name], note = fun(parts[name], name, *arg)
        if not BRepCheck_Analyzer(parts[name]).IsValid():
            raise RuntimeError(f'{name}: niepoprawna bryła po {fun.__name__}')
        notes[name] = notes[name] + '; ' + note if name in notes else note

    zrob('4_przedramie_silnik', naroznik_j5, NAROZNIK_J5_R)
    for name, (d, ile) in WKLADKI_M25.items():
        zrob(name, wkladki_m25, d, ile)
    zrob('5_zebatka_54', uszy_zebatki54)
    zrob('3_lokiec_lacznik', scianki_m2_lacznik)
    zrob('4_przedramie_silnik', scianki_m2_przedramie)
    zrob('4_przedramie_silnik', gniazda_osi4)
    zrob('4_przedramie_silnik', pas_osi5)
    if SZCZELINY_OS5_R is not None:
        zrob('4_przedramie_silnik', szczeliny_osi5, *SZCZELINY_OS5_R)
    zrob('4_przedramie_silnik', zeberka_j5, ZEBERKO_J5_R)
    zrob('4_przedramie_silnik', stopien_osi4, STOPIEN_OS4_R)
    zrob('4_przedramie_silnik', luz_lbow_osi4)
    zrob('4_przedramie_klapa', nasada_klapy, KLAPA_J5_R)
    zrob('4_przedramie_klapa', zeberka_j5, ZEBERKO_J5_R)
    zrob('4_przedramie_klapa', gniazda_m2_klapy)
    for name, ile in GNIAZDA_M2X16.items():
        zrob(name, gniazda_m2x16, ile)
    zrob('2_stojak_prawy_silnik', skos_slupka_j2, SKOS_SLUPKA_J2)
    zrob('3_lokiec_silnik', slupek_607)
    zrob('3_lokiec_silnik', zebro_lokcia, *ZEBRO_LOKCIA_R, ZEBRO_LOKCIA_SZER, ZEBRO_LOKCIA_BOK_R)
    zrob('3_ramie_glowne', rog_ramienia, ROG_RAMIENIA_R)
    name = 'tulejka_lozyska_607'
    d = GNIAZDO_TULEJKI_ORYG * base.SCALE
    (p, k, _, s1), = policz(name, otwory_z_dnem(parts[name], d), 1, 'gniazdo łba')
    parts[name] = scal(wytnij(parts[name], name, [walec_osi(p, k, s1, s1 + GNIAZDO_TULEJKI_GLEBIEJ, d / 2)]))
    notes[name] = f'gniazdo łba głębsze o {GNIAZDO_TULEJKI_GLEBIEJ}, pod łbem {bbox(parts[name])[2] - 2.0 * base.SCALE - GNIAZDO_TULEJKI_GLEBIEJ:.2f}'
    for name, o_ile in GNIAZDO_607_GLEBIEJ.items():
        zrob(name, glebsze_gniazdo_607, o_ile)
    if WKLADKA_M3_OTWOR is not None:
        for name, ile in WKLADKI_M3.items():
            zrob(name, wkladki_m3, ile, WKLADKA_M3_OTWOR)
    return notes


# ---------------------------------------------------------------------------
# Zadanie 9: uszy do płyty bazy
# ---------------------------------------------------------------------------
def graniastoslup(boki, z0, z1):
    """Graniastosłup z zamkniętego obrysu: lista boków, każdy to 2 punkty (odcinek) albo 3 punkty (łuk przez środkowy)."""
    w = BRepBuilderAPI_MakeWire()
    for b in boki:
        q = [gp_Pnt(x, y, z0) for x, y in b]
        w.Add(BRepBuilderAPI_MakeEdge((GC_MakeSegment if len(q) == 2 else GC_MakeArcOfCircle)(*q).Value()).Edge())
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(w.Wire(), True).Face(), gp_Vec(0, 0, z1 - z0)).Shape()


def dodaj_uszy(shape, name, uszy, z0):
    """Dokłada uszy (obrys, bryła zaokrąglenia przy ściance, środek otworu) i wycina przeloty."""
    if UCHO_PODKLADKA / 2 > UCHO_POL_SZER:
        raise RuntimeError(f'{name}: podkładka wystaje poza ucho')
    v0 = volume(shape)
    narz = [fuse(graniastoslup(obrys, z0, z0 + UCHO_GRUB),
                 wspolna(graniastoslup(obrys, z0, z0 + UCHO_GRUB + UCHO_GORA_R), luk)) for obrys, luk, _ in uszy]
    shape = dodaj(shape, name, narz)
    shape = scal(wytnij(shape, name, [walec_osi(gp_Pnt(x, y, z0), gp_Dir(0, 0, 1), -1, UCHO_GRUB + 1, UCHO_OTWOR / 2)
                                      for _, _, (x, y) in uszy]))
    policz(name, otwory_przelotowe(shape, UCHO_OTWOR), len(uszy), 'przeloty uszu')
    return shape, f'{len(uszy)} uszy {UCHO_GRUB} z otworem fi{UCHO_OTWOR} (+{(volume(shape) - v0) / 1000:.2f} cm3)'


def otwory_przelotowe(shape, d):
    return [f for f in faces(shape) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Cylinder and is_hole(f)
            and abs(2 * BRepAdaptor_Surface(f).Cylinder().Radius() - d) < 0.01]


def uszy_podstawy(shape, name):
    """1_podstawa_duza: 4 uszy na okręgu USZY_R, obrys wydruku bez zmian."""
    r_sc = max(BRepAdaptor_Surface(f).Cylinder().Radius() for f in faces(shape)
               if BRepAdaptor_Surface(f).GetType() == GeomAbs_Cylinder and not is_hole(f))      # ścianka zewnętrzna
    b, r = UCHO_POL_SZER, UCHO_BOK_R
    vc = b + r
    uc = math.sqrt((r_sc + r) ** 2 - vc ** 2)                  # środek łuku stycznego do boku ucha i do ścianki
    ts, k = r_sc / (r_sc + r), r_sc - 2.0                      # k: ucho zaczyna się w ściance (grubość 2,53)
    du, dv = -uc / (r_sc + r), -vc / (r_sc + r) - 1.0          # dwusieczna łuku: do osi J1 i do boku ucha
    m = (uc + r * du / math.hypot(du, dv), vc + r * dv / math.hypot(du, dv))
    gora = [((k, vc * ts), (uc * ts, vc * ts)), ((uc * ts, vc * ts), m, (uc, b)), ((uc, b), (USZY_R, b))]
    dol = [tuple((u, -v) for u, v in reversed(q)) for q in reversed(gora)]
    obrys = gora + [((USZY_R, b), (USZY_R + b, 0), (USZY_R, -b))] + dol + [((k, -vc * ts), (k, vc * ts))]
    g, z = UCHO_GORA_R, UCHO_GRUB
    luk = cut(ring(r_sc - 1.0, r_sc + g, z - 0.5, z + g),
              [BRepPrimAPI_MakeTorus(gp_Ax2(gp_Pnt(0, 0, z + g), gp_Dir(0, 0, 1)), r_sc + g, g).Shape()])
    uszy = []
    for kat in USZY_KATY:
        c, s = math.cos(math.radians(kat)), math.sin(math.radians(kat))
        uszy.append(([tuple((u * c - v * s, u * s + v * c) for u, v in q) for q in obrys], luk, (USZY_R * c, USZY_R * s)))
    przed = bbox(shape)
    shape, note = dodaj_uszy(shape, name, uszy, 0.0)
    if max(abs(p - q) for p, q in zip(przed, bbox(shape))) > 0.01:
        raise RuntimeError(f'{name}: uszy powiększają obrys wydruku')
    return shape, note


def uszy_silnika(shape, name):
    """1_podstawa_silnik_dol: 2 uszy po bokach, równo z tylną ścianką, i grubsze zakładki M3."""
    v = [q for f in faces(shape) for q in vertices(f)]
    x_sc, y_t, z0 = max(q.X() for q in v), min(q.Y() for q in v), min(q.Z() for q in v)
    b, r, g = UCHO_POL_SZER, UCHO_BOK_R, UCHO_GORA_R
    x_o, y_o, y_g, z = x_sc + USZY_R - 100.0 * base.SCALE, y_t + b, y_t + 2 * b, z0 + UCHO_GRUB
    k = 1 - math.sqrt(0.5)
    obrys = [((x_sc - 1.5, y_t), (x_o, y_t)), ((x_o, y_t), (x_o + b, y_o), (x_o, y_g)), ((x_o, y_g), (x_sc + r, y_g)),
             ((x_sc + r, y_g), (x_sc + r * k, y_g + r * k), (x_sc, y_g + r)), ((x_sc, y_g + r), (x_sc - 1.5, y_g + r)),
             ((x_sc - 1.5, y_g + r), (x_sc - 1.5, y_t))]
    uszy = []
    for zn in (1, -1):
        luk = cut(pudelko(*sorted((zn * (x_sc - 1.0), zn * (x_sc + g))), y_t - 1, y_g + r + 1, z - 0.5, z + g),
                  [walec_osi(gp_Pnt(zn * (x_sc + g), 0, z + g), gp_Dir(0, 1, 0), y_t - 2, y_g + r + 2, g)])
        uszy.append(([tuple((zn * x, y) for x, y in q) for q in obrys], luk, (zn * x_o, y_o)))
    shape, note = dodaj_uszy(shape, name, uszy, z0)
    # zakładki M3: nakładka na całej wierzchniej ścianie zakładki (razem ze słupkiem przy ściance), z gniazdem na łeb
    otw = [BRepAdaptor_Surface(f).Cylinder().Axis().Location() for f in otwory_przelotowe(shape, 4.6 * base.SCALE)]
    policz(name, otw, 2, 'przeloty M3 w zakładkach')
    narz = []
    for f in faces(shape):
        q = vertices(f)
        for o in otw:
            if (BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane and max(v.Z() for v in q) - min(v.Z() for v in q) < 1e-4
                    and min(v.X() for v in q) < o.X() < max(v.X() for v in q)
                    and abs(max(v.Y() for v in q) - o.Y() - 5.0 * base.SCALE) < 0.05
                    and min(v.Y() for v in q) < o.Y() - 10 * base.SCALE):
                x0, x1, y0, y1, z_z = (min(v.X() for v in q), max(v.X() for v in q), min(v.Y() for v in q),
                                       max(v.Y() for v in q), q[0].Z())
                narz.append(cut(pudelko(x0, x1, y0, y1, z_z, z_z + ZAKLADKA_GRUBIEJ),
                                [walec_osi(gp_Pnt(o.X(), o.Y(), z_z), gp_Dir(0, 0, 1), -1, ZAKLADKA_GRUBIEJ + 1,
                                           ZAKLADKA_GNIAZDO / 2)]))
    if len(narz) != 2:
        raise RuntimeError(f'{name}: {len(narz)} zakładek zamiast 2')
    shape = scal(dodaj(shape, name, narz))
    return shape, note + f'; zakładki M3 grubsze o {ZAKLADKA_GRUBIEJ}, gniazdo łba fi{ZAKLADKA_GNIAZDO}'


def kolek_w_nasadzie(shape, name, w_czesci):
    """Czop z PLA zastąpiony otworem na wylot na stalowy kołek i grubszą nasadą pod oporą (KOLEK_W_NASADZIE). Opora bez zmian."""
    p, d, s, s_k = czop_od_opory(shape, LOZYSKO_607_d - LUZ_CZOPU)
    # odległość od opory do tylnej płaskiej ściany części
    tyl = s - min(gp_Vec(p, v).Dot(gp_Vec(d)) for f in faces(shape) for v in vertices(f))
    if not -0.05 <= tyl - w_czesci <= 0.25:
        raise RuntimeError(f'{name}: kołek {w_czesci} nie pasuje do otworu {tyl:.2f}')
    shape = wytnij(shape, name, [axis_ring(p, d, s, s_k + 2.0, 0.0, KOLEK_D / 2 + 0.2)])
    r, h, r1 = KOLEK_NASADA_D / 2, KOLEK_NASADA_NIZEJ, KOLEK_D / 2 + 0.5
    # nasada z fazką 45° przy oporze; zaczyna się w płycie części, więc na wydruku nic nie wisi w powietrzu
    stozek = BRepPrimAPI_MakeCone(gp_Ax2(along(p, d, s - h - 0.05), d), r1 + h, r1, h).Shape()
    shape = scal(dodaj(shape, name, [fuse(axis_ring(p, d, s - tyl + 0.5, s - h, 0.0, r), stozek)]))
    shape = scal(wytnij(shape, name, [axis_ring(p, d, s - tyl - 1.0, s + 1.0, 0.0, KOLEK_D / 2)]))
    otw = konce_otworow(shape, KOLEK_D)
    if len(otw) != 1 or abs(otw[0][0].Distance(otw[0][1]) - tyl) > 0.01:
        raise RuntimeError(f'{name}: otwór na kołek nie ma długości {tyl:.2f}')
    return shape, (f'czop z PLA zastąpiony kołkiem fi{KOLEK_D:.0f} x {w_czesci + KOLEK_WYSTAJE:.0f}: otwór {tyl:.2f} na wylot, '
                   f'nasada fi{KOLEK_NASADA_D:.0f}')


def zadanie9(parts):
    """Uszy do przykręcenia ramienia do płyty bazy i stalowe kołki pod łożyska osi 1 i koła pośredniego osi 3."""
    notes = {}
    for name, fun in (('1_podstawa_duza', uszy_podstawy), ('1_podstawa_silnik_dol', uszy_silnika)):
        parts[name], notes[name] = fun(parts[name], name)
        if not BRepCheck_Analyzer(parts[name]).IsValid():
            raise RuntimeError(f'{name}: niepoprawna bryła po {fun.__name__}')
    for name, w_czesci in KOLEK_W_NASADZIE.items():
        parts[name], note = kolek_w_nasadzie(parts[name], name, w_czesci)
        notes[name] = notes[name] + '; ' + note if name in notes else note
    return notes


ZADANIA = [zadanie1, zadanie2, zadanie3, zadanie4, zadanie5, zadanie6, zadanie7, zadanie8, zadanie9]


# ---------------------------------------------------------------------------
# Zapis
# ---------------------------------------------------------------------------
def write_part(name, shape):
    base.write_step(shape, os.path.join(PKG, 'cad/step', f'{name}.step'))
    BRepMesh_IncrementalMesh(shape, STL_TOL, False, STL_KAT, True)
    stl = StlAPI_Writer()
    stl.ASCIIMode = False
    stl.Write(shape, os.path.join(PKG, 'cad/stl', f'{name}.stl'))


def polozenie(name):
    """Położenie części w złożeniu: jak w oryginale, a płytka silnika osi 1 dosunięta do osi J1 (zadanie 7)."""
    t = polozenie_oryginalu(name)
    if name == CZESC_SILNIKA_OS1:
        d = gp_Trsf()
        d.SetTranslation(gp_Vec(0, przesuniecie_os1(), 0))
        t = d.Multiplied(t)
    return t


def polozenie_oryginalu(name):
    """Położenie części w złożeniu z pliku FreeCAD oryginału, przesunięcie w skali 27/32."""
    fcstd, body, _ = base.PARTS[name]
    loc = base.load(fcstd, body).Location().Transformation()
    # skalowanie S względem początku: S·L·S⁻¹ = ten sam obrót, przesunięcie × skala
    t = gp_Trsf()
    t.SetValues(*(loc.Value(i, j) for i in (1, 2, 3) for j in (1, 2, 3, 4)))
    v = loc.TranslationPart()
    t.SetTranslationPart(gp_Vec(v.X() * base.SCALE, v.Y() * base.SCALE, v.Z() * base.SCALE))
    return t


def pasmo_zebow(name):
    """Środek wieńca z zębami koła (przed poprawkami: gładki wieniec w oryginale) w złożeniu i jego szerokość."""
    _, d_rim = KOLA_GT2[name]
    fcstd, body, _ = base.PARTS[name]
    raw = base.scaled(base.load(fcstd, body).Located(TopLoc_Location()))
    (z0, z1), = {(round(a, 3), round(b, 3)) for a, b in outer_cylinders(raw, d_rim * base.SCALE)}
    p = gp_Pnt(0, 0, (z0 + z1) / 2).Transformed(polozenie(name))
    return (p.X(), p.Y(), p.Z()), z1 - z0


def konce_otworow(shape, d):
    """Otwory o średnicy d: lista par punktów (początek, koniec) na osi otworu."""
    out = []
    for f in faces(shape):
        s = BRepAdaptor_Surface(f)
        if s.GetType() == GeomAbs_Cylinder and abs(2 * s.Cylinder().Radius() - d) < 0.03 and is_hole(f):
            ax = s.Cylinder().Axis()
            p, k = ax.Location(), gp_Vec(ax.Direction())
            out.append((p.Translated(k * s.FirstVParameter()), p.Translated(k * s.LastVParameter())))
    return out


def propozycja_barku():
    """Płyta i uchwyt ze szkicu na swoich miejscach: {część: (nazwa pliku, bryła, położenie)}.

    Dla UCHWYT_BARKU = 'stary' słownik jest pusty. Płyta ze szkicu ma ten sam układ współrzędnych co 1_gora_obrotowa
    (różni się tylko 2 otworami), więc stoi tam gdzie ona. Uchwyt jest przesuwany tak, żeby dolne końce jego
    4 otworów trafiły w górne końce 4 otworów płyty: otwory na otworach, spód na płycie.
    """
    if UCHWYT_BARKU == 'stary':
        return {}
    if UCHWYT_BARKU != 'nowy':
        sys.exit(f"STOP: UCHWYT_BARKU = {UCHWYT_BARKU!r}, a może być 'nowy' albo 'stary'")
    bryly = {n: read_step(os.path.join(PKG, 'cad/propozycja_uchwyt_barku', f'{plik}.step'))
             for n, plik in PROPOZYCJA.items()}
    plyta, uchwyt = bryly['1_gora_obrotowa'], bryly['2_trzymacz_silnika']

    gora = [max(o, key=lambda p: p.Z()) for o in konce_otworow(plyta, PLYTA_OTWOR_D)]
    gora = [min(gora, key=lambda p: math.dist((p.X(), p.Y()), xy)) for xy in OTWORY_POD_UCHWYT]
    dol = sorted((min(o, key=lambda p: p.Z()) for o in konce_otworow(uchwyt, UCHWYT_OTWOR_D)),
                 key=lambda p: (round(p.X(), 1), p.Y()))     # ta sama kolejność co OTWORY_POD_UCHWYT
    if len(dol) != 4:
        sys.exit(f'STOP: uchwyt barku ma {len(dol)} otworów Ø{UCHWYT_OTWOR_D} zamiast 4')
    v = gp_Vec(0, 0, 0)     # średnie przesunięcie z 4 otworów
    for a, b in zip(dol, gora):
        v = v + gp_Vec(a, b) * 0.25
    odch = max(a.Translated(v).Distance(b) for a, b in zip(dol, gora))
    if odch > UCHWYT_OTWORY_TOL:
        sys.exit(f'STOP: otwory uchwytu barku i płyty nie pokrywają się, odchyłka {odch:.3f} mm')
    t_plyty, t = polozenie('1_gora_obrotowa'), gp_Trsf()
    t.SetTranslation(v)
    t = t_plyty.Multiplied(t)

    # Kontrola osi silnika i strony uchwytu. Obrócony o 180° też trafiłby w otwory, ale jego ścianka wypadłaby
    # w złym miejscu. Pasek leży w płaszczyźnie x = const, silnik wychodzi w stronę +x (prawy stojak).
    j2 = polozenie('2_zebatka_108').TranslationPart()   # środek koła leży na osi J2
    (x_paska, _, _), _ = pasmo_zebow('2_zebatka_108')
    (a, b), = konce_otworow(uchwyt, UCHWYT_CZOP_D)
    k = max(a.Transformed(t), b.Transformed(t), key=lambda p: p.X())   # środek otworu na ściance pod kołnierz
    pod_j2, od_paska = j2.Z() - k.Z(), k.X() - x_paska
    print(f'Uchwyt barku NEMA 17 (D18). Odchyłka otworów {odch:.4f} mm, oś silnika {pod_j2:.3f} mm pod J2 '
          f'(w bok {k.Y() - j2.Y():.3f}), kołnierz {od_paska:.3f} mm od środka paska')
    for opis, x, (cel, tol) in (('oś silnika barku pod J2', pod_j2, UCHWYT_OS_POD_J2),
                                ('oś silnika barku w bok od J2', k.Y() - j2.Y(), (0.0, UCHWYT_OTWORY_TOL)),
                                ('kołnierz silnika barku od środka paska', od_paska, UCHWYT_KOLNIERZ_OD_PASKA)):
        if abs(x - cel) > tol:
            sys.exit(f'STOP: {opis}: {x:.3f} mm zamiast {cel} ± {tol} mm')
    return {n: (PROPOZYCJA[n], bryly[n], tr) for n, tr in (('1_gora_obrotowa', t_plyty), ('2_trzymacz_silnika', t))}


def write_assembly(parts):
    """Złożenie: części w układzie ramienia, położenia z pliku FreeCAD oryginału (uchwyt barku: UCHWYT_BARKU)."""
    builder, asm = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(asm)
    szkic = propozycja_barku()
    for name, (fcstd, _, _) in base.PARTS.items():
        if fcstd != base.ASM:
            continue
        _, shape, t = szkic[name] if name in szkic else (name, parts[name], polozenie(name))
        builder.Add(asm, BRepBuilderAPI_Transform(shape, t, True).Shape())
    base.write_step(asm, os.path.join(PKG, 'cad/robotic_arm_scaled_assembly.step'))


def main():
    global PKG
    sys.stdout.reconfigure(errors="replace")
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    base.SRC, PKG = sys.argv[1], sys.argv[2]

    parts, bad = {}, []
    for name in base.PARTS:
        parts[name] = read_step(os.path.join(PKG, 'cad/step', f'{name}.step'))
        if abs(volume(parts[name]) - RAW_VOLUME[name]) > 0.05:
            bad.append(name)
    if bad:
        sys.exit('STOP: te pliki nie są prosto z build_scaled_cad.py (poprawki już naniesione?):\n  '
                 + ', '.join(bad) + '\nUruchom najpierw build_scaled_cad.py, potem ten skrypt.')

    for name, (fcstd, body) in NOWE.items():
        parts[name] = base.scaled(base.load(fcstd, body).Located(TopLoc_Location()))

    before = {n: (bbox(s), volume(s)) for n, s in parts.items()}
    originals = dict(parts)
    notes = {}
    for task in ZADANIA:
        for name, note in task(parts).items():
            notes[name] = notes[name] + '; ' + note if name in notes else note

    changed = [n for n in parts if parts[n] is not originals[n]]
    print(f'\n{"część":28s} {"wymiary przed":>22s}   {"wymiary po":>22s}  {"V przed":>9s} {"V po":>9s} cm3  bryła')
    for name in changed:
        (b0, v0), s = before[name], parts[name]
        b1, v1 = bbox(s), volume(s)
        ok = BRepCheck_Analyzer(s).IsValid() and len(solids(s)) == 1
        print(f'{name:28s} {b0[0]:6.2f}x{b0[1]:6.2f}x{b0[2]:6.2f}   {b1[0]:6.2f}x{b1[1]:6.2f}x{b1[2]:6.2f}  '
              f'{v0 / 1000:9.3f} {v1 / 1000:9.3f}      {"OK" if ok else "BRYŁA NIEPOPRAWNA"}')
        if name in notes:
            print(f'{"":28s} {notes[name]}')
        if not ok:
            sys.exit(f'STOP: {name} ma niepoprawną bryłę, nic nie zapisano')
    for name in changed:
        write_part(name, parts[name])
    # kontrola po zapisie: plik STEP czytany od nowa ma być poprawną bryłą o tej samej objętości
    # (zapis potrafił zepsuć ścianę przeciętą nowym otworem, choć w pamięci była poprawna)
    for name in changed:
        s = read_step(os.path.join(PKG, 'cad/step', f'{name}.step'))
        v = volume(parts[name])
        if not BRepCheck_Analyzer(s).IsValid() or abs(volume(s) - v) > max(0.5, 1e-5 * v):   # zapis STEP: ~1e-6·V
            sys.exit(f'STOP: {name}: po zapisie do STEP bryła jest niepoprawna')
    print(f'Kontrola po zapisie: {len(changed)} plików STEP poprawnych.')
    # kontrola po zapisie: kieszenie bieżni w plikach STEP puste (zapis potrafił odwrócić scaloną sferę)
    if zadanie4 in ZADANIA:
        S = base.SCALE
        for name, (fcstd, body, _) in KIESZENIE.items():
            s = read_step(os.path.join(PKG, 'cad/step', f'{name}.step'))
            cs = [gp_Pnt(p.X() * S, p.Y() * S, p.Z() * S) for p in pocket_centers(fcstd, body)]
            ma_byc = name in KIESZENIE_BEZ_KULEK      # pełne tylko tam, gdzie nie ma kulek
            bad = sum(1 for c in cs if bool(pocket_full(s, c)) != ma_byc)
            if bad:
                sys.exit(f'STOP: {name}: po zapisie do STEP {bad} kieszeni jest {"pustych" if ma_byc else "pełnych"}')
        print('Kontrola po zapisie: kieszenie bieżni w plikach STEP puste, w klapie osi 4 zasypane.')
    write_assembly(parts)
    print(f'\nZapisano {len(changed)} części (STEP + STL) i złożenie.')


if __name__ == '__main__':
    main()
