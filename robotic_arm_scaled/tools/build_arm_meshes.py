#!/usr/bin/env python3
"""Buduje siatki ogniw ramienia z plików FreeCAD z repo pasadrian/6-axis-robot-arm.

Użycie:
    uv run --no-project --with cadquery-ocp,trimesh,numpy,scipy,networkx,fast-simplification \
        python tools/build_arm_meshes.py <katalog 3d_models> <katalog pakietu>

Wynik (w metrach, w skali oryginału 1:1, zmniejsza je dopiero xacro):
    meshes/arm/visual/*.stl      wygląd
    meshes/arm/collision/*.stl   otoczki wypukłe
    urdf/arm_inertia.yaml        środki mas i bezwładności wydruków na 1 kg
"""
import os
import sys
import tempfile
import zipfile

import numpy as np
import trimesh
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepTools import BRepTools
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Shape

SRC, PKG = sys.argv[1], sys.argv[2]
ASM = 'pogladowe_zlozenie.FCStd'
CHW = '6_os_dlon/chwytak_koniec.FCStd'
PAL = '6_os_dlon/zebatki_chwytak.FCStd'

# Osie przegubów odczytane ze złożenia (mm, układ CAD).
J2 = np.array([0.0, -0.139, 187.3])
J3 = np.array([0.0, -167.939, 477.938])
J5 = np.array([-70.3, 60.56, 424.782])
# Kąty, w których narysowano złożenie (stopnie, konwencja firmware'u STM32).
Q2 = np.degrees(np.arctan2(J3[2] - J2[2], J3[1] - J2[1]))
Q23 = np.degrees(np.arctan2(J5[2] - J3[2], J5[1] - J3[1]))
Q235 = 22.0  # normalna kołnierza osi 5
FLANGE = 27.0  # oś 5 -> kołnierz
TOOL = 72.0  # oś 5 -> podstawa dłoni (212 mm do TCP minus 140 mm)


def load(fcstd, brp):
    """Teseluje jedną bryłę z pliku FCStd."""
    with zipfile.ZipFile(os.path.join(SRC, fcstd)) as z, tempfile.TemporaryDirectory() as t:
        path = z.extract(brp, t)
        shape = TopoDS_Shape()
        BRepTools.Read_s(shape, path, BRep_Builder())
    BRepMesh_IncrementalMesh(shape, 0.25, False, 0.35, True)
    verts, faces = [], []
    ex = TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        face = TopoDS.Face(ex.Current())
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(face, loc)
        if tri:
            trsf, o = loc.Transformation(), len(verts) - 1
            for i in range(1, tri.NbNodes() + 1):
                p = tri.Node(i).Transformed(trsf)
                verts.append((p.X(), p.Y(), p.Z()))
            for i in range(1, tri.NbTriangles() + 1):
                a, b, c = tri.Triangle(i).Get()
                flip = face.Orientation() == TopAbs_REVERSED
                faces.append((a + o, c + o, b + o) if flip else (a + o, b + o, c + o))
        ex.Next()
    m = trimesh.Trimesh(np.array(verts), np.array(faces))
    m.merge_vertices()
    return m


def asm(*names):
    return trimesh.util.concatenate([load(ASM, f'b_{n}_.Shape.brp') for n in names])


def asm_raw(name):
    return load(ASM, f'b_{name}.Shape.brp')


def to_ros(v):
    """CAD (x w prawo, y do przodu) -> ROS (x do przodu, y w lewo)."""
    return np.column_stack([v[:, 1], -v[:, 0], v[:, 2]])


def localize(mesh, origin, pitch_deg):
    """Przenosi siatkę do układu ogniwa i obraca do kąta zerowego."""
    o = to_ros(origin[None])[0]
    a = np.radians(pitch_deg)
    ex, ez = np.array([np.cos(a), 0, np.sin(a)]), np.array([-np.sin(a), 0, np.cos(a)])
    p = to_ros(mesh.vertices) - o
    return trimesh.Trimesh(np.column_stack([p @ ex, p[:, 1], p @ ez]), mesh.faces)


def remap(mesh, fn):
    v = mesh.vertices
    return trimesh.Trimesh(np.column_stack(fn(v[:, 0], v[:, 1], v[:, 2])), mesh.faces)


def collision_parts(name, mesh):
    """Dzieli siatkę na kawałki, których otoczki nie nachodzą na sąsiednie ogniwa."""
    def cut(lo, hi, axis):
        n = np.eye(3)[axis]
        m = mesh
        if lo is not None:
            m = trimesh.intersections.slice_mesh_plane(m, n, n * lo)
        if hi is not None:
            m = trimesh.intersections.slice_mesh_plane(m, -n, n * hi)
        return m
    if name == 'arm_link1':
        # Koło osi 1 siedzi wewnątrz podstawy, więc kolizja zaczyna się nad nią.
        return [('', cut(0.035 - J2[2] / 1000, None, 2))]
    if 'finger' in name:
        # Bez kół zębatych, które się zazębiają. Dwa kawałki zachowują wnękę między palcami.
        bend = mesh.vertices[np.abs(mesh.vertices[:, 1]).argmax()][0]
        return [('_1', cut(0.020, bend, 0)), ('_2', cut(bend, None, 0))]
    return [('', mesh)]


