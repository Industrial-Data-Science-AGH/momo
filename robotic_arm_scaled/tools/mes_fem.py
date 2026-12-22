"""Własny MES części nośnych (punkt odniesienia dla obliczeń w Inventorze).

Użycie (z katalogu robotic_arm_scaled, po tools/mes_obciazenia.py):
    ../.venv/Scripts/python.exe tools/mes_fem.py [część ...]

Model: liniowa sprężystość, materiał izotropowy z wartościami "w poprzek warstw" (bezpieczniej), elementy
czworościenne drugiego rzędu (P2), siatka gmsh z pliku cad/step/<część>.step. Utwierdzenie: wszystkie przesunięcia
zero na wskazanych ścianach. Obciążenie: siła i moment rozłożone liniowo na wskazanych ścianach (jak RBE3),
plus ciężar własny części. Dane obciążeń: docs/mes/obciazenia.json.

Wynik: docs/mes/wyniki.json, docs/mes/img/<część>.png, tabela na ekranie.
Naprężenie zastępcze von Misesa liczone w węzłach elementów. "Maks. poza strefą" pomija elementy bliżej niż
STREFA mm od ścian utwierdzonych i obciążonych: tam wynik zależy od sposobu przyłożenia warunków (w rzeczywistości
śruba, wkładka, łożysko), a nie od kształtu części. Zbieżność: siatka H_SIATKI, potem gęstsza; jeśli wynik zmienia
się o więcej niż 10%, jeszcze gęstsza.
"""
import json
import math
import os
import sys
import tempfile
import time

import gmsh
import numpy as np
import pypardiso
from scipy.spatial import cKDTree
from skfem import Basis, ElementTetP2, ElementVector, FacetBasis, LinearForm, MeshTet, asm, condense
from skfem.models.elasticity import lame_parameters, linear_elasticity

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DANE = os.path.join(PKG, 'docs/mes/obciazenia.json')
WYNIKI = os.path.join(PKG, 'docs/mes')
H_SIATKI = (3.0, 2.0, 1.6, 1.3)   # mm, kolejne siatki (do prób: zmienna środowiskowa MES_H=3,2)
if os.environ.get('MES_H'):
    H_SIATKI = tuple(float(x) for x in os.environ['MES_H'].split(','))
STREFA = 3.0                 # mm
MAX_DOF = 1.25e6             # limit pamięci (1,1 mln DOF P2 to ok. 10 GB RAM)
ZAPAS = 3.0
# Typowe wartości dla wydruku FDM (100% wypełnienia, próbki rozciągane), patrz RAMIE.md rozdz. 5
MATERIALY = {
    'PLA': dict(E_xy=3000.0, Rm_xy=50.0, E_z=2500.0, Rm_z=25.0, nu=0.35),
    'PETG': dict(E_xy=2000.0, Rm_xy=45.0, E_z=1800.0, Rm_z=28.0, nu=0.35),
}
OBLICZENIOWY = 'PLA'          # liczymy z E_z PLA; naprężenia prawie nie zależą od E, ugięcie skalujemy


def siatka(step, h):
    gmsh.initialize()
    try:
        gmsh.option.setNumber('General.Terminal', 0)
        gmsh.option.setNumber('General.NumThreads', 8)
        gmsh.model.add('czesc')
        gmsh.model.occ.importShapes(step)
        gmsh.model.occ.synchronize()
        gmsh.option.setNumber('Mesh.MeshSizeMax', h)
        gmsh.option.setNumber('Mesh.MeshSizeMin', h / 6)
        gmsh.option.setNumber('Mesh.MeshSizeFromCurvature', 10)
        gmsh.option.setNumber('Mesh.Algorithm3D', 10)
        gmsh.model.mesh.generate(3)
        nt, xyz, _ = gmsh.model.mesh.getNodes()
        X = xyz.reshape(-1, 3)
        idx = np.full(int(nt.max()) + 1, -1)
        idx[nt.astype(int)] = np.arange(len(nt))
        types, _, en = gmsh.model.mesh.getElements(3)
        tets = idx[np.asarray(en[list(types).index(4)], int)].reshape(-1, 4)
        pow_ = {}
        for _, tag in gmsh.model.getEntities(2):
            A = gmsh.model.occ.getMass(2, tag)
            c = np.array(gmsh.model.occ.getCenterOfMass(2, tag))
            ty, _, en2 = gmsh.model.mesh.getElements(2, tag)
            tri = idx[np.asarray(en2[list(ty).index(2)], int)].reshape(-1, 3) if 2 in list(ty) else np.zeros((0, 3), int)
            pow_[tag] = (A, c, tri)
    finally:
        gmsh.finalize()
    used = np.unique(tets)
    remap = -np.ones(len(X), int)
    remap[used] = np.arange(len(used))
    m = MeshTet(np.ascontiguousarray(X[used].T), np.ascontiguousarray(remap[tets].T))
    for k, (A, c, tri) in pow_.items():
        pow_[k] = (A, c, remap[tri])
    return m, pow_


