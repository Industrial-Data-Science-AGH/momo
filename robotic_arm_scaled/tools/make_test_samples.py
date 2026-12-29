#!/usr/bin/env python3
"""Próbki do wydruku testowego (zadanie 6): wycinki z poprawionych części + płytki z otworami.

Użycie (z katalogu robotic_arm_scaled, po fix_print.py):
    ..\\.venv\\Scripts\\python.exe tools\\make_test_samples.py <katalog 3d_models> .

Czyta cad/step/*.step, zapisuje cad/test/*.step i *.stl. Co drukować i jak oceniać: RAMIE.md rozdz. 3.
Wycinki biorą geometrię z gotowych części, więc zmiana luzu w fix_print.py + ponowny build/fix/ten skrypt
daje nowe próbki z nowym luzem.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fix_print as f  # noqa: E402
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common  # noqa: E402
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace,  # noqa: E402
                                BRepBuilderAPI_MakeWire)
from OCP.BRepMesh import BRepMesh_IncrementalMesh  # noqa: E402
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeRevol  # noqa: E402
from OCP.StlAPI import StlAPI_Writer  # noqa: E402
from OCP.gp import gp_Ax1, gp_Ax2, gp_Ax3, gp_Dir, gp_Pnt, gp_Vec  # noqa: E402

S = 27 / 32


def sector(O, Z, U, r0, r1, s0, s1, deg):
    """Wycinek pierścienia: oś (O, Z), promienie r0..r1, wzdłuż osi s0..s1, kąt deg od kierunku U (symetrycznie)."""
    Z = gp_Vec(Z.X(), Z.Y(), Z.Z()).Normalized()
    U = gp_Vec(U.X(), U.Y(), U.Z()).Normalized()
    rot = f.gp_Trsf()
    rot.SetRotation(gp_Ax1(O, gp_Dir(Z)), -math.radians(deg) / 2)
    U = U.Transformed(rot)

    def p(r, s):
        v = U.Multiplied(r) + Z.Multiplied(s)
        return gp_Pnt(O.X() + v.X(), O.Y() + v.Y(), O.Z() + v.Z())
    pts = [p(r0, s0), p(r1, s0), p(r1, s1), p(r0, s1)]
    w = BRepBuilderAPI_MakeWire()
    for i in range(4):
        w.Add(BRepBuilderAPI_MakeEdge(pts[i], pts[(i + 1) % 4]).Edge())
    face = BRepBuilderAPI_MakeFace(w.Wire(), True).Face()
    return BRepPrimAPI_MakeRevol(face, gp_Ax1(O, gp_Dir(Z)), math.radians(deg)).Shape()


def biggest(shape):
    s = sorted(f.solids(shape), key=lambda x: -abs(f.volume(x)))
    if not s:
        raise RuntimeError('pusty wycinek')
    return f.TopoDS.Solid(s[0])


def common(a, b):
    return biggest(BRepAlgoAPI_Common(a, b).Shape())


def write(out, name, shape):
    if not f.BRepCheck_Analyzer(shape).IsValid():
        raise RuntimeError(f'{name}: niepoprawna bryła')
    f.base.write_step(shape, os.path.join(out, f'{name}.step'))
    BRepMesh_IncrementalMesh(shape, f.STL_TOL, False, f.STL_KAT, True)
    w = StlAPI_Writer()
    w.ASCIIMode = False
    w.Write(shape, os.path.join(out, f'{name}.stl'))
    dx, dy, dz = f.bbox(shape)
    print(f'{name:32s} {dx:6.1f} x {dy:6.1f} x {dz:6.1f} mm  V={f.volume(shape) / 1000:6.2f} cm3', flush=True)


def gear_sample(part, z, deg, z0=-200.0, z1=200.0, dr_in=5.0):
    """Wycinek wieńca koła GT2 (oś Z części): od dna wrębów - dr_in do zewnątrz, wysokość z0..z1 (domyślnie cała)."""
    r_out = z * f.GT2_SKOK / math.pi / 2
    return common(part, sector(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1), gp_Dir(1, 0, 0), r_out - dr_in, r_out + 4.0,
                               z0, z1, deg))


def z_range(shape):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    b = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, b, False, False)
    return b.CornerMin().Z(), b.CornerMax().Z()


def race_frame(shape):
    """Oś i okrąg rowka bieżni (torus o promieniu rowka po zmianie)."""
    ro = f.KULKA_D / 2 + f.LUZ_KULKI
    for fa in f.faces(shape):
        a = f.BRepAdaptor_Surface(fa)
        if a.GetType() == f.GeomAbs_Torus and abs(a.Torus().MinorRadius() - ro) < 0.01:
            t = a.Torus()
            return t.Axis().Location(), t.Axis().Direction(), t.MajorRadius()
    raise RuntimeError('nie znaleziono rowka bieżni')


GLEB_WKLADKI = 4.2      # głębokość otworów pod wkładki w częściach
# żebra na tylnej krawędzi płytki wkładek: (Ø otworu, ścianka, x środka)
WKLADKI_ZEBRA = [(f.WKLADKA_M25_OTWOR, f.WKLADKA_M25_SCIANKA, 8.0), (f.WKLADKA_M25_OTWOR, f.ZEBATKA54_SCIANKA, 24.0),
                 (4.4, 3.0, 42.0)]
GLEB_WKLADKI_ZEBRO = 3.4  # otwór M2 w żebrze 4,22 mm w 3_lokiec_lacznik ma 3,4 mm głębokości


def plate_inserts():
    """Płytka 74 x 16 x 6: otwory pod wkładki jak w częściach (głębokość 4,2), od lewej:
    4,72 | 4,56 | 3,38 | 3,54 | 3,71 | 3,2 (M2, decyzja N6) | 3,2 na środku żebra 4,22 mm, głęboki na 3,4 mm:
    ścianka 0,51 mm z obu stron, jak w 3_lokiec_lacznik (otwór w ściance 4,22). Ścięty narożnik = lewa strona.
    Na tylnej krawędzi, od lewej (WKLADKI_ZEBRA): M2,5 Ø4,0 w ściance 1,6 | M2,5 Ø4,0 w ściance 1,0 (5_zebatka_54) |
    M3 Ø4,4 w grubym materiale (ścianka 3,0): czy ciaśniejszy otwór trzyma lepiej (f.WKLADKA_M3_OTWOR)."""
    d = [4.72, 4.56, 3.38, 3.54, 3.71, f.WKLADKA_M2_OTWOR]
    pl = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 74.0, 16.0, 6.0).Shape()
    tools = []
    for i, di in enumerate(d):
        tools.append(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(6 + 10.4 * i, 8, 6 - GLEB_WKLADKI), gp_Dir(0, 0, 1)),
                                              di / 2, GLEB_WKLADKI + 0.1).Shape())
    tools.append(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(68.75, 2.11, 6 - GLEB_WKLADKI_ZEBRO), gp_Dir(0, 0, 1)),
                                          f.WKLADKA_M2_OTWOR / 2, GLEB_WKLADKI_ZEBRO + 0.1).Shape())
    tools.append(BRepPrimAPI_MakeBox(gp_Pnt(63.5, 4.22, -0.1), 11.0, 12.0, 6.2).Shape())   # zostaje żebro 4,22
    for di, sc, x in WKLADKI_ZEBRA:
        r = di / 2 + sc                       # żebro o szerokości 2 r, otwór r od krawędzi płytki i r od końca żebra
        pl = f.fuse(pl, BRepPrimAPI_MakeBox(gp_Pnt(x - r, 15.0, 0), 2 * r, 1.0 + 2 * r, 6.0).Shape())
        tools.append(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, 16.0 + r, 6 - GLEB_WKLADKI), gp_Dir(0, 0, 1)),
                                              di / 2, GLEB_WKLADKI + 0.1).Shape())
    corner = BRepPrimAPI_MakeBox(gp_Pnt(-1, -1, -1), 4.0, 4.0, 8.0).Shape()
    rot = f.gp_Trsf()
    rot.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.radians(45))
    corner = f.BRepBuilderAPI_Transform(corner, rot, True).Shape()
    return biggest(f.clean(f.cut(pl, tools + [corner])))


def plate_clearance():
    """Płytka 2,53 mm (typowa ścianka po skalowaniu) z przelotami i gniazdami łbów, od lewej:
    M3 przelot 3,40 | M3 przelot 3,88 + gniazdo łba 6,92 gł. 1,2 | M2,5 przelot 2,78 + gniazdo 5,06 |
    M2 przelot 2,40 + gniazdo 4,20 | M4 przelot 4,72 + kanał nakrętki (szer. NAKRETKA_M4_S + LUZ_NAKRETKI)."""
    t = 2.53
    w_nut = f.NAKRETKA_M4_S + f.LUZ_NAKRETKI
    pl = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 64.0, 16.0, t).Shape()
    # na kanał nakrętki osobny klocek (jak „trzymacze_nakretki” u Pasia: 3 mm nad ścianką)
    pad = BRepPrimAPI_MakeBox(gp_Pnt(44, 0, t), 16.0, 16.0, 3.4).Shape()
    sh = f.fuse(pl, pad)
    tools = []
    holes = [(6, 3.40, None), (17, 3.88, 6.92), (28, 2.78, 5.06), (38, 2.40, 4.20)]
    for x, dc, dh in holes:
        tools.append(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, 8, -0.1), gp_Dir(0, 0, 1)), dc / 2, t + 0.2).Shape())
        if dh:
            tools.append(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, 8, t - 1.2), gp_Dir(0, 0, 1)), dh / 2,
                                                  1.3).Shape())
    tools.append(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(52, 8, -0.1), gp_Dir(0, 0, 1)), 4.72 / 2,
                                          t + 3.6).Shape())
    # kanał: szczelina między dwiema ściankami klocka (otwarta od góry, jak u Pasia), od krawędzi y=0 za otwór
    tools.append(BRepPrimAPI_MakeBox(gp_Pnt(52 - w_nut / 2, -0.1, t), w_nut, 8 + 4.5, 3.6).Shape())
    corner = BRepPrimAPI_MakeBox(gp_Pnt(-1, -1, -1), 4.0, 4.0, 8.0).Shape()
    rot = f.gp_Trsf()
    rot.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.radians(45))
    tools.append(f.BRepBuilderAPI_Transform(corner, rot, True).Shape())
    return biggest(f.cut(sh, tools))


def pocket_race_sample(part, n_kieszeni, dr=5.0):
    """Wycinek bieżni z kieszeniami (oś Z części): n_kieszeni pełnych kieszeni, brzegi wycinka w połowie ścianki
    między kieszeniami, promień okręgu kulek ± dr, cała grubość części."""
    ro = f.KULKA_D / 2 + f.LUZ_KULKI
    cs = []
    for fa in f.faces(part):
        a = f.BRepAdaptor_Surface(fa)
        if a.GetType() == f.GeomAbs_Sphere and abs(a.Sphere().Radius() - ro) < 0.01:
            cs.append(a.Sphere().Location())
    if len(cs) < 3:
        raise RuntimeError('nie znaleziono kieszeni bieżni')
    n = len({(round(c.X(), 2), round(c.Y(), 2)) for c in cs})          # liczba kieszeni (sfera może mieć 2 ściany)
    R = sum(math.hypot(c.X(), c.Y()) for c in cs) / len(cs)
    c0 = cs[0]
    pitch = 360.0 / n
    smp = common(part, sector(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1), gp_Dir(c0.X(), c0.Y(), 0), R - dr, R + dr,
                              -50, 50, n_kieszeni * pitch))
    return smp, n, R


def nema14_sample(hub_part, plate_part):
    """Pasowanie NEMA 14: (1) piasta 4_na_wal_silnika z otworem D (walec R7 wokół otworu, od wejścia do 2 mm za dno),
    (2) płyta silnika z 4_przejscie_lokiec: kwadrat 35 x 35 wokół otworu Ø22,4 (czop silnika) z 4 otworami Ø3,4
    (śruby M3, rozstaw 26). Piasta przesunięta obok płyty, wejściem otworu w płaszczyźnie spodu płyty: obie części
    leżą na stole tą samą stroną (oś otworów pionowo)."""
    p, dirn, v1, v2 = f.otwor_nieprzelotowy(hub_part, 5.05)
    hub = common(hub_part, sector(p, dirn, gp_Dir(1, 0, 0) if abs(dirn.X()) < 0.9 else gp_Dir(0, 1, 0),
                                  0.0, 7.0, v1 - 0.1, v2 + 2.0, 360))
    found = []
    for fa in f.faces(plate_part):
        a = f.BRepAdaptor_Surface(fa)
        if a.GetType() == f.GeomAbs_Cylinder and f.is_hole(fa) and abs(2 * a.Cylinder().Radius() - 22.4) < 0.05:
            found.append((a.Cylinder().Axis(), *sorted((a.FirstVParameter(), a.LastVParameter()))))
    if len(found) != 1:
        raise RuntimeError(f'4_przejscie_lokiec: otwór Ø22,4 znaleziono {len(found)} razy')
    ax, t0, t1 = found[0]
    O, Z = ax.Location(), ax.Direction()
    U = gp_Dir(gp_Vec(Z).Crossed(gp_Vec(1, 0, 0) if abs(Z.X()) < 0.9 else gp_Vec(0, 1, 0)))
    V = gp_Dir(gp_Vec(Z).Crossed(gp_Vec(U)))
    a = 17.5
    c = f.along(O, Z, t0 - 1.0, U, -a)
    c = gp_Pnt(c.X() - V.X() * a, c.Y() - V.Y() * a, c.Z() - V.Z() * a)
    box = BRepPrimAPI_MakeBox(gp_Ax2(c, Z, U), 2 * a, 2 * a, t1 - t0 + 1.0).Shape()
    plate = common(plate_part, box)
    # piasta obok płyty: wejście otworu na wysokości spodu płyty (t0), oś 32 mm od osi Ø22,4 wzdłuż U
    e = f.along(p, dirn, v1)
    dst = f.along(O, Z, t0, U, 32.0)
    tr = f.gp_Trsf()
    tr.SetDisplacement(gp_Ax3(e, dirn), gp_Ax3(dst, Z))   # oś otworu (od wejścia do dna) wzdłuż osi Ø22,4
    hub = f.BRepBuilderAPI_Transform(hub, tr, True).Shape()
    b = f.BRep_Builder()
    comp = f.TopoDS_Compound()
    b.MakeCompound(comp)
    b.Add(comp, plate)
    b.Add(comp, hub)
    return comp


def insert_pocket_sample(part):
    """Wycinek 4_przedramie_silnik (układ części): jeden dolny otwór pod wkładkę M2 (oś X, y = 18,56) i dwie kieszenie
    kulek obok, najcieńsza ścianka między nimi 0,51. Druk jak część: płaskim cięciem w dół, otworem do góry."""
    x0 = min(v.X() for v in f.vertices(part))
    z0 = min(v.Z() for v in f.vertices(part))
    smp = common(part, BRepPrimAPI_MakeBox(gp_Pnt(x0 - 1, 11.0, z0 - 1), gp_Pnt(3.2, 22.0, z0 + 8.0)).Shape())
    kule = {(round(a.Sphere().Location().X(), 1), round(a.Sphere().Location().Y(), 1))
            for a in (f.BRepAdaptor_Surface(q) for q in f.faces(smp)) if a.GetType() == f.GeomAbs_Sphere and abs(a.Sphere().Radius() - f.KULKA_D / 2 - f.LUZ_KULKI) < 0.01}
    otw = f.otwory_z_dnem(smp, f.WKLADKA_M2_OTWOR)
    if len(otw) != 1 or len(kule) != 2:
        raise RuntimeError(f'próbka wkładki M2: {len(otw)} otworów i {len(kule)} kieszeni zamiast 1 i 2')
    return smp


def main():
    f.base.SRC = sys.argv[1]
    pkg = sys.argv[2]
    out = os.path.join(pkg, 'cad/test')
    os.makedirs(out, exist_ok=True)
    rd = lambda n: f.read_step(os.path.join(pkg, 'cad/step', f'{n}.step'))  # noqa: E731

    # 1-2. zęby GT2
    write(out, 'probka_gt2_108', gear_sample(rd('1_zebatka_108'), 108, 25))
    write(out, 'probka_gt2_54', gear_sample(rd('5_zebatka_54'), 54, 50))
    # 2a. zęby GT2 27 koła pośredniego (wieniec 27: z 13,5-26,2; z kołnierzem 54 pod spodem i korpusem Ø25,3 nad)
    write(out, 'probka_gt2_27', gear_sample(rd('3_kolo_posrednie_54_27'), 27, 120, 12.5, 28.0, dr_in=3.0))

    # 3. gniazdo 607: pierścień wokół gniazda w 5_zebatka_54 (oś Z), dolne 8 mm; + czop 6,8 z 1_podstawa_duza
    g = rd('5_zebatka_54')
    r_seat = f.GNIAZDO_607_SR / 2
    z0, _ = z_range(g)
    seat = common(g, sector(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1), gp_Dir(1, 0, 0), 0.0, r_seat + 2.5, z0 - 1,
                            z0 + f.GNIAZDO_607_GLEB + 2.0, 360))
    write(out, 'probka_gniazdo_607', seat)
    p = rd('1_podstawa_duza')
    pin = None
    for fa in f.faces(p):
        a = f.BRepAdaptor_Surface(fa)
        if a.GetType() == f.GeomAbs_Cylinder and not f.is_hole(fa) and \
                abs(2 * a.Cylinder().Radius() - (f.LOZYSKO_607_d - f.LUZ_CZOPU)) < 0.01:
            ax = a.Cylinder().Axis()
            ts = [gp_Vec(ax.Location(), v).Dot(gp_Vec(ax.Direction())) for v in f.vertices(fa)]
            pin = (ax, min(ts), max(ts))
            break
    if pin is None:
        raise RuntimeError('nie znaleziono czopa 6,8 w 1_podstawa_duza')
    ax, t0, t1 = pin
    # czop + 3 mm podstawy pod nim (krążek R 10)
    O = ax.Location()
    U = gp_Dir(gp_Vec(ax.Direction()).Crossed(gp_Vec(1, 0, 0) if abs(ax.Direction().X()) < 0.9
                                                else gp_Vec(0, 1, 0)))
    # kierunek „w stronę materiału”: koniec czopa, który nie jest wolny
    lo_inside = f.inside(p, f.along(O, ax.Direction(), t0 - 1.0, U, 5.0))
    s0, s1 = (t0 - 3.0, t1 + 0.1) if lo_inside else (t0 - 0.1, t1 + 3.0)
    write(out, 'probka_czop_607', common(p, sector(O, ax.Direction(), U, 0.0, 10.0, s0, s1, 360)))

    # 4. bieżnia: 4_przejscie_przedramie (kieszenie w kołnierzykach + rowek) i 4_na_wal_silnika (rowek)
    for name, deg in (('4_przejscie_przedramie', 100), ('4_na_wal_silnika', 100)):
        sh = rd(name)
        O, Z, R = race_frame(sh)
        U = gp_Dir(gp_Vec(Z).Crossed(gp_Vec(1, 0, 0) if abs(Z.X()) < 0.9 else gp_Vec(0, 1, 0)))
        smp = common(sh, sector(O, Z, U, R - 5.0, R + 5.0, -8.0, 8.0, deg))
        write(out, f'probka_bieznia_{name.split("_", 1)[1]}', smp)

    # 4a. bieżnia 1 (oś 1): kieszenie z kołnierzykami w 1_gora_obrotowa, ścianka między kieszeniami 1,23 mm
    smp, n, R = pocket_race_sample(rd('1_gora_obrotowa'), 9)
    print(f'  1_gora_obrotowa: {n} kieszeni na R {R:.2f}, w próbce 9')
    write(out, 'probka_bieznia_gora_obrotowa', smp)

    # 4b. pasowanie NEMA 14: piasta z otworem D + płyta silnika z czopem Ø22,4 i otworami M3
    write(out, 'probka_nema14', nema14_sample(rd('4_na_wal_silnika'), rd('4_przejscie_lokiec')))

    # 5. płytki: wkładki, przeloty / łby / nakrętka
    write(out, 'probka_wkladki', plate_inserts())
    write(out, 'probka_przeloty_nakretka', plate_clearance())

    # 6. wkładka M2 obok kieszeni kulek: czy wtapianie nie wypycha ścianki do kieszeni
    write(out, 'probka_wkladka_m2_kieszenie', insert_pocket_sample(rd('4_przedramie_silnik')))


if __name__ == '__main__':
    main()
