#!/usr/bin/env python3
"""Tworzy zmniejszone pliki STEP i STL ramienia z plików FreeCAD oryginału.

Użycie:
    uv run --no-project --with cadquery-ocp \
        python tools/build_scaled_cad.py <katalog 3d_models> <katalog pakietu>

Każda część jest skalowana 27/32, a otwory, które muszą pasować do standardowych
części (łożyska 607, śruby i kołnierze NEMA 14, wał 5 mm), są powiększane do
wymiaru docelowego. Czego skrypt nie robi, opisuje cad/PARTS.md.
"""
import os
import sys
import tempfile
import zipfile

from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Builder
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.gp import gp_Ax2, gp_Pnt, gp_Trsf
from OCP.GProp import GProp_GProps
from OCP.Interface import Interface_Static
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
from OCP.StlAPI import StlAPI_Writer
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Compound, TopoDS_Shape

SRC = PKG = None  # ustawiane w main(); fix_print.py importuje ten moduł
SCALE = 27 / 32
ASM = 'pogladowe_zlozenie.FCStd'
CHW = '6_os_dlon/chwytak_koniec.FCStd'
PAL = '6_os_dlon/zebatki_chwytak.FCStd'

BEARING = {22.0: (19.15, 0.15)}  # gniazdo 607 (7x19x6), głębiej o 0,15 mm
MOTOR = {3.6: (3.4, 0.05)}  # śruby M3 silnika NEMA 14
PILOT = {25.0: (22.4, 0.05)}  # kołnierz silnika NEMA 14, Ø22
SHAFT = {5.0: (5.05, 0.05)}  # wał silnika 5 mm

# nazwa pliku: (plik FCStd, bryła, poprawki {średnica w oryginale: (docelowa, zapas)})
PARTS = {
    '1_podstawa_duza': (ASM, 'b_podstawa_duza_step1_001_', {}),
    '1_podstawa_silnik_dol': (ASM, 'b_podstawa_silnik_dol_step1_001_', {}),
    '1_gora_podstawy_silnik': (ASM, 'b_gora_podstawy_silnik_step1_001_', MOTOR),
    '1_gora_podstawy_nakladka': (ASM, 'b_gora_podstawy_nakladka_step1_001_', {}),
    '1_gora_podstawy_nie_obrotowa': (ASM, 'b_gora_podstawy_nie_obrotowa_bez_zebow_step1_001_', {}),
    '1_gora_obrotowa': (ASM, 'b_gora_obrotowa_bez_zebow_step1_001_', {}),
    '1_zebatka_108': (ASM, 'b_zebatka_bez_zebow_step1_001_', BEARING),
    '2_stojak_lewy': (ASM, 'b_stojaki_trzymajace_druga_os_nie_silnik_step1_001_', {}),
    '2_stojak_prawy_silnik': (ASM, 'b_stojaki_trzymajace_druga_os_step1_001_', {}),
    '2_laczenie_stojakow': (ASM, 'b_laczenie_stojakow_druga_os_step1_001_', {}),
    '2_trzymacz_silnika': (ASM, 'b_trzymacz_silnika_2_os_step1_001_', {}),
    '2_zebatka_108': (ASM, 'b_druga_os_zebatka_wieksza_dziura_step1_001_', BEARING),
    '3_ramie_glowne': (ASM, 'b_pierwsze_ramie_ramie_glowne1_001_', MOTOR),
    '3_ramie_klapa': (ASM, 'b_pierwsze_ramie_ramie_klapa1_001_', {}),
    '3_lokiec_lacznik': (ASM, 'b_lokiec_3_os_lokiec_lacznik1_001_', {}),
    '3_lokiec_silnik': (ASM, 'b_lokiec_3_os_lokiec_silnik1_001_', {}),
    '3_zebatka_54': (ASM, 'b_trzecia_os_zebatka_64_zebatka_65_001_', BEARING),
    '4_przejscie_lokiec': (ASM, 'b_lokiec_przejscie_2_ramie_przejscie_lokiec1_001_',
                           {**MOTOR, **PILOT}),
    '4_przejscie_nakladka': (ASM, 'b_lokiec_przejscie_2_ramie_nakladka1_001_', {}),
    '4_przejscie_przedramie': (ASM, 'b_lokiec_przejscie_2_ramie_przejscie_lokiec_przedramie1_001_',
                               {}),
    '4_na_wal_silnika': (ASM, 'b_lokiec_przejscie_2_ramie_na_wal_silnika1_001_', SHAFT),
    '4_przedramie_silnik': (ASM, 'b_przedramie_silnik1_001_', {**MOTOR, **PILOT}),
    '4_przedramie_klapa': (ASM, 'b_przedramie_czysta_strona_3mm1_001_', {}),
    '5_zebatka_54': (ASM, 'b_os_5_zebatka_64_zebatka_65_001_', BEARING),
    '6_trzymacz_serwa': ('6_os_dlon/trzymacz_6_osi.FCStd', 'Body', {}),
    '6_chwytak_sciana': (CHW, 'Body', {}),
    '6_chwytak_nakladka': (CHW, 'Body003', {}),
    '6_palec_serwo': (PAL, 'Body', {}),
    '6_palec_bierny': (PAL, 'Body001', {}),
}