def geometria_mes(nazwa, czesc):
    """Plik STEP do siatki: oryginał albo uproszczony (bęben barku bez zębów, patrz mes_obciazenia.py)."""
    step = os.path.join(PKG, 'cad/step', f'{nazwa}.step')
    u = czesc.get('uproszczenie_mes')
    if not u:
        return step
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import build_scaled_cad as base
    import fix_print as fp
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    (r1, r2), (z1, z2) = u['pierscien']['r'], u['pierscien']['z']
    ax = gp_Ax2(gp_Pnt(0, 0, z1), gp_Dir(0, 0, 1))
    ring = BRepAlgoAPI_Cut(BRepPrimAPI_MakeCylinder(ax, r2, z2 - z1).Shape(),
                           BRepPrimAPI_MakeCylinder(ax, r1, z2 - z1).Shape()).Shape()
    s = fp.one_solid(fp.cut(fp.read_step(step), [ring], fuzzy=0.005))   # czoła zębów leżą w płaszczyznach cięcia
    out = os.path.join(tempfile.gettempdir(), f'mes_{nazwa}_uproszczony.step')
    base.write_step(s, out)
    return out


def facety_cyl(m, pow_, cyl):
    """Facety ścian walcowych o promieniu r w paśmie z (ściana powstała po uproszczeniu), na łuku wokół kierunku."""
    bf = m.boundary_facets()
    klucz = {tuple(sorted(m.facets[:, f])): f for f in bf}
    out = []
    for A, c, tri in pow_.values():
        if len(tri) == 0:
            continue
        p = m.p[:, tri.ravel()]
        r = np.hypot(p[0], p[1])
        if np.all(np.abs(r - cyl['r']) < 0.02) and np.all((p[2] > cyl['z'][0] - 0.01) & (p[2] < cyl['z'][1] + 0.01)):
            out += [klucz[tuple(sorted(t))] for t in tri]
    out = np.array(out, int)
    cc, _ = geometria_facet(m, out)
    k = np.array(cyl['kierunek'])
    cos = (cc[0] * k[0] + cc[1] * k[1]) / np.hypot(cc[0], cc[1])
    out = out[cos >= math.cos(math.radians(cyl['kat']))]
    if len(out) == 0:
        raise RuntimeError('brak ścian walca po uproszczeniu')
    return np.unique(out)


def facety(m, pow_, sciany):
    """Indeksy facet siatki odpowiadające ścianom B-rep (dopasowanie po polu i środku ciężkości)."""
    bf = m.boundary_facets()
    klucz = {tuple(sorted(m.facets[:, f])): f for f in bf}
    out = []
    for s in sciany:
        A, c = s['A'], np.array(s['c'])
        hit = [k for k, (A2, c2, _) in pow_.items() if abs(A2 - A) <= 1e-4 * max(A, 1.0) and
               np.linalg.norm(c2 - c) < 1e-3]
        if len(hit) != 1:
            raise RuntimeError(f'ściana A={A:.2f} c={c}: dopasowań {len(hit)}')
        for t in pow_[hit[0]][2]:
            out.append(klucz[tuple(sorted(t))])
    return np.unique(np.array(out, int))


def geometria_facet(m, fac):
    p = m.p[:, m.facets[:, fac]]                 # (3, 3, n)
    c = p.mean(axis=1)
    A = 0.5 * np.linalg.norm(np.cross((p[:, 1] - p[:, 0]).T, (p[:, 2] - p[:, 0]).T), axis=1)
    return c, A