links = {
    'arm_base_link': localize(asm(
        'podstawa_duza_step1_001', 'podstawa_silnik_dol_step1_001',
        'gora_podstawy_silnik_step1_001', 'gora_podstawy_nakladka_step1_001',
        'gora_podstawy_nie_obrotowa_bez_zebow_step1_001', 'lozysko_8_22_7_Body1_001'),
        np.array([0.0, -0.139, 0.0]), 0),
    'arm_link1': localize(asm(
        'zebatka_bez_zebow_step1_001', 'gora_obrotowa_bez_zebow_step1_001',
        'trzymacz_silnika_2_os_step1_001', 'stojaki_trzymajace_druga_os_nie_silnik_step1_001',
        'stojaki_trzymajace_druga_os_step1_001', 'laczenie_stojakow_druga_os_step1_001')
        + asm_raw('lozysko_8_22_7_Body1_001_001'), J2, 0),
    'arm_link2': localize(asm(
        'druga_os_zebatka_wieksza_dziura_step1_001', 'pierwsze_ramie_ramie_glowne1_001',
        'pierwsze_ramie_ramie_klapa1_001', 'lokiec_3_os_lokiec_lacznik1_001',
        'lokiec_3_os_lokiec_silnik1_001')
        + asm_raw('lozysko_8_22_7_Body1_001_002'), J2, Q2),
    'arm_link3': localize(asm(
        'trzecia_os_zebatka_64_zebatka_65_001', 'lokiec_przejscie_2_ramie_przejscie_lokiec1_001',
        'lokiec_przejscie_2_ramie_nakladka1_001',
        'lokiec_przejscie_2_ramie_przejscie_lokiec_przedramie1_001'), J3, Q23),
    'arm_link4': localize(asm(
        'lokiec_przejscie_2_ramie_na_wal_silnika1_001', 'przedramie_silnik1_001',
        'przedramie_czysta_strona_3mm1_001')
        + asm_raw('lozysko_8_22_7_Body1_001_003'),
        np.array([J5[0], J3[1], J3[2]]), Q23),
    'arm_link5': localize(asm('os_5_zebatka_64_zebatka_65_001'), J5, Q235)
    + remap(load('6_os_dlon/trzymacz_6_osi.FCStd', 'Body.Shape.brp'),
            lambda x, y, z: (z + FLANGE, y - 11, -x)),
    # Dłoń: z chwytaka -> x ogniwa, x chwytaka -> y ogniwa.
    'arm_link6': remap(load(CHW, 'Body.Shape.brp'), lambda x, y, z: (z, x, y))
    + remap(load(CHW, 'Body003.Shape.brp'), lambda x, y, z: (z + 93, x, y - 8)),
    'gripper_left_finger': remap(load(PAL, 'Body001.Shape.brp'),
                                 lambda x, y, z: (-y, x - 30, z - 5)),
    'gripper_right_finger': remap(load(PAL, 'Body.Shape.brp'), lambda x, y, z: (-y, x, z - 5)),
}

print(f'a2={np.linalg.norm(J3-J2):.1f} a3={np.hypot(*(J5-J3)[1:]):.1f} d2={-J5[0]:.1f} '
      f'poza CAD: q2={Q2:.1f} q3={Q23-Q2:.1f} q5={Q235-Q23:.1f}')
with open(os.path.join(PKG, 'urdf/arm_inertia.yaml'), 'w') as f:
    f.write('# Wygenerowane przez tools/build_arm_meshes.py. Wydruki jako cienkie powłoki.\n'
            '# com w metrach, i = [ixx, ixy, ixz, iyy, iyz, izz] na 1 kg masy, skala 1:1.\n')
    for name, m in links.items():
        m.apply_scale(0.001)
        s = m.subdivide_to_size(0.01)
        w, c = s.area_faces / s.area_faces.sum(), s.triangles_center
        com = w @ c
        d = c - com
        j = np.eye(3) * (w @ (d ** 2).sum(1)) - (d * w[:, None]).T @ d
        f.write(f'{name}:\n  com: [{com[0]:.5f}, {com[1]:.5f}, {com[2]:.5f}]\n  i: ['
                + ', '.join(f'{j[a, b]:.3e}' for a, b in
                            ((0, 0), (0, 1), (0, 2), (1, 1), (1, 2), (2, 2))) + ']\n')
        m.export(os.path.join(PKG, f'meshes/arm/visual/{name}.stl'))
        for suffix, part in collision_parts(name, m):
            hull = part.convex_hull
            if len(hull.faces) > 200:
                hull = hull.simplify_quadric_decimation(face_count=200).convex_hull
            hull.export(os.path.join(PKG, f'meshes/arm/collision/{name}{suffix}.stl'))
            print(f'{name + suffix:30s} otoczka {len(hull.faces):4d}, '
                  f'zakres {np.round(hull.bounds.ravel()*1000).astype(int)} mm')