def load(fcstd, name):
    """Wczytuje bryłę razem z jej położeniem w pliku."""
    with zipfile.ZipFile(os.path.join(SRC, fcstd)) as z, tempfile.TemporaryDirectory() as t:
        path = z.extract(f'{name}.Shape.brp', t)
        shape = TopoDS_Shape()
        BRepTools.Read_s(shape, path, BRep_Builder())
    return shape


def scaled(shape):
    """Skaluje bryłę względem początku układu."""
    t = gp_Trsf()
    t.SetScaleFactor(SCALE)
    return BRepBuilderAPI_Transform(shape, t, True).Shape()


def holes(shape):
    """Zwraca wewnętrzne powierzchnie walcowe jako (średnica, cylinder, v1, v2)."""
    ex, out = TopExp_Explorer(shape, TopAbs_FACE), []
    while ex.More():
        face = TopoDS.Face(ex.Current())
        surf = BRepAdaptor_Surface(face)
        if surf.GetType() == GeomAbs_Cylinder and face.Orientation() == TopAbs_REVERSED:
            c = surf.Cylinder()
            out.append((2 * c.Radius(), c, surf.FirstVParameter(), surf.LastVParameter()))
        ex.Next()
    return out


def fix_holes(shape, rules):
    """Powiększa otwory o podanych średnicach oryginalnych do wymiaru docelowego."""
    count = 0
    for d0, (target, extra) in rules.items():
        done = set()
        for d, c, v1, v2 in holes(shape):
            if abs(d - d0 * SCALE) > 0.03:
                continue
            axis, p = c.Axis().Direction(), c.Axis().Location()
            lo, hi = min(v1, v2) - extra, max(v1, v2) + extra
            start = gp_Pnt(p.X() + axis.X() * lo, p.Y() + axis.Y() * lo, p.Z() + axis.Z() * lo)
            key = tuple(round(v, 1) for v in (start.X(), start.Y(), start.Z(), hi - lo))
            if key in done:
                continue
            done.add(key)
            tool = BRepPrimAPI_MakeCylinder(gp_Ax2(start, axis), target / 2, hi - lo).Shape()
            shape = BRepAlgoAPI_Cut(shape, tool).Shape()
            count += 1
    return shape, count


def write_step(shape, path):
    """Zapisuje bryłę do pliku STEP."""
    w = STEPControl_Writer()
    Interface_Static.SetIVal_s('write.surfacecurve.mode', 0)  # mniejszy plik
    w.Transfer(shape, STEPControl_AsIs)
    w.Write(path)


def main():
    """Buduje wszystkie części i złożenie."""
    global SRC, PKG
    SRC, PKG = sys.argv[1], sys.argv[2]
    builder, asm = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(asm)
    for name, (fcstd, body, rules) in PARTS.items():
        placed = load(fcstd, body)
        # Plik części jest w układzie, w którym ją narysowano, złożenie w układzie ramienia.
        shape, n = fix_holes(scaled(placed.Located(TopLoc_Location())), rules)
        if fcstd == ASM:
            in_asm, _ = fix_holes(scaled(placed), rules)
            builder.Add(asm, in_asm)
        write_step(shape, os.path.join(PKG, 'cad/step', f'{name}.step'))
        BRepMesh_IncrementalMesh(shape, 0.08, False, 0.3, True)
        stl = StlAPI_Writer()
        stl.ASCIIMode = False
        stl.Write(shape, os.path.join(PKG, 'cad/stl', f'{name}.stl'))
        box, props = Bnd_Box(), GProp_GProps()
        BRepBndLib.AddOptimal_s(shape, box, False, False)
        BRepGProp.VolumeProperties_s(shape, props)
        a, b = box.CornerMin(), box.CornerMax()
        ok = BRepCheck_Analyzer(shape).IsValid()
        print(f'{name:30s} {b.X()-a.X():6.1f} x {b.Y()-a.Y():6.1f} x {b.Z()-a.Z():6.1f} mm '
              f'{props.Mass()/1000:6.1f} cm3  poprawione otwory: {n}  '
              f'{"OK" if ok else "BRYŁA NIEPOPRAWNA"}')
    write_step(asm, os.path.join(PKG, 'cad/robotic_arm_scaled_assembly.step'))


if __name__ == '__main__':
    main()