def oblicz(nazwa, czesc, h):
    t0 = time.time()
    m, pow_ = siatka(geometria_mes(nazwa, czesc), h)
    dof = 3 * (m.p.shape[1] + m.edges.shape[1])
    if dof > MAX_DOF:
        return None, dof
    mat = MATERIALY[OBLICZENIOWY]
    e = ElementVector(ElementTetP2())
    ib = Basis(m, e, intorder=2)
    lam, mu = lame_parameters(mat['E_z'], mat['nu'])
    K = asm(linear_elasticity(lam, mu), ib)
    rho_g = np.array(czesc['g_lokalnie']) * czesc['masa_kg'] / czesc['objetosc_mm3']   # N/mm3

    @LinearForm
    def ciezar(v, w):
        return rho_g[0] * v[0] + rho_g[1] * v[1] + rho_g[2] * v[2]
    f = asm(ciezar, ib)

    fix = facety(m, pow_, czesc['utwierdzenie']['sciany'])
    bc_fac = [fix]
    for L in czesc['obciazenia']:
        fac = facety_cyl(m, pow_, L['mes_cyl']) if 'mes_cyl' in L else facety(m, pow_, L['sciany'])
        bc_fac.append(fac)
        cc, AA = geometria_facet(m, fac)
        A = AA.sum()
        c = (cc * AA).sum(axis=1) / A
        r = cc - c[:, None]
        I = np.zeros((3, 3))
        for i in range(len(AA)):
            I += AA[i] * ((r[:, i] @ r[:, i]) * np.eye(3) - np.outer(r[:, i], r[:, i]))
        F = np.array(L['F_N'])
        M = np.array(L['M_Nm']) * 1000.0 + np.cross(np.array(L['srodek']) - c, F)   # N·mm względem c
        om = np.linalg.pinv(I, rcond=1e-8) @ M
        fb = FacetBasis(m, e, facets=fac, intorder=3)

        @LinearForm
        def trakcja(v, w):
            x = w.x
            d = [x[i] - c[i] for i in range(3)]
            t = [F[0] / A + om[1] * d[2] - om[2] * d[1],
                 F[1] / A + om[2] * d[0] - om[0] * d[2],
                 F[2] / A + om[0] * d[1] - om[1] * d[0]]
            return t[0] * v[0] + t[1] * v[1] + t[2] * v[2]
        f = f + asm(trakcja, fb)
    D = ib.get_dofs(facets=fix).all()
    Kc, fc, x, I_ = condense(K, f, D=D)
    x[I_] = pypardiso.spsolve(Kc.tocsr(), fc)
    u = x
    # przemieszczenia w węzłach P2
    U = np.vstack([u[ib.nodal_dofs].T, u[ib.edge_dofs].T])
    u_max = float(np.linalg.norm(U, axis=1).max())
    # naprężenia w węzłach elementu (wierzchołki + środki krawędzi)
    Xq = np.array([[0, 1, 0, 0, .5, .5, 0, 0, .5, 0], [0, 0, 1, 0, 0, .5, .5, 0, 0, .5],
                   [0, 0, 0, 1, 0, 0, 0, .5, .5, .5]], float)
    bs = Basis(m, e, quadrature=(Xq, np.ones(10) / 60))
    gr = bs.interpolate(u).grad                  # (3, 3, nel, 10)
    eps = 0.5 * (gr + gr.transpose(1, 0, 2, 3))
    tr = eps[0, 0] + eps[1, 1] + eps[2, 2]
    s = 2 * mu * eps
    for i in range(3):
        s[i, i] += lam * tr
    vm = np.sqrt(0.5 * ((s[0, 0] - s[1, 1]) ** 2 + (s[1, 1] - s[2, 2]) ** 2 + (s[2, 2] - s[0, 0]) ** 2)
                 + 3 * (s[0, 1] ** 2 + s[1, 2] ** 2 + s[0, 2] ** 2))
    vm_el = vm.max(axis=1)
    # strefa przy warunkach brzegowych
    cbc = np.hstack([geometria_facet(m, fc_)[0] for fc_ in bc_fac])
    dist, _ = cKDTree(cbc.T).query(m.p[:, m.t].mean(axis=1).T)
    dalej = dist > STREFA
    i_max = int(np.argmax(np.where(dalej, vm_el, -1)))
    wynik = dict(h=h, elementy=int(m.t.shape[1]), dof=int(ib.N), u_max_mm=u_max, vm_max=float(vm_el.max()),
                 vm_poza_strefa=float(vm_el[i_max]), gdzie=m.p[:, m.t[:, i_max]].mean(axis=1).round(1).tolist(),
                 czas_s=round(time.time() - t0, 1))
    if 'kontrola' in czesc:      # miejsce sprawdzane osobno (np. zaokrąglenie w strefie przy obciążeniu)
        fk = facety(m, pow_, czesc['kontrola']['sciany'])
        ek = np.unique(m.f2t[0, fk])
        ik = ek[int(np.argmax(vm_el[ek]))]
        wynik.update(vm_kontrola=float(vm_el[ik]), gdzie_kontrola=m.p[:, m.t[:, ik]].mean(axis=1).round(1).tolist())
    return wynik, (m, vm_el, U, fix, bc_fac[1:])


