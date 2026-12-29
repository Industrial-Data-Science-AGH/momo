#!/usr/bin/env python3
"""Złożenie z zakupami: części drukowane + silniki, łożyska, koła pasowe i kołek, z kolorami i nazwami.

Użycie (z katalogu robotic_arm_scaled, Windows, po fix_print.py):
    ..\\.venv\\Scripts\\python.exe tools\\zlozenie_zakupy.py <katalog 3d_models> .

Części drukowane: cad/step/*.step, położenia z pliku złożenia oryginału (jak fix_print.write_assembly),
koło pośrednie i tulejki dołożone na swoich osiach. Uchwyt silnika barku i płytę obrotową wybiera stała
fix_print.UCHWYT_BARKU ('nowy': szkic z cad/propozycja_uchwyt_barku, 'stary': cad/step).
Części kupowane to UPROSZCZONE bryły (obrys, nie model producenta), postawione w miejscach wyznaczonych
z otworów w częściach. Skrypt szuka kolizji (wspólna objętość każdej pary brył) i zapisuje je jako osobne
bryły. Wynik:
    cad/zlozenie_z_zakupami.step   STEP AP214 (XCAF): każda bryła osobnym komponentem, z nazwą i kolorem
    cad/preview/zakupy/*.png       podglądy z pliku wczytanego od nowa (sprawdzenie, że kolory się zapisały)
Opis: RAMIE.md rozdz. 9 (jak otworzyć w Inventorze), lista komponentów: wydruk skryptu.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_scaled_cad as base  # noqa: E402
import fix_print as fp  # noqa: E402
import plyta_bazy  # noqa: E402

from OCP.Bnd import Bnd_Box  # noqa: E402
from OCP.BRep import BRep_Builder  # noqa: E402
from OCP.BRepAdaptor import BRepAdaptor_Surface  # noqa: E402
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common  # noqa: E402
from OCP.BRepBndLib import BRepBndLib  # noqa: E402
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy, BRepBuilderAPI_Transform  # noqa: E402
from OCP.BRepExtrema import BRepExtrema_DistShapeShape  # noqa: E402
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder  # noqa: E402
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane  # noqa: E402
from OCP.gp import gp_Ax1, gp_Ax2, gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec  # noqa: E402
from OCP.IFSelect import IFSelect_RetDone  # noqa: E402
from OCP.Interface import Interface_Static  # noqa: E402
from OCP.Quantity import Quantity_Color, Quantity_TypeOfColor  # noqa: E402
from OCP.STEPCAFControl import STEPCAFControl_Reader, STEPCAFControl_Writer  # noqa: E402
from OCP.STEPControl import STEPControl_AsIs  # noqa: E402
from OCP.TCollection import TCollection_ExtendedString  # noqa: E402
from OCP.TDataStd import TDataStd_Name  # noqa: E402
from OCP.TDF import TDF_Label  # noqa: E402
from OCP.collections import Sequence_TDF_Label as TDF_LabelSequence  # noqa: E402
from OCP.TDocStd import TDocStd_Document  # noqa: E402
from OCP.TopAbs import TopAbs_SOLID  # noqa: E402
from OCP.TopExp import TopExp_Explorer  # noqa: E402
from OCP.TopLoc import TopLoc_Location  # noqa: E402
from OCP.TopoDS import TopoDS, TopoDS_Compound  # noqa: E402
from OCP.XCAFApp import XCAFApp_Application  # noqa: E402
from OCP.XCAFDoc import XCAFDoc_ColorType, XCAFDoc_DocumentTool  # noqa: E402

PKG = None
S = base.SCALE
WYNIK = 'cad/zlozenie_z_zakupami.step'
PODGLADY = 'cad/preview/zakupy'
NAZWA_ZLOZENIA = 'SO101_27_32_z_zakupami'

# Kolory (sRGB 0–1, takie liczby trafiają do COLOUR_RGB w pliku; OCCT liczy wewnątrz w liniowym RGB)
KOLORY = {
    'druk': (0.62, 0.62, 0.62),         # części drukowane: szary
    'nema14': (0.86, 0.10, 0.10),       # NEMA 14: czerwony
    'bark': (1.00, 0.50, 0.00),         # silnik barku z przekładnią (PRZYBLIŻENIE): pomarańczowy
    'lozysko': (0.10, 0.40, 0.95),      # łożyska 607: niebieski
    'kolo': (1.00, 0.85, 0.00),         # koła pasowe GT2: żółty
    'kolek': (0.27, 0.35, 0.50),        # stalowy kołek Ø7: ciemnoniebieski / stalowy
    'plyta': (0.85, 0.70, 0.45),        # płyta bazy (wstępna): drewno
    'katownik': (0.45, 0.48, 0.50),     # kątowniki płyty: stal
    'pas': (0.15, 0.60, 0.35),          # pasy i dystanse z cad/mocowanie_bazy: zielony
    'kolizja': (1.00, 0.08, 0.58),      # kolizje: jaskrawy róż
}

# Wymiary części kupowanych (uproszczone bryły, mm)
# bok korpusu, Ø „obcięcia” naroży; wał Ø5 × 24 z płaskiem: wymiar „D” 4,5 (fp.PLASKI_WALU_D, D17), płask od
# końca wału na długości 15 mm (typowy; płask od 9 mm od kołnierza, a otwór D w 4_na_wal_silnika ma płask
# od fp.POCZATEK_PLASKA_OD_KOLNIERZA = 11 mm, wcześniej okrągły)
NEMA14 = dict(bok=35.0, fazy=44.0, pilot=(22.0, 2.0), wal=(5.0, 24.0), plask=(fp.PLASKI_WALU_D, 15.0))
# Silnik łokcia (oś 3): 'stary' albo 'nowy'. Kołnierz, czop, wał i gwinty M3 (min. 4,5) mają takie same, więc części
# drukowane pasują do obu. 'nowy' to propozycja D22, zespół jej jeszcze nie zatwierdził. Po zmianie: ten skrypt.
SILNIK_LOKCIA = 'stary'
SILNIKI_LOKCIA = {   # nazwa: (oznaczenie, długość mm, moment trzymający N·m, prąd A, masa kg), karty silników
    'stary': ('14HS13-0804S', 34.0, 0.18, 0.8, 0.17),
    'nowy': ('14HS20-1504S', 52.0, 0.40, 1.5, 0.35),
}
NEMA14_DL = {'os1': 34.0, 'os3': SILNIKI_LOKCIA[SILNIK_LOKCIA][1], 'os4': 34.0, 'os5': 26.0}     # RAMIE.md rozdz. 6
# Silnik barku: 17HS19-1684S-MG5, NEMA 17 + przekładnia planetarna MG 5:1, wymiary z karty (RAMIE.md rozdz. 6):
# silnik 42,3 × 42,3 × 48, przekładnia 40, razem 88 mm; czop centrujący Ø25; wał Ø8 × 21,5 (wpust 3 mm
# pominięty, bryła pełna). Do potwierdzenia (karta nie podaje): bok kwadratu przekładni, przyjęte 42 mm;
# okrąg otworów M4, przyjęty Ø35 (otworów M4 bryła nie ma); wysokość czopa, przyjęte 2 mm (wymaganie ≤ 2 mm).
BARK = dict(wal=(8.0, 21.5), czop=(25.0, 2.0), przekladnia=(42.0, 40.0), silnik=(42.3, 48.0), fazy=50.0,
            okrag_m4=35.0)
# Tylko dla fp.UCHWYT_BARKU = 'stary': oś silnika barku pod osią J2 (ZAŁOŻENIE: jak arm_motor2 w urdf/arm.xacro).
# Dla 'nowy' oś i czoło kołnierza wynikają z otworu na czop w uchwycie.
BARK_POD_J2 = 108.0 * S
LOZ = (fp.LOZYSKO_607_D, fp.LOZYSKO_607_d, fp.LOZYSKO_607_B)
# Koła GT2: zęby -> (Ø zewnętrzna zębów, Ø kołnierza, Ø piasty, otwór); szer. zębów 7, kołnierze 1, piasta 7
GT2_KOLA = {16: (9.68, 13.0, 13.0, 5.0), 20: (12.22, 16.0, 16.0, 8.0)}
GT2_ZEBY, GT2_KOLNIERZ, GT2_PIASTA = 7.0, 1.0, 7.0
LUZ_OTWORU = 0.02          # otwór koła / pierścienia większy od wału, żeby ściany się nie pokrywały
KOLEK_FI = 6.98            # stalowe kołki: pręt Ø7 h9 (RAMIE.md D2 i D24)
PLYTA_BAZY = 'sklejka 10'  # materiał płyty z plyta_bazy.MATERIALY; None = złożenie bez płyty, kątowników i pasów
PROG_KOLIZJI = 0.5          # mm3: mniejsze wspólne objętości to styk ścian / zaokrąglenia liczb
# Pary, które nachodzą na siebie z założenia (nie są kolizją do poprawiania)
# (do 19.12 wieczorem: kołek x 2_stojak_lewy, bo otworu na kołek jeszcze nie było; teraz pusto)
ZAMIERZONE = {}


# ---------------------------------------------------------------------------
# Geometria pomocnicza
# ---------------------------------------------------------------------------
def walec(r, z0, z1):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, z0), gp_Dir(0, 0, 1)), r, z1 - z0).Shape()


def korpus(bok, fazy, z0, z1):
    """Kwadratowy korpus silnika z obciętymi narożami (przecięcie z walcem)."""
    box = BRepPrimAPI_MakeBox(gp_Pnt(-bok / 2, -bok / 2, z0), bok, bok, z1 - z0).Shape()
    return BRepAlgoAPI_Common(box, walec(fazy / 2, z0 - 1, z1 + 1)).Shape()


def suma(*shapes):
    s = shapes[0]
    for x in shapes[1:]:
        s = fp.fuse(s, x)
    return fp.clean(s)


def umiesc(origin, z_dir, x_dir):
    """Przenosi bryłę z układu lokalnego (oś Z) do złożenia: początek, kierunek osi Z i X."""
    t = gp_Trsf()
    t.SetDisplacement(gp_Ax3(), gp_Ax3(gp_Pnt(*origin), gp_Dir(*z_dir), gp_Dir(*x_dir)))
    return t


def przesun(shape, t):
    return BRepBuilderAPI_Transform(shape, t, True).Shape()


def prostopadly(d):
    """Dowolny kierunek prostopadły do d (stały, żeby wynik był powtarzalny)."""
    a = (1.0, 0.0, 0.0) if abs(d[0]) < 0.9 else (0.0, 1.0, 0.0)
    v = gp_Vec(*d).Crossed(gp_Vec(*a))
    v.Normalize()
    return (v.X(), v.Y(), v.Z())


def pkt(p, d, s):
    return tuple(p[i] + s * d[i] for i in range(3))


def skalar(a, b):
    return sum(a[i] * b[i] for i in range(3))


def roznica(a, b):
    return tuple(a[i] - b[i] for i in range(3))


def bryla_bbox(shape):
    b = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, b, False, False)
    return b


def walce(shape, d, otwor=True, tol=0.03):
    """Ściany walcowe o średnicy d: lista (punkt osi, kierunek osi, [s_min, s_max] wierzchołków wzdłuż osi)."""
    out = []
    for f in fp.faces(shape):
        su = BRepAdaptor_Surface(f)
        if su.GetType() != GeomAbs_Cylinder or abs(2 * su.Cylinder().Radius() - d) > tol:
            continue
        if fp.is_hole(f) != otwor:
            continue
        ax = su.Cylinder().Axis()
        p = (ax.Location().X(), ax.Location().Y(), ax.Location().Z())
        dv = (ax.Direction().X(), ax.Direction().Y(), ax.Direction().Z())
        if dv < (0, 0, 0):
            dv = tuple(-q for q in dv)
        s = [skalar(roznica((v.X(), v.Y(), v.Z()), p), dv) for v in fp.vertices(f)]
        out.append((p, dv, (min(s), max(s))))
    return out


def na_osi(p0, d0, p, d, tol=0.05):
    """Czy walec (p, d) leży na osi (p0, d0)?"""
    if abs(abs(skalar(d0, d)) - 1) > 1e-4:
        return False
    w = roznica(p, p0)
    s = skalar(w, d0)
    return math.dist(w, tuple(s * q for q in d0)) < tol


def zakres_na_osi(walec_, p0, d0):
    """Zakres [s_min, s_max] walca w układzie osi (p0, d0)."""
    p, d, (a, b) = walec_
    s0 = skalar(roznica(p, p0), d0)
    sgn = 1.0 if skalar(d, d0) > 0 else -1.0
    return tuple(sorted((s0 + sgn * a, s0 + sgn * b)))


# ---------------------------------------------------------------------------
# Części drukowane w złożeniu
# ---------------------------------------------------------------------------
class Skladnik:
    def __init__(self, nazwa, rodzaj, lokalna, t, opis):
        self.nazwa, self.rodzaj, self.lokalna, self.t, self.opis = nazwa, rodzaj, lokalna, t, opis
        self.w_zlozeniu = przesun(lokalna, t)
        self.bbox = bryla_bbox(self.w_zlozeniu)


def wczytaj_druk():
    out = {}
    szkic = fp.propozycja_barku()
    for name, (fcstd, _, _) in base.PARTS.items():
        if fcstd != base.ASM:
            continue
        if name in szkic:
            plik, s, t = szkic[name]
            out[name] = Skladnik(f'DRUK_{plik}', 'druk', s, t, f'część drukowana, zamiast {name} (D18)')
            continue
        s = fp.read_step(os.path.join(PKG, 'cad/step', f'{name}.step'))
        out[name] = Skladnik(f'DRUK_{name}', 'druk', s, fp.polozenie(name), 'część drukowana')
    return out


def gniazda(sk):
    """Gniazda 607 części w złożeniu: (punkt osi, kierunek, s dna, kierunek wyjścia ±1)."""
    out = []
    for st in fp.find_seats(sk.w_zlozeniu):
        p = (st['p'].X(), st['p'].Y(), st['p'].Z())
        d = (st['dirn'].X(), st['dirn'].Y(), st['dirn'].Z())
        out.append((p, d, st['s_floor'], st['out']))
    return sorted(out, key=lambda g: (round(g[0][0] + g[1][0] * g[2], 1), g[2]))


def czolo_oporu(sk, p, d, s_lozyska):
    """Czoło występu Ø8,44 (opór tulejki / kołka) na osi (p, d), najbliżej łożyska: s wzdłuż osi."""
    best = None
    for w in walce(sk.w_zlozeniu, 10.0 * S, otwor=False):
        if na_osi(p, d, w[0], w[1]):
            a, b = zakres_na_osi(w, p, d)
            for s in (a, b):
                if best is None or abs(s - s_lozyska) < abs(best - s_lozyska):
                    best = s
    if best is None:
        raise RuntimeError(f'{sk.nazwa}: brak występu Ø{10 * S:.2f} na osi łożyska')
    return best


# ---------------------------------------------------------------------------
# Części kupowane (uproszczone bryły w układzie lokalnym)
# ---------------------------------------------------------------------------
def bryla_nema14(dl, kat_plaska=0.0):
    """Początek: czoło kołnierza, +Z: wał. Korpus w -Z. Płask wału po stronie kierunku kat_plaska (rad, od +X)."""
    n = NEMA14
    (d, l), (wym_d, l_pl) = n['wal'], n['plask']
    c = wym_d - d / 2                     # odległość płaska od osi
    t = gp_Trsf()
    t.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), kat_plaska)
    zbior = przesun(BRepPrimAPI_MakeBox(gp_Pnt(c, -d, l - l_pl), d, 2 * d, l_pl + 1).Shape(), t)
    wal = fp.cut(walec(d / 2, 0.0, l), [zbior])
    return suma(korpus(n['bok'], n['fazy'], -dl, 0.0), walec(n['pilot'][0] / 2, 0.0, n['pilot'][1]), wal)


def plask_otworu_d(sk, w):
    """Kierunek od osi otworu D (walec w) do płaskiej ściany w otworze, w układzie złożenia."""
    p, d, (s0, s1) = w
    for f in fp.faces(sk.w_zlozeniu):
        su = BRepAdaptor_Surface(f)
        if su.GetType() != GeomAbs_Plane:
            continue
        nz = su.Plane().Axis().Direction()
        if abs(skalar((nz.X(), nz.Y(), nz.Z()), d)) > 1e-4:
            continue
        loc = su.Plane().Location()
        r = roznica((loc.X(), loc.Y(), loc.Z()), p)
        r = roznica(r, tuple(skalar(r, d) * q for q in d))
        n = (nz.X(), nz.Y(), nz.Z())
        odl = abs(skalar(r, n))
        sv = [skalar(roznica((v.X(), v.Y(), v.Z()), p), d) for v in fp.vertices(f)]
        if 1.5 < odl < 2.5 and min(sv) > s0 - 0.6 and max(sv) < s1 + 0.6:
            return tuple((1 if skalar(r, n) > 0 else -1) * q for q in n)
    raise RuntimeError(f'{sk.nazwa}: nie znaleziono płaska w otworze D')


def bryla_bark():
    """Początek: czoło kołnierza przekładni, +Z: wał. Przekładnia i silnik w -Z."""
    b = BARK
    (bp, lp), (bok, ls) = b['przekladnia'], b['silnik']
    return suma(korpus(bok, b['fazy'], -lp - ls, -lp), korpus(bp, b['fazy'], -lp, 0.0),
                walec(b['czop'][0] / 2, 0.0, b['czop'][1]), walec(b['wal'][0] / 2, 0.0, b['wal'][1]))


def bryla_lozyska():
    """Początek: czoło łożyska, +Z: szerokość."""
    D, d, B = LOZ
    return fp.ring(d / 2, D / 2, 0.0, B)


def bryla_kola(zeby):
    """Początek: środek zębów, +Z: strona piasty."""
    do, dk, dp, otw = GT2_KOLA[zeby]
    h, k, p = GT2_ZEBY / 2, GT2_KOLNIERZ, GT2_PIASTA
    s = suma(walec(dk / 2, -h - k, -h), walec(do / 2, -h, h), walec(dk / 2, h, h + k), walec(dp / 2, h + k, h + k + p))
    return fp.clean(fp.cut(s, [walec(otw / 2 + LUZ_OTWORU, -h - k - 1, h + k + p + 1)]))


def kolek(nazwa, p, d, s_oporu, kier, w_czesci, opis):
    """Stalowy kołek na osi (p, d): w_czesci w głąb od opory i KOLEK_WYSTAJE w stronę łożyska (kier = ±1 wzdłuż d)."""
    dz = tuple(kier * q for q in d)
    dl = w_czesci + fp.KOLEK_WYSTAJE
    return Skladnik(nazwa, 'kolek', walec(KOLEK_FI / 2, 0.0, dl), umiesc(pkt(p, d, s_oporu - kier * w_czesci), dz, prostopadly(dz)),
                    f'pręt Ø7 h9 × {dl:.0f}, {w_czesci:.0f} mm w {opis}')


def mocowanie_silnika(sk, d_pilot, cel):
    """Oś silnika z otworu centrującego i czoło kołnierza z 4 otworów Ø3,4 (strona korpusu: z dala od celu).

    Zwraca (początek na czole, kierunek wału, kierunek boku kwadratu).
    """
    pil = walce(sk.w_zlozeniu, d_pilot)
    if not pil:
        raise RuntimeError(f'{sk.nazwa}: brak otworu Ø{d_pilot}')
    p0, d0, _ = pil[0]
    sruby = []
    for w in walce(sk.w_zlozeniu, 3.40):
        if abs(abs(skalar(w[1], d0)) - 1) < 1e-4:
            r = roznica(w[0], p0)
            r = roznica(r, tuple(skalar(r, d0) * q for q in d0))
            if 12.0 < math.hypot(*r) < 22.0:
                sruby.append((w, r))
    if len(sruby) != 4:
        raise RuntimeError(f'{sk.nazwa}: {len(sruby)} otworów Ø3,4 wokół osi silnika zamiast 4')
    zakres = [s for w, _ in sruby for s in zakres_na_osi(w, p0, d0)]
    wal = 1.0 if skalar(roznica(cel, p0), d0) > 0 else -1.0
    d = tuple(wal * q for q in d0)
    s_czola = min(zakres) if wal > 0 else max(zakres)
    # bok kwadratu: od otworu do najbliższego sąsiada (rozstaw 26 mm)
    (_, r1), rest = sruby[0], [r for _, r in sruby[1:]]
    r2 = min(rest, key=lambda r: math.dist(r, r1))
    bok = roznica(r2, r1)
    n = math.hypot(*bok)
    if abs(n - 26.0) > 0.3:
        raise RuntimeError(f'{sk.nazwa}: rozstaw otworów silnika {n:.2f} mm zamiast 26')
    return pkt(p0, d0, s_czola), d, tuple(q / n for q in bok)


# ---------------------------------------------------------------------------
# Kolizje
# ---------------------------------------------------------------------------
def nachodza(a, b):
    return not a.bbox.IsOut(b.bbox)


def wspolna(a, b):
    s = BRepAlgoAPI_Common(a.w_zlozeniu, b.w_zlozeniu).Shape()
    return s, fp.volume(s)


def luz(sk, inne, zasieg=5.0, pomin=()):
    """Najmniejsza odległość bryły do innych (tylko te w zasięgu bbox): (mm, nazwa)."""
    b = Bnd_Box()
    b.Add(sk.bbox)
    b.Enlarge(zasieg)
    best = (zasieg, '-')
    for o in inne:
        if o.nazwa == sk.nazwa or o.nazwa in pomin or b.IsOut(o.bbox):
            continue
        d = BRepExtrema_DistShapeShape(sk.w_zlozeniu, o.w_zlozeniu)
        if d.IsDone() and d.Value() < best[0]:
            best = (d.Value(), o.nazwa)
    return best


def kolizje_z(sk, inne):
    """Łączna wspólna objętość bryły z innymi (do wyboru strony piasty koła)."""
    v = 0.0
    for o in inne:
        if o.nazwa == sk.nazwa or not nachodza(sk, o):
            continue
        v += max(0.0, wspolna(sk, o)[1])
    return v


# ---------------------------------------------------------------------------
# Złożenie
# ---------------------------------------------------------------------------
def zbuduj():
    druk = wczytaj_druk()
    sk = []   # kolejność w drzewku: części drukowane, potem kupowane, potem kolizje

    # --- łożyska w gniazdach (oś 1, 2, 3, 5) ---
    loz = []   # (nazwa, punkt osi, kierunek, s dna, wyjście)
    for name, nazwy in (('1_zebatka_108', ['os1']), ('2_zebatka_108', ['os2_lewe', 'os2_prawe']),
                        ('3_zebatka_54', ['os3']), ('5_zebatka_54', ['os5_strona_silnika', 'os5_strona_klapy'])):
        g = gniazda(druk[name])
        if len(g) != len(nazwy):
            raise RuntimeError(f'{name}: {len(g)} gniazd 607 zamiast {len(nazwy)}')
        loz += [(n,) + x for n, x in zip(nazwy, g)]
    # oś 1: gniazdo jest głębsze od łożyska z oporem (fp.GNIAZDO_607_GLEBIEJ), więc łożysko leży na oporze w podstawie,
    # a nie na dnie gniazda
    n1, p1, d1, s1, wyj1 = loz[0]
    s_op1 = czolo_oporu(druk['1_podstawa_duza'], p1, d1, s1 + wyj1 * LOZ[2])
    luz_dna = wyj1 * (s_op1 - s1) - LOZ[2]
    if not 0 < luz_dna < 1.0:
        raise RuntimeError(f'oś 1: między łożyskiem na oporze a dnem gniazda {luz_dna:.2f} mm')
    loz[0] = (n1, p1, d1, s_op1 - wyj1 * LOZ[2], wyj1)

    # --- koło pośrednie osi 3 między oporami w 3_ramie_glowne (tulejka) i 3_ramie_klapa (kołek) ---
    glowne, klapa = druk['3_ramie_glowne'], druk['3_ramie_klapa']
    j2, j3 = fp.os_kola('2_zebatka_108'), fp.os_kola('3_zebatka_54')    # koło leży na prostej J3-J2 (fp.zadanie7)
    k = fp.ROZSTAW_OS3_ST2 / math.dist((j3.Y(), j3.Z()), (j2.Y(), j2.Z()))
    os_pos = (j3.Y() + k * (j2.Y() - j3.Y()), j3.Z() + k * (j2.Z() - j3.Z()))
    oto = [w for w in walce(glowne.w_zlozeniu, fp.WKLADKA_M25_OTWOR) if abs(abs(w[1][0]) - 1) < 1e-4
           and math.dist(w[0][1:], os_pos) < 0.05]
    if len(oto) != 1:
        raise RuntimeError('3_ramie_glowne: nie znaleziono otworu wkładki M2,5 na osi koła pośredniego')
    p_pos, d_pos = oto[0][0], (1.0, 0.0, 0.0)
    s_g = czolo_oporu(glowne, p_pos, d_pos, -1e3)   # czoło występu od strony koła (mniejsze x)
    s_k = czolo_oporu(klapa, p_pos, d_pos, 1e3)     # opora kołka w klapie od strony koła (większe x)
    fc, body = fp.NOWE['3_kolo_posrednie_54_27']
    kp_lok = fp.read_step(os.path.join(PKG, 'cad/step/3_kolo_posrednie_54_27.step'))
    szer = fp.bbox(kp_lok)[2]
    # wieniec 27 w stronę 3_zebatka_54 (od strony 3_ramie_glowne): lokalne Z koła = -x złożenia
    t_kp = umiesc(pkt(p_pos, d_pos, s_g), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
    kp = Skladnik('DRUK_3_kolo_posrednie_54_27', 'druk', kp_lok, t_kp,
                  f'część drukowana, między oporami: x {p_pos[0] + s_k:.2f} … {p_pos[0] + s_g:.2f}')
    if abs((s_g - s_k) - szer) > 0.06:
        raise RuntimeError(f'koło pośrednie {szer:.2f} mm, odstęp oporów {s_g - s_k:.2f} mm')
    g = gniazda(kp)
    if len(g) != 2:
        raise RuntimeError('koło pośrednie: oczekiwano 2 gniazd 607')
    loz += [(n,) + x for n, x in zip(['kolo_posrednie_strona_klapy', 'kolo_posrednie_strona_ramienia'], g)]

    # pasmo 54 koła pośredniego (lokalnie od dołu: 0,84 .. 12,5 z górnym kołnierzem 1 mm)
    raw = base.scaled(base.load(fc, body).Located(TopLoc_Location()))
    (a54, b54), = {(round(a, 3), round(b, 3)) for a, b in fp.outer_cylinders(raw, fp.KOLO_POSREDNIE[0][1] * S)}
    srodek54 = (a54 + b54 - fp.KOLNIERZ_GORNY_54) / 2
    p = gp_Pnt(0, 0, srodek54).Transformed(t_kp)
    pasmo_pos54 = (p.X(), p.Y(), p.Z())

    for name in base.PARTS:
        if name in druk:
            sk.append(druk[name])
    sk.append(kp)

    # --- tulejki (drukowane) w łożyskach bez czopa: od czoła występu przez szerokość łożyska ---
    tul_lok = fp.read_step(os.path.join(PKG, 'cad/step/tulejka_lozyska_607.step'))
    tul_dl = fp.bbox(tul_lok)[2]
    lozd = {n: (p, d, s, o) for n, p, d, s, o in loz}
    for n_loz, oparcie, nazwa in (('os2_prawe', druk['2_stojak_prawy_silnik'], 'os2'),
                                  ('os3', druk['3_lokiec_silnik'], 'os3'),
                                  ('os5_strona_silnika', druk['4_przedramie_silnik'], 'os5_strona_silnika'),
                                  ('os5_strona_klapy', druk['4_przedramie_klapa'], 'os5_strona_klapy'),
                                  ('kolo_posrednie_strona_ramienia', glowne, 'kolo_posrednie')):
        p, d, s_dna, wyj = lozd[n_loz]
        s_c = s_dna + wyj * LOZ[2] / 2
        s_op = czolo_oporu(oparcie, p, d, s_c)
        kier = 1.0 if s_c > s_op else -1.0
        dz = tuple(kier * q for q in d)
        # osobna kopia bryły: każdy komponent ma w pliku własną część i własną nazwę
        sk.append(Skladnik(f'DRUK_tulejka_lozyska_607_{nazwa}', 'druk', BRepBuilderAPI_Copy(tul_lok).Shape(),
                           umiesc(pkt(p, d, s_op), dz, prostopadly(dz)),
                           f'część drukowana: tulejka {tul_dl:.1f} mm od występu {oparcie.nazwa[5:]}'))

    zakupy = []
    # --- łożyska 607 ---
    for n, p, d, s_dna, wyj in loz:
        dz = tuple(wyj * q for q in d)
        zakupy.append(Skladnik(f'ZAKUP_lozysko_607_{n}', 'lozysko', bryla_lozyska(),
                               umiesc(pkt(p, d, s_dna), dz, prostopadly(dz)),
                               '607ZZ 7 × 19 × 6, ' + ('na oporze w 1_podstawa_duza' if n == 'os1' else 'od dna gniazda')))

    # --- silniki NEMA 14 i koła 16 zębów ---
    pasma = {n: fp.pasmo_zebow(n) for n in fp.KOLA_GT2}
    w4s = walce(druk['4_na_wal_silnika'].w_zlozeniu, 5.05)   # otwór D: część okrągła + łuk przy płasku
    w4 = w4s[0]
    for w in w4s[1:]:
        if not na_osi(w4[0], w4[1], w[0], w[1]):
            raise RuntimeError('4_na_wal_silnika: ściany Ø5,05 nie na jednej osi')
        z = zakres_na_osi(w, w4[0], w4[1])
        w4 = (w4[0], w4[1], (min(w4[2][0], z[0]), max(w4[2][1], z[1])))
    wal4 = pkt(w4[0], w4[1], sum(w4[2]) / 2)    # środek otworu na wał
    silniki = (('os1', druk['1_gora_podstawy_silnik'], 25.31, pasma['1_zebatka_108'][0]),
               ('os3', glowne, 25.31, pasmo_pos54),
               ('os4', druk['4_przejscie_lokiec'], 22.4, wal4),
               ('os5', druk['4_przedramie_silnik'], 22.4, pasma['5_zebatka_54'][0]))
    kola = []
    for os_, czesc, d_pil, cel in silniki:
        o, dz, dx = mocowanie_silnika(czesc, d_pil, cel)
        opis = (f'NEMA 14, {NEMA14_DL[os_]:.0f} mm, wał Ø5 × {NEMA14["wal"][1]:.0f} z płaskiem '
                f'{NEMA14["plask"][0]:.1f}, na {czesc.nazwa[5:]}')
        if os_ == 'os3':
            ozn, _, mom, prad, masa = SILNIKI_LOKCIA[SILNIK_LOKCIA]
            opis += f'; {ozn}: {mom:.2f} N·m, {prad} A, {masa * 1000:.0f} g'
        kat = 0.0
        if os_ == 'os4':   # płask wału na płask otworu D w 4_na_wal_silnika
            n = plask_otworu_d(druk['4_na_wal_silnika'], w4)
            dy = tuple(gp_Vec(*dz).Crossed(gp_Vec(*dx)).Coord())
            kat = math.atan2(skalar(n, dy), skalar(n, dx))
            zo = zakres_na_osi(w4, o, dz)
            opis += (f'; otwór D w 4_na_wal_silnika od {zo[0]:.2f} do {zo[1]:.1f} mm od kołnierza, '
                     f'płask wału obrócony na płask otworu')
        zakupy.append(Skladnik(f'ZAKUP_NEMA14_{os_}', 'nema14', bryla_nema14(NEMA14_DL[os_], kat),
                               umiesc(o, dz, dx), opis))
        if os_ != 'os4':   # oś 4: silnik wprost na osi, bez paska
            kola.append((f'ZAKUP_kolo_GT2_16z_{os_}', 16, o, dz, skalar(roznica(cel, o), dz), zakupy[-1].nazwa))

    # --- silnik barku z przekładnią (PRZYBLIŻENIE) i koło 20 zębów pod osią J2 ---
    # korpus w stronę +x (okno prawego stojaka), wał w -x (pasek)
    (pj2, dj2, _, _) = lozd['os2_lewe'][0:4]
    srodek2 = pasma['2_zebatka_108'][0]
    dz_bark = tuple(-q for q in dj2)
    if fp.UCHWYT_BARKU == 'nowy':   # oś otworu na czop, czoło kołnierza na ściance uchwytu od strony silnika
        (konce,) = fp.konce_otworow(druk['2_trzymacz_silnika'].w_zlozeniu, fp.UCHWYT_CZOP_D)
        o_bark = max(((p.X(), p.Y(), p.Z()) for p in konce), key=lambda p: skalar(p, dj2))
        pod_j2 = pj2[2] - o_bark[2]
    else:                           # nad starym 2_trzymacz_silnika; czoło: koło + piasta + 2,5 mm od zębów
        pod_j2 = BARK_POD_J2
        s_czola = skalar(roznica(srodek2, pj2), dj2) + GT2_ZEBY / 2 + GT2_KOLNIERZ + GT2_PIASTA + 2.5
        o_bark = pkt((pj2[0], pj2[1], pj2[2] - pod_j2), dj2, s_czola)
    zakupy.append(Skladnik('ZAKUP_NEMA17_przekladnia_os2_PRZYBLIZENIE', 'bark', bryla_bark(),
                           umiesc(o_bark, dz_bark, (0.0, 1.0, 0.0)),
                           f'17HS19-1684S-MG5, NEMA 17 + przekładnia 5:1, 48 + 40 mm, wał Ø8 × 21,5, czop Ø25; '
                           f'kwadrat przekładni 42 i okrąg M4 Ø35 do potwierdzenia (oś {pod_j2:.1f} mm pod J2)'))
    kola.append(('ZAKUP_kolo_GT2_20z_os2', 20, o_bark, dz_bark, skalar(roznica(srodek2, o_bark), dz_bark),
                 zakupy[-1].nazwa))

    # --- stalowy kołek Ø7 w otworze Ø7 × 12 w 2_stojak_lewy (RAMIE.md D2, wariant b) ---
    p, d, s_dna, wyj = lozd['os2_lewe']      # koniec kołka równo z wewnętrznym czołem łożyska
    zakupy.append(kolek('ZAKUP_kolek_stalowy_fi7_os2', p, d, s_dna + wyj * fp.KOLEK_WYSTAJE, -wyj, fp.KOLEK_STALOWY['2_stojak_lewy'][2],
                        '2_stojak_lewy (RAMIE.md D2)'))
    # --- kołki w 1_podstawa_duza (na wylot, od spodu trzyma je płyta bazy) i w 3_ramie_klapa (RAMIE.md D24) ---
    zakupy.append(kolek('ZAKUP_kolek_stalowy_fi7_os1', p1, d1, s_op1, -wyj1, fp.KOLEK_W_NASADZIE['1_podstawa_duza'], '1_podstawa_duza (RAMIE.md D24)'))
    zakupy.append(kolek('ZAKUP_kolek_stalowy_fi7_kolo_posrednie', p_pos, d_pos, s_k, 1.0, fp.KOLEK_W_NASADZIE['3_ramie_klapa'],
                        '3_ramie_klapa (RAMIE.md D24)'))

    # --- koła pasowe: piasta w stronę silnika, a jeśli tam koliduje, odwrotnie ---
    for nazwa, zeby, o, dz, s, silnik in kola:
        srodek = pkt(o, dz, s)
        warianty = []
        for strona in (-1.0, 1.0):   # -1: piasta w stronę silnika (lokalne +Z = -wał)
            z = tuple(strona * q for q in dz)
            k = Skladnik(nazwa, 'kolo', bryla_kola(zeby), umiesc(srodek, z, prostopadly(z)),
                         f'GT2 {zeby} z., otwór {GT2_KOLA[zeby][3]:.0f}, środek zębów na środku wieńca koła napędzanego')
            warianty.append((kolizje_z(k, sk + zakupy), strona, k))
        v, strona, k = min(warianty, key=lambda w: (w[0] > PROG_KOLIZJI, w[0] if w[0] > PROG_KOLIZJI else 0, w[1]))
        k.opis += ', piasta ' + ('od silnika' if strona > 0 else 'do silnika')
        lz = luz(k, sk + zakupy, pomin=(silnik,))   # wał własnego silnika: luz otworu 0,02
        k.opis += ('; luz do najbliższej części poza własnym silnikiem '
                   + (f'{lz[0]:.2f} mm ({lz[1]})' if lz[1] != '-' else '> 5 mm'))
        zakupy.append(k)

    # --- płyta bazy, kątowniki, pasy i dystanse (D23, WSTĘPNE: wymiary bazy ze zdjęć) ---
    if PLYTA_BAZY:
        spod = min(druk[n].bbox.CornerMin().Z() for n in ('1_podstawa_duza', '1_podstawa_silnik_dol'))
        zakupy += [Skladnik(*x) for x in plyta_bazy.do_zlozenia(PLYTA_BAZY, spod)]
    return sk + zakupy


def szukaj_kolizji(sk):
    kol, zam, styki = [], [], 0
    for i, a in enumerate(sk):
        for b in sk[i + 1:]:
            if not nachodza(a, b):
                continue
            s, v = wspolna(a, b)
            if v <= PROG_KOLIZJI:
                styki += v > 1e-6
                continue
            klucz = frozenset((a.nazwa, b.nazwa))
            if klucz in ZAMIERZONE:
                zam.append((a.nazwa, b.nazwa, v, ZAMIERZONE[klucz]))
                continue
            kol.append((a, b, s, v))
    return kol, zam, styki


# ---------------------------------------------------------------------------
# Zapis XCAF
# ---------------------------------------------------------------------------
def kolor(rgb):
    return Quantity_Color(*rgb, Quantity_TypeOfColor.Quantity_TOC_sRGB)


def zapisz(sk, path):
    app = XCAFApp_Application.GetApplication_s()
    doc = TDocStd_Document(TCollection_ExtendedString('MDTV-XCAF'))
    app.InitDocument(doc)
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    top = st.NewShape()
    TDataStd_Name.Set_s(top, TCollection_ExtendedString(NAZWA_ZLOZENIA))
    for s in sk:
        proto = st.AddShape(s.lokalna, False, False)
        TDataStd_Name.Set_s(proto, TCollection_ExtendedString(s.nazwa))
        for typ in (XCAFDoc_ColorType.XCAFDoc_ColorGen, XCAFDoc_ColorType.XCAFDoc_ColorSurf):
            ct.SetColor(proto, kolor(KOLORY[s.rodzaj]), typ)
        comp = st.AddComponent(top, proto, TopLoc_Location(s.t))
        TDataStd_Name.Set_s(comp, TCollection_ExtendedString(s.nazwa))
    st.UpdateAssemblies()
    Interface_Static.SetCVal_s('write.step.schema', 'AP214IS')
    Interface_Static.SetIVal_s('write.surfacecurve.mode', 0)
    w = STEPCAFControl_Writer()
    w.SetColorMode(True)
    w.SetNameMode(True)
    w.SetLayerMode(False)
    if not w.Transfer(doc, STEPControl_AsIs):
        sys.exit('STOP: nie udało się przenieść złożenia do STEP')
    if w.Write(path) != IFSelect_RetDone:
        sys.exit(f'STOP: nie udało się zapisać {path}')


def nazwa(label):
    n = TDataStd_Name()
    if label.FindAttribute(TDataStd_Name.GetID_s(), n):
        return n.Get().ToExtString()
    return ''


def kolor_etykiety(ct, st, label):
    c = Quantity_Color()
    for typ in (XCAFDoc_ColorType.XCAFDoc_ColorSurf, XCAFDoc_ColorType.XCAFDoc_ColorGen):
        if ct.GetColor_s(label, typ, c):
            return c
    subs = TDF_LabelSequence()
    st.GetSubShapes_s(label, subs)
    for i in range(1, subs.Length() + 1):
        for typ in (XCAFDoc_ColorType.XCAFDoc_ColorSurf, XCAFDoc_ColorType.XCAFDoc_ColorGen):
            if ct.GetColor_s(subs.Value(i), typ, c):
                return c
    shape = st.GetShape_s(label)
    ex = TopExp_Explorer(shape, TopAbs_SOLID)
    while ex.More():
        for typ in (XCAFDoc_ColorType.XCAFDoc_ColorSurf, XCAFDoc_ColorType.XCAFDoc_ColorGen):
            if ct.GetColor(ex.Current(), typ, c):
                return c
        ex.Next()
    return None


def wczytaj(path):
    """Plik czytany od nowa: lista (nazwa komponentu, nazwa części, bryła w złożeniu, kolor sRGB albo None)."""
    app = XCAFApp_Application.GetApplication_s()
    doc = TDocStd_Document(TCollection_ExtendedString('MDTV-XCAF'))
    app.InitDocument(doc)
    r = STEPCAFControl_Reader()
    r.SetColorMode(True)
    r.SetNameMode(True)
    if r.ReadFile(path) != IFSelect_RetDone or not r.Transfer(doc):
        sys.exit(f'STOP: nie mogę wczytać {path}')
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    free = TDF_LabelSequence()
    st.GetFreeShapes(free)
    if free.Length() != 1:
        sys.exit(f'STOP: w pliku {free.Length()} złożeń zamiast 1')
    top = free.Value(1)
    comps = TDF_LabelSequence()
    st.GetComponents_s(top, comps, False)
    out = []
    for i in range(1, comps.Length() + 1):
        c = comps.Value(i)
        ref = TDF_Label()
        st.GetReferredShape_s(c, ref)
        col = kolor_etykiety(ct, st, ref)
        if col is None:
            col = kolor_etykiety(ct, st, c)
        rgb = None if col is None else tuple(Quantity_Color.Convert_LinearRGB_To_sRGB_s(v)
                                             for v in (col.Red(), col.Green(), col.Blue()))
        out.append((nazwa(c) or nazwa(ref), nazwa(ref), st.GetShape_s(c), rgb))
    return nazwa(top), out


# ---------------------------------------------------------------------------
# Podglądy PNG (z pliku wczytanego od nowa)
# ---------------------------------------------------------------------------
LEGENDA = [('części drukowane (DRUK_)', 'druk'), ('NEMA 14', 'nema14'),
           ('silnik barku z przekładnią (PRZYBLIŻENIE)', 'bark'), ('łożyska 607', 'lozysko'),
           ('koła pasowe GT2 16/20 z.', 'kolo'), ('stalowe kołki Ø7', 'kolek'), ('płyta bazy (wstępna)', 'plyta'), ('kątowniki', 'katownik'),
           ('pasy i dystanse', 'pas'),
           ('kolizje', 'kolizja')]


def podglad(czesci, out, kierunek, srodek=None, rozmiar=None, przezroczysty_druk=False, tytul='',
            szer=1400, wys=1100):
    import vtk
    import preview
    ren = vtk.vtkRenderer()
    ren.SetBackground(1, 1, 1)
    gora = vtk.vtkRenderer()   # kolizje rysowane na wierzchu, żeby były widoczne także wewnątrz brył
    gora.SetLayer(1)
    bounds = [1e9, -1e9] * 3
    for nazwa_, shape, rgb in czesci:
        pd = preview.to_polydata(shape, 0.08)
        nrm = vtk.vtkPolyDataNormals()
        nrm.SetInputData(pd)
        nrm.SetFeatureAngle(35)
        nrm.Update()
        m = vtk.vtkPolyDataMapper()
        m.SetInputConnection(nrm.GetOutputPort())
        a = vtk.vtkActor()
        a.SetMapper(m)
        a.GetProperty().SetColor(*rgb)
        a.GetProperty().SetSpecular(0.15)
        if przezroczysty_druk and nazwa_.startswith('DRUK_'):
            a.GetProperty().SetOpacity(0.22)
        if nazwa_.startswith('KOLIZJA_'):
            a.GetProperty().SetOpacity(0.9)
            gora.AddActor(a)
        else:
            ren.AddActor(a)
        b = pd.GetBounds()
        for i in range(3):
            bounds[2 * i] = min(bounds[2 * i], b[2 * i])
            bounds[2 * i + 1] = max(bounds[2 * i + 1], b[2 * i + 1])
    if przezroczysty_druk:
        ren.SetUseDepthPeeling(1)
        ren.SetMaximumNumberOfPeels(8)
    y = wys - 40
    for opis, rodzaj in LEGENDA:
        sq = vtk.vtkTextActor()
        sq.SetInput('■')
        sq.GetTextProperty().SetFontSize(26)
        sq.GetTextProperty().SetColor(*KOLORY[rodzaj])
        sq.GetTextProperty().SetFontFamily(4)   # VTK_FONT_FILE
        sq.GetTextProperty().SetFontFile('C:/Windows/Fonts/arial.ttf')
        sq.GetTextProperty().SetBackgroundColor(1, 1, 1)
        sq.GetTextProperty().SetBackgroundOpacity(0.85)
        sq.SetDisplayPosition(14, y - 3)
        ren.AddViewProp(sq)
        tx = vtk.vtkTextActor()
        tx.SetInput(opis)
        tx.GetTextProperty().SetFontSize(20)
        tx.GetTextProperty().SetColor(0.1, 0.1, 0.1)
        tx.GetTextProperty().SetFontFamily(4)
        tx.GetTextProperty().SetFontFile('C:/Windows/Fonts/arial.ttf')
        tx.GetTextProperty().SetBackgroundColor(1, 1, 1)
        tx.GetTextProperty().SetBackgroundOpacity(0.85)
        tx.SetDisplayPosition(44, y)
        ren.AddViewProp(tx)
        y -= 30
    if tytul:
        tt = vtk.vtkTextActor()
        tt.SetInput(tytul)
        tt.GetTextProperty().SetFontSize(22)
        tt.GetTextProperty().SetColor(0, 0, 0)
        tt.GetTextProperty().SetFontFamily(4)
        tt.GetTextProperty().SetFontFile('C:/Windows/Fonts/arial.ttf')
        tt.GetTextProperty().SetBackgroundColor(1, 1, 1)
        tt.GetTextProperty().SetBackgroundOpacity(0.85)
        tt.SetDisplayPosition(14, 14)
        ren.AddViewProp(tt)
    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.SetAlphaBitPlanes(1)
    win.SetMultiSamples(0)
    win.SetNumberOfLayers(2)
    win.AddRenderer(ren)
    win.AddRenderer(gora)
    win.SetSize(szer, wys)
    cam = ren.GetActiveCamera()
    cam.SetParallelProjection(True)
    gora.SetActiveCamera(cam)
    f = srodek or tuple((bounds[2 * i] + bounds[2 * i + 1]) / 2 for i in range(3))
    cam.SetFocalPoint(*f)
    cam.SetPosition(*(f[i] + 1000 * kierunek[i] for i in range(3)))
    cam.SetViewUp(0, 0, 1)
    ren.ResetCamera()
    cam.SetFocalPoint(*f)
    cam.SetPosition(*(f[i] + 1000 * kierunek[i] for i in range(3)))
    if rozmiar:
        cam.SetParallelScale(rozmiar)
    ren.ResetCameraClippingRange()
    win.Render()
    grab = vtk.vtkWindowToImageFilter()
    grab.SetInput(win)
    grab.Update()
    png = vtk.vtkPNGWriter()
    png.SetFileName(out)
    png.SetInputConnection(grab.GetOutputPort())
    png.Write()


def main():
    global PKG
    sys.stdout.reconfigure(errors='replace')
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    base.SRC, PKG = sys.argv[1], sys.argv[2]
    fp.PKG = PKG

    sk = zbuduj()
    kol, zam, styki = szukaj_kolizji(sk)
    for i, (a, b, s, v) in enumerate(kol, 1):
        sk.append(Skladnik(f'KOLIZJA_{i:02d}_{a.nazwa}_x_{b.nazwa}', 'kolizja', s, gp_Trsf(),
                           f'wspólna objętość {v:.1f} mm3'))

    print(f'{"komponent":58s} {"kolor":8s} opis')
    for s in sk:
        print(f'{s.nazwa:58s} {s.rodzaj:8s} {s.opis}')
    print(f'\nKolizje (wspólna objętość > {PROG_KOLIZJI} mm3): {len(kol)}')
    for a, b, s, v in kol:
        bb = bryla_bbox(s)
        c0, c1 = bb.CornerMin(), bb.CornerMax()
        print(f'  {a.nazwa} x {b.nazwa}: {v:.1f} mm3, obszar x {c0.X():.1f}…{c1.X():.1f}, '
              f'y {c0.Y():.1f}…{c1.Y():.1f}, z {c0.Z():.1f}…{c1.Z():.1f}')
    for a, b, v, why in zam:
        print(f'  zamierzone: {a} x {b}: {v:.1f} mm3 ({why})')
    print(f'  styki (0 < V <= {PROG_KOLIZJI} mm3, pominięte): {styki}')

    path = os.path.join(PKG, WYNIK)
    zapisz(sk, path)
    print(f'\nZapisano {WYNIK}: {len(sk)} komponentów, {os.path.getsize(path) / 1e6:.1f} MB')

    # kontrola: plik czytany od nowa ma te same komponenty, nazwy i kolory
    top, czytane = wczytaj(path)
    if top != NAZWA_ZLOZENIA or len(czytane) != len(sk):
        sys.exit(f'STOP: w pliku złożenie „{top}” z {len(czytane)} komponentami, oczekiwano {len(sk)}')
    zle = []
    for s, (n, n_ref, _, rgb) in zip(sk, czytane):
        want = KOLORY[s.rodzaj]
        if n != s.nazwa or n_ref != s.nazwa or rgb is None or max(abs(rgb[i] - want[i]) for i in range(3)) > 0.01:
            zle.append(f'{s.nazwa}: w pliku „{n}”/„{n_ref}”, kolor {rgb}')
    if zle:
        sys.exit('STOP: nazwy albo kolory nie zapisały się:\n  ' + '\n  '.join(zle))
    print(f'Kontrola po zapisie: {len(czytane)} komponentów, nazwy i kolory zgodne.')

    os.makedirs(os.path.join(PKG, PODGLADY), exist_ok=True)
    czesci = [(n, shape, rgb) for n, _, shape, rgb in czytane]
    widoki = [
        ('calosc.png', (1, -1, 0.8), None, None, False, 'całe złożenie (kolory z pliku STEP)'),
        ('calosc_tyl.png', (-1, 1, 0.6), None, None, False, 'całe złożenie od tyłu'),
        ('bark.png', (1, -1.3, 0.5), (20, 0, 100), 110, True, 'bark: silnik z przekładnią, koło 20 z., łożyska J2'),
        ('lokiec.png', (-1, -0.5, 0.35), (5, -85, 300), 115, True, 'ramię i łokieć: silnik osi 3, koło 16 z., koło pośrednie'),
        ('przedramie.png', (-1, -0.8, 0.4), (-60, -40, 390), 110, True, 'przedramię: silniki osi 4 i 5, łożyska J5'),
        ('podstawa.png', (0.6, -1, 0.7), (0, -60, 20), 110, True, 'podstawa: silnik osi 1, koło 16 z., łożysko osi 1'),
        ('wal_os4.png', (-1, -0.3, 0.5), (-59, -142, 403), 30, True, 'oś 4: wał silnika w otworze 4_na_wal_silnika (dno 25 mm od kołnierza)'),
    ]
    for plik, kier, sr, rozm, prz, tyt in widoki:
        podglad(czesci, os.path.join(PKG, PODGLADY, plik), kier, sr, rozm, prz,
                tyt + (' — wydruki przezroczyste' if prz else ''))
    print(f'Podglądy: {PODGLADY}/ ({len(widoki)} plików)')


if __name__ == '__main__':
    main()