def obrazek(nazwa, dane, w, plik):
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk
    m, vm_el, U, fix, loads = dane
    bf = m.boundary_facets()
    el = m.f2t[0, bf]
    pts = vtk.vtkPoints()
    pts.SetData(numpy_to_vtk(np.ascontiguousarray(m.p.T), deep=True))
    cells = vtk.vtkCellArray()
    for f_ in bf:
        tri = vtk.vtkTriangle()
        for j in range(3):
            tri.GetPointIds().SetId(j, int(m.facets[j, f_]))
        cells.InsertNextCell(tri)
    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetPolys(cells)
    dop = MATERIALY['PLA']['Rm_z'] / ZAPAS
    # kolory: naprężenie (jasny -> ciemny czerwony do σ_dop), utwierdzenie niebieskie, obciążenia fioletowe
    lut = vtk.vtkLookupTable()
    lut.SetNumberOfTableValues(256)
    lut.SetRange(0, dop)
    a = np.array([255, 245, 220]) / 255
    b = np.array([150, 20, 20]) / 255
    for i in range(256):
        c = a + (b - a) * i / 255
        lut.SetTableValue(i, *c, 1.0)
    lut.SetAboveRangeColor(0.05, 0.05, 0.05, 1.0)
    lut.UseAboveRangeColorOn()
    lut.Build()
    rgb = np.zeros((len(bf), 3), np.uint8)
    for i, v in enumerate(vm_el[el]):
        c = [0.0] * 3
        lut.GetColor(float(v), c)
        rgb[i] = np.array(c) * 255
    isfix = np.isin(bf, fix)
    rgb[isfix] = (40, 90, 200)
    for L in loads:
        rgb[np.isin(bf, L)] = (170, 60, 190)
    arr = numpy_to_vtk(rgb, deep=True)
    arr.SetName('kolor')
    pd.GetCellData().SetScalars(arr)
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputData(pd)
    mapper.SetColorModeToDirectScalars()
    kula = vtk.vtkSphereSource()
    kula.SetCenter(*w['gdzie'])
    kula.SetRadius(2.0)
    kula.SetThetaResolution(24)
    kula.SetPhiResolution(24)
    km = vtk.vtkPolyDataMapper()
    km.SetInputConnection(kula.GetOutputPort())
    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.SetSize(1400, 900)
    bnd = pd.GetBounds()
    fc = ((bnd[0] + bnd[1]) / 2, (bnd[2] + bnd[3]) / 2, (bnd[4] + bnd[5]) / 2)
    for i, d in enumerate(((1, -1, 0.8), (-1, 1, 0.8))):
        ren = vtk.vtkRenderer()
        ren.SetViewport(0.43 * i, 0.16, 0.43 * (i + 1), 1.0)
        ren.SetBackground(1, 1, 1)
        actor = vtk.vtkActor()
        actor.SetMapper(mapper)
        actor.GetProperty().SetAmbient(0.45)
        actor.GetProperty().SetDiffuse(0.6)
        actor.GetProperty().SetSpecular(0.0)
        ren.AddActor(actor)
        ka = vtk.vtkActor()
        ka.SetMapper(km)
        ka.GetProperty().SetColor(0.1, 0.75, 0.2)
        ren.AddActor(ka)
        cam = ren.GetActiveCamera()
        cam.SetParallelProjection(True)
        cam.SetFocalPoint(*fc)
        cam.SetPosition(*(fc[j] + 1000 * d[j] for j in range(3)))
        cam.SetViewUp(0, 0, 1)
        ren.ResetCamera()
        cam.Zoom(1.05)
        win.AddRenderer(ren)
    r2 = vtk.vtkRenderer()
    r2.SetViewport(0.0, 0.0, 1.0, 0.16)
    r2.SetBackground(1, 1, 1)
    r3 = vtk.vtkRenderer()
    r3.SetViewport(0.86, 0.16, 1.0, 1.0)
    r3.SetBackground(1, 1, 1)
    bar = vtk.vtkScalarBarActor()
    bar.SetLookupTable(lut)
    bar.SetTitle('von Mises [MPa]')
    bar.SetNumberOfLabels(6)
    bar.SetLabelFormat('%.1f')
    bar.SetPosition(0.15, 0.08)
    bar.SetWidth(0.75)
    bar.SetHeight(0.85)
    bar.UnconstrainedFontSizeOn()
    for tp, fs in ((bar.GetTitleTextProperty(), 16), (bar.GetLabelTextProperty(), 15)):
        tp.SetColor(0.1, 0.1, 0.1)
        tp.SetFontSize(fs)
        tp.ItalicOff()
        tp.BoldOff()
        tp.ShadowOff()
    r3.AddViewProp(bar)
    txt = vtk.vtkTextActor()
    txt.SetInput(f'{nazwa}  (siatka h = {w["h"]} mm, {w["elementy"]} el. P2; widok z dwoch stron)\n'
                 f'maks. von Mises {STREFA:.0f} mm od warunkow brzegowych: {w["vm_poza_strefa"]:.2f} MPa (zielona kulka); '
                 f'w calej czesci {w["vm_max"]:.2f} MPa\n'
                 f'maks. ugiecie {w["u_max_mm"]:.3f} mm (PLA w poprzek warstw, E = {MATERIALY["PLA"]["E_z"]:.0f} MPa)\n'
                 f'niebieskie = utwierdzenie, fioletowe = obciazenie, czarne = ponad Rm/3 = {dop:.1f} MPa (PLA)')
    txt.GetTextProperty().SetFontSize(17)
    txt.GetTextProperty().SetColor(0.1, 0.1, 0.1)
    txt.SetDisplayPosition(14, 12)
    r2.AddViewProp(txt)
    win.AddRenderer(r2)
    win.AddRenderer(r3)
    win.Render()
    grab = vtk.vtkWindowToImageFilter()
    grab.SetInput(win)
    grab.Update()
    png = vtk.vtkPNGWriter()
    png.SetFileName(plik)
    png.SetInputConnection(grab.GetOutputPort())
    png.Write()


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    dane = json.load(open(DANE, encoding='utf-8'))
    nazwy = sys.argv[1:] or list(dane['czesci'])
    plik_w = os.path.join(WYNIKI, 'wyniki.json')
    wyniki = json.load(open(plik_w, encoding='utf-8')) if os.path.exists(plik_w) else {}
    os.makedirs(os.path.join(WYNIKI, 'img'), exist_ok=True)
    for nazwa in nazwy:
        czesc = dane['czesci'][nazwa]
        przebiegi, ostatni = [], None
        kolejka = list(H_SIATKI)
        while kolejka:
            h = kolejka.pop(0)
            w, d = oblicz(nazwa, czesc, h)
            if w is None:
                print(f'{nazwa}: siatka h={h} ma {d} DOF, ponad limit pamięci {MAX_DOF:.1e}', flush=True)
                if len(przebiegi) == 1:      # jeszcze nie ma z czym porównać: siatka pośrednia
                    kolejka = [round((przebiegi[-1]['h'] + h) / 2, 2)]
                    continue
                break
            przebiegi.append(w)
            ostatni = (w, d)
            print(f'{nazwa:24s} h={h:3.1f}: {w["elementy"]:7d} el. {w["dof"]:8d} DOF  u_max={w["u_max_mm"]:.4f} mm  '
                  f'VM poza strefą={w["vm_poza_strefa"]:6.2f} MPa (cała {w["vm_max"]:6.2f})  {w["czas_s"]:.0f} s',
                  flush=True)
            if 'vm_kontrola' in w:
                print(f'{"":24s} {czesc["kontrola"]["opis"]}: VM = {w["vm_kontrola"]:.2f} MPa', flush=True)
            if len(przebiegi) >= 2:
                a, b = przebiegi[-2], przebiegi[-1]
                zm_vm = abs(b['vm_poza_strefa'] - a['vm_poza_strefa']) / b['vm_poza_strefa']
                zm_u = abs(b['u_max_mm'] - a['u_max_mm']) / b['u_max_mm']
                zm_k = abs(b['vm_kontrola'] - a['vm_kontrola']) / b['vm_kontrola'] if 'vm_kontrola' in b else 0.0
                if zm_vm <= 0.10 and zm_u <= 0.10 and zm_k <= 0.10:
                    break
        if len(przebiegi) < 2:
            raise RuntimeError(f'{nazwa}: tylko jedna siatka, brak sprawdzenia zbieżności')
        a, b = przebiegi[-2], przebiegi[-1]
        zbiez = dict(vm=abs(b['vm_poza_strefa'] - a['vm_poza_strefa']) / b['vm_poza_strefa'],
                     u=abs(b['u_max_mm'] - a['u_max_mm']) / b['u_max_mm'])
        w = przebiegi[-1]
        sf = {k: v['Rm_z'] / w['vm_poza_strefa'] for k, v in MATERIALY.items()}
        u_petg = w['u_max_mm'] * MATERIALY['PLA']['E_z'] / MATERIALY['PETG']['E_z']
        wyniki[nazwa] = dict(przebiegi=przebiegi, zbieznosc=zbiez, SF_PLA=sf['PLA'], SF_PETG=sf['PETG'],
                             u_PETG_mm=u_petg)
        if 'vm_kontrola' in b:
            zbiez['vm_kontrola'] = abs(b['vm_kontrola'] - a['vm_kontrola']) / b['vm_kontrola']
            wyniki[nazwa]['kontrola'] = dict(opis=czesc['kontrola']['opis'], vm=b['vm_kontrola'],
                                             gdzie=b['gdzie_kontrola'],
                                             SF_PLA=MATERIALY['PLA']['Rm_z'] / b['vm_kontrola'],
                                             SF_PETG=MATERIALY['PETG']['Rm_z'] / b['vm_kontrola'])
        else:
            wyniki[nazwa].pop('kontrola', None)
        obrazek(nazwa, ostatni[1], w, os.path.join(WYNIKI, 'img', f'{nazwa}.png'))
        json.dump(wyniki, open(plik_w, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    # tabela
    lin = ['| część | siatka h [mm] / elementy | zmiana VM / ugięcia po zagęszczeniu | maks. VM poza strefą '
           f'{STREFA:.0f} mm [MPa] | maks. VM cała część [MPa] | maks. ugięcie PLA / PETG [mm] | '
           'zapas PLA (Rm_z / VM) | zapas PETG | ≥ 3? |', '|---|---|---|---|---|---|---|---|---|']
    for nazwa in dane['czesci']:
        if nazwa not in wyniki:
            continue
        r = wyniki[nazwa]
        w = r['przebiegi'][-1]
        ok = 'tak' if min(r['SF_PLA'], r['SF_PETG']) >= ZAPAS else ('tylko PETG' if r['SF_PETG'] >= ZAPAS else 'NIE')
        lin.append(f'| `{nazwa}` | {w["h"]:.1f} / {w["elementy"]} | {r["zbieznosc"]["vm"] * 100:.0f}% / '
                   f'{r["zbieznosc"]["u"] * 100:.0f}% | {w["vm_poza_strefa"]:.2f} | {w["vm_max"]:.2f} | '
                   f'{w["u_max_mm"]:.3f} / {r["u_PETG_mm"]:.3f} | {r["SF_PLA"]:.1f} | {r["SF_PETG"]:.1f} | {ok} |')
    kontr = [(n, wyniki[n]) for n in dane['czesci'] if n in wyniki and 'kontrola' in wyniki[n]]
    if kontr:
        lin.append('')
        for n, r in kontr:
            k = r['kontrola']
            lin.append(f'Miejsce kontrolne `{n}` ({k["opis"]}, w strefie {STREFA:.0f} mm): VM {k["vm"]:.2f} MPa, '
                       f'zmiana po zagęszczeniu {r["zbieznosc"]["vm_kontrola"] * 100:.0f}%, zapas PLA {k["SF_PLA"]:.1f}, '
                       f'PETG {k["SF_PETG"]:.1f}.')
    print('\n'.join(lin))


if __name__ == '__main__':
    main()
