"""Plate and straps that hold the arm on the base, PRELIMINARY (RAMIE.md D23).

Usage (from the robotic_arm_scaled directory):
    ../.venv/Scripts/python.exe tools/plyta_bazy.py [--cad] [drawing.png]

--cad writes the straps, spacers, hook and fitting templates (STEP, STL) and the plate drawing (DXF, "wstepny" in the
name) to cad/mocowanie_bazy. The plate must not be cut before the fitting parts have been checked on the robot.
The printed tables are in Polish, like RAMIE.md.

Frame of this script: x forward from the middle of the base frame, y left, z = 0 at the top of the housing.

Model: FEM plate (P2 elements) resting on both long strips of the housing, which only push. Four straps only pull.
The arm base on top is rigid: it pushes along its outline and pulls on 6 M4 screws. The 12 N·m moment is applied in
24 directions together with the arm weight. The deflection of the PLA arm base itself is added separately
(PODSTAWA_MRAD, from the FEM of both base parts).
"""
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_scaled_cad as base  # noqa: E402
import fix_print as fp  # noqa: E402

# ---------------------------------------------------------------------------
# BASE (mm). Everything here is read from photos ("ze zdjęcia"), accuracy about ±5
# ---------------------------------------------------------------------------
OBUDOWA_SZER = 260.0            # ze zdjęcia: housing width
OBUDOWA_Z = 175.0               # ze zdjęcia: top of the housing above the floor
OTWOR_KORYTKA = (320.0, 195.0)  # ze zdjęcia: tray opening, length x width
RAMA = (150.0, 236.0)           # ze zdjęcia: frame length (136 visible) and width; its middle is x = 0, about halfway
RAMA_WIDOCZNA = 136.0           # ze zdjęcia                                         between the wheel axles
RAMA_SPOD = 150.0               # ze zdjęcia: bottom of the frame below the top of the housing
COFNIECIE = (12.0, 4.0)         # ze zdjęcia: frame side behind the housing side, and its tolerance
RZEDY = 123.0                   # ze zdjęcia: distance between the two rows of M3 holes
OTWORY_Z = (97.0, 138.0)        # ze zdjęcia: first and last of 5 holes, below the top of the housing
OTWORY_ILE = 5
ZAPASOWE = (20.0, (65.0, 75.0))     # ze zdjęcia: 4 spare M3 holes, spacing along x and depths; middle of the frame
KOMORA_BATERII = 108.0          # ze zdjęcia: width of the battery bay between the rows
SCIANKA_RAMY = 4.0              # ASSUMPTION: frame wall between the strap and the nut slot
SZEW_X, ESTOP = 42.0, 54.0      # ze zdjęcia: housing seam from the middle of the frame (front or rear: to be checked),
                                # E-STOP width along x; it stands at the seam

# ---------------------------------------------------------------------------
# PLATE (mm)
# ---------------------------------------------------------------------------
# material: thickness, E [MPa], allowable stress [MPa], density [g/cm3]
# ASSUMPTION: cautious values, the same in both directions; check them against the datasheet of the purchased sheet.
MATERIALY = {'sklejka 10': (10.0, 6000.0, 10.0, 0.68), 'aluminium 4': (4.0, 70000.0, 50.0, 2.70)}
RAMIE_X, RAMIE_Y = 30.0, 0.0    # J1 axis; above the frame and as in analiza_przewracania.py
PLYTA_X = (-141.0, 119.0)       # the arm base takes -135.8 to 114.4
PLYTA_SZER = 266.0
OTWOR_M4 = 4.5
PODKLADKA = 12.0                # DIN 9021 M4, 1 mm
NAKRETKA_M4 = 5.0               # height of a nylon lock nut (DIN 985)
PRZEPUST = (20.0, -118.0, 68.0)     # Ø, x and y from the J1 axis: arm cables, next to the axis 1 motor (left side)
SZCZELINA_NAPINACZA = 10.0      # width: Ø7 head and the key; cut through, so it also clears the screw heads
                                # that stick out 0.6 below the base (normal M4 head; a low DIN 7984 head does not)
# the axis 1 tensioner screws slide in slots of 1_podstawa_silnik_dol: slot ends in the assembly frame
NAPINACZ = ((10.21, -97.03), (26.74, -100.45))

# ---------------------------------------------------------------------------
# STRAPS (mm)
# ---------------------------------------------------------------------------
PAS_SZER, PAS_GRUB = 12.0, 3.0
REG_PION, REG_WZDLUZ = 8.0, 6.0     # adjustment, plus and minus
M3_PRZELOT = 3.4
M3_LUZ = 1.5                    # M3 slots in the strap: plus and minus, for the uncertain hole pitch
KATOWNIK = (25.0, 2.0, 30.0)    # steel angle: leg, thickness, width along x. It lies on the plate, outer face = plate edge
KATOWNIK_M4 = (9.0, 19.0)       # two M4 in the vertical leg, above the plate
KATOWNIK_Y = PLYTA_SZER / 2 - 12.5  # countersunk M4 through the plate
DYSTANSE = {1.0: 1, 2.0: 2, 3.0: 1, 5.0: 2}     # spacers for one strap: thickness and count (every 1 mm up to 18)
HAK = (10.0, 8.0, 10.0)         # plan C: leg thickness, lip thickness, reach under the frame
PRZYMIAR_GRUB = 1.2             # thin strap for fitting
NACIAG = 30.0                   # N, strap tension when mounting (3 kg on a luggage scale)
MATERIAL_PASA = {'PETG 3': (2000.0, 45.0), 'aluminium 3': (70000.0, 160.0)}     # E, strength [MPa] (typical, not measured;
                                                                                # aluminium: yield of 6060 T66)
DOKRECANIE = {'M4': (0.5, 4.0), 'M3': (0.1, 3.0)}      # N·m, screw size: gentle, because of the plastic
RELAKSACJA = 0.5                # ASSUMPTION: this part of the clamping force is left after creep
RAMA_K = 1000.0                 # N/mm, frame wall and screws at one strap (estimate)

# ---------------------------------------------------------------------------
# LOAD
# ---------------------------------------------------------------------------
MOMENT = 12.0                   # N·m, in any direction
CIEZAR = 30.0                   # N, arm with hardware and payload (analiza_przewracania.py: 3.15 kg)
MOMENT_J1 = 1.2                 # N·m, axis 1 motor: 0.18 N·m x 108/16
PODSTAWA_MRAD = 1.8             # mrad at 12 N·m: tilt of the axis 1 cover relative to a rigid plate (FEM of the base)
ZASIEG = 656.0                  # mm, TCP from the J1 axis at full horizontal reach (URDF)
RM_PLA = 25.0                   # MPa, across the layers
E_PLA = 2500.0
ZAPAS = 3.0
PODPORA_K = 2800.0              # N/mm for 15 mm of the housing strip (3 mm PLA wall, 40 high; estimate)
TARCIE = 0.2                    # plastic on plastic, cautious

PAS_X = RZEDY / 2
Y_PASA = PLYTA_SZER / 2                             # inner face of the strap
Y_RAMY = OBUDOWA_SZER / 2 - COFNIECIE[0]            # frame side
SZPARA = Y_PASA - Y_RAMY                            # filled with spacers
SKOK_M3 = (OTWORY_Z[1] - OTWORY_Z[0]) / (OTWORY_ILE - 1)
Z_M3 = [-OTWORY_Z[0] - i * SKOK_M3 for i in range(OTWORY_ILE)]
UKLADY = {'4 pasy w rzędach': [(PAS_X, 1), (PAS_X, -1), (-PAS_X, 1), (-PAS_X, -1)],
          'E-STOP zostaje, 1 pas na zapasowych': [(-6.0, 1), (PAS_X, -1), (-PAS_X, 1), (-PAS_X, -1)]}


def sruby_ramienia():
    """The 6 M4 holes, from the same constants as the lugs in fix_print.py (assembly: x_plate = y, y_plate = -x)."""
    cad = [(fp.USZY_R * math.cos(math.radians(k)), fp.USZY_R * math.sin(math.radians(k))) for k in fp.USZY_KATY]
    r_sc, x_sc, y_tyl = 100.0 * base.SCALE, 50.0 * base.SCALE, -165.84      # base wall, side and rear of the motor part
    cad += [(zn * (x_sc + fp.USZY_R - r_sc), y_tyl + fp.UCHO_POL_SZER) for zn in (1, -1)]
    return [(RAMIE_X + y, RAMIE_Y - x) for x, y in cad]


def szczeliny():
    return [tuple((RAMIE_X + y, RAMIE_Y - zn * x) for x, y in NAPINACZ) for zn in (1, -1)]


def przepust():
    return RAMIE_X + PRZEPUST[1], RAMIE_Y + PRZEPUST[2]


def obrys_podstawy():
    """Points where the base pushes on the plate: the Ø168.75 wall and the walls of the motor part."""
    pts = [(83.0 * math.cos(t), 83.0 * math.sin(t)) for t in np.radians(np.arange(-65, 246, 11.0))]
    pts += [(zn * 41.0, y) for zn in (1, -1) for y in np.arange(-95.0, -165.0, -13.5)]
    pts += [(x, -164.5) for x in np.arange(-27.0, 28.0, 13.5)]
    return [(RAMIE_X + y, RAMIE_Y - x) for x, y in pts]


def odleglosc_prostokata(p, srodek, bok_x, bok_y):
    return math.hypot(max(abs(p[0] - srodek[0]) - bok_x / 2, 0), max(abs(p[1] - srodek[1]) - bok_y / 2, 0))


def sprawdz(pasy):
    """Check that holes, nuts, brackets and straps clear each other and the base. Returns a list of problems."""
    zle, sr, d, prz = [], sruby_ramienia(), PRZEPUST[0], przepust()
    bok_x = KATOWNIK[2] + 2 * REG_WZDLUZ                            # bracket in any position of its slot
    for p in sr:
        if abs(p[1]) + PODKLADKA / 2 + 1 > OTWOR_KORYTKA[1] / 2 - 5:        # 5: photo accuracy
            zle.append(f'nakrętka śruby ramienia {np.round(p, 1)} nad brzegiem korytka')
        if math.dist(p, prz) < PODKLADKA / 2 + d / 2 + 2:
            zle.append(f'przepust za blisko śruby ramienia {np.round(p, 1)}')
    for x, zn in pasy:
        k = (x, zn * (Y_PASA - KATOWNIK[0] / 2))
        for p in sr:
            if odleglosc_prostokata(p, k, bok_x, KATOWNIK[0]) < PODKLADKA / 2 + 1:
                zle.append(f'podkładka śruby ramienia {np.round(p, 1)} przy kątowniku {np.round(k, 1)}')
        if min(odleglosc_prostokata(p, k, bok_x, KATOWNIK[0]) for p in obrys_podstawy()) < 5:
            zle.append(f'podstawa ramienia za blisko kątownika {np.round(k, 1)}')
        if odleglosc_prostokata(prz, k, bok_x, KATOWNIK[0]) < d / 2 + 2:
            zle.append(f'przepust za blisko kątownika {np.round(k, 1)}')
        if not PLYTA_X[0] + bok_x / 2 <= x <= PLYTA_X[1] - bok_x / 2:
            zle.append(f'kątownik {np.round(k, 1)} wystaje poza płytę')
    if min(math.dist(prz, p) for p in obrys_podstawy()) < d / 2 + 3:
        zle.append('przepust pod podstawą ramienia')
    ob = np.array(obrys_podstawy() + sr)
    if ob[:, 0].min() < PLYTA_X[0] + 3 or ob[:, 0].max() > PLYTA_X[1] - 3 or np.abs(ob[:, 1]).max() > PLYTA_SZER / 2 - 3:
        zle.append('podstawa ramienia wystaje poza płytę')
    if RZEDY - PAS_SZER < KOMORA_BATERII:
        zle.append('pasy zasłaniają komorę baterii')
    if RZEDY + PAS_SZER > RAMA_WIDOCZNA:
        zle.append('dystanse nie mieszczą się w widocznej części boku ramy')
    stos = sorted(g for g, n in DYSTANSE.items() for _ in range(n))
    sumy = {0.0}
    for g in stos:
        sumy |= {s + g for s in sumy}
    if not set(range(1, 19)) <= {int(s) for s in sumy} or SZPARA + COFNIECIE[1] - 1 > sum(stos):
        zle.append('dystanse nie pokrywają co 1 mm całego zakresu')
    return zle


# ---------------------------------------------------------------------------
# FEM of the plate
# ---------------------------------------------------------------------------
def siatka(t, pasy, h):
    import gmsh
    from skfem import MeshTet
    gmsh.initialize()
    o = gmsh.option.setNumber
    o('General.Terminal', 0)
    occ = gmsh.model.occ
    plyta = occ.addBox(PLYTA_X[0], -PLYTA_SZER / 2, 0, PLYTA_X[1] - PLYTA_X[0], PLYTA_SZER, t)
    otw = [occ.addCylinder(x, y, -1, 0, 0, t + 2, OTWOR_M4 / 2)
           for x, y in sruby_ramienia() + [(x, zn * KATOWNIK_Y) for x, zn in pasy]]
    otw.append(occ.addCylinder(*przepust(), -1, 0, 0, t + 2, PRZEPUST[0] / 2))
    r = SZCZELINA_NAPINACZA / 2
    for a, b in szczeliny():
        otw += [occ.addCylinder(*q, -1, 0, 0, t + 2, r) for q in (a, b)]
        n = np.subtract(b, a) / math.dist(a, b)
        n = np.array([-n[1], n[0]]) * r
        p = [occ.addPoint(*(np.array(q) + zn * n), -1) for q, zn in ((a, 1), (b, 1), (b, -1), (a, -1))]
        f = occ.addPlaneSurface([occ.addCurveLoop([occ.addLine(p[i], p[(i + 1) % 4]) for i in range(4)])])
        otw += [e[1] for e in occ.extrude([(2, f)], 0, 0, t + 2) if e[0] == 3]
    occ.cut([(3, plyta)], [(3, i) for i in otw])
    occ.synchronize()
    o('Mesh.MeshSizeMax', h)
    o('Mesh.MeshSizeFromCurvature', 0)
    o('Mesh.MeshSizeMin', min(5, h))
    o('Mesh.Algorithm3D', 10)
    gmsh.model.mesh.generate(3)
    nt, xyz, _ = gmsh.model.mesh.getNodes()
    idx = np.full(int(nt.max()) + 1, -1)
    idx[nt.astype(int)] = np.arange(len(nt))
    ty, _, en = gmsh.model.mesh.getElements(3)
    tet = idx[np.asarray(en[list(ty).index(4)], int)].reshape(-1, 4)
    gmsh.finalize()
    uz, tet = np.unique(tet, return_inverse=True)
    m = MeshTet(np.ascontiguousarray(xyz.reshape(-1, 3)[uz].T), np.ascontiguousarray(tet.reshape(-1, 4).T))
    q = m.p[:, m.t]
    v = np.abs(np.linalg.det(np.moveaxis(q[:, 1:] - q[:, :1], 2, 0))) / 6
    if v.min() < 1e-3:      # a flat element ruins the solution
        raise RuntimeError(f'siatka płyty ma płaski element ({v.min():.1e} mm3): zmień rozmiar siatki albo otwory')
    return m


def sztywnosc_pasa(e_pasa):
    """N/mm of one strap from the bracket to the first M3 screw, in series with the frame."""
    dl = OTWORY_Z[0] + 10.0
    return 1 / (dl / (e_pasa * PAS_SZER * PAS_GRUB) + 1 / RAMA_K)


def licz(material, uklad, h):
    """Worst moment directions for every strap material and tension (0 and NACIAG)."""
    import pypardiso
    from scipy.sparse import csr_matrix
    from skfem import Basis, ElementTetP2, ElementVector, asm
    from skfem.models.elasticity import lame_parameters, linear_elasticity
    t, E, _, _ = MATERIALY[material]
    pasy, sr = UKLADY[uklad], sruby_ramienia()
    m = siatka(t, pasy, h)
    e = ElementVector(ElementTetP2())
    ib = Basis(m, e, intorder=2)
    lam, mu = lame_parameters(E, 0.3)
    K = asm(linear_elasticity(lam, mu), ib).tocsr()
    bf = m.boundary_facets()
    P = m.p[:, m.facets[:, bf]]
    C = P.mean(1)
    A = 0.5 * np.linalg.norm(np.cross((P[:, 1] - P[:, 0]).T, (P[:, 2] - P[:, 0]).T), axis=1)
    dol, gora = np.all(np.abs(P[2]) < 1e-6, axis=0), np.all(np.abs(P[2] - t) < 1e-6, axis=0)
    kraw = ib.edge_dofs[:, m.f2e[:, bf]]            # DOFs of the facet edge midpoints (3, 3, n)

    def sila(maska, os_=2):
        """Unit force along axis os_ spread evenly over facets (P2 triangle: 1/3 on each edge midpoint)."""
        return np.bincount(kraw[os_][:, maska].ravel(), np.tile(A[maska] / 3 / A[maska].sum(), 3), minlength=ib.N)

    def najblizsze(maska, pts, r_max):
        """Masked facets divided between points: list of (facet mask, centre, area)."""
        d = np.linalg.norm(C[:2, :, None] - np.array(pts).T[:, None, :], axis=0)
        kto, ok, out = d.argmin(1), maska & (d.min(1) < r_max), []
        for i in range(len(pts)):
            q = ok & (kto == i)
            if q.any():
                out.append((q, (C[:2, q] * A[q]).sum(1) / A[q].sum(), A[q].sum()))
        return out
    # housing strips: supports every 15 mm or so in two rows, at the edge of the opening and at the side wall
    y0, y1 = OTWOR_KORYTKA[1] / 2, OBUDOWA_SZER / 2
    xs = np.linspace(PLYTA_X[0] + 7, PLYTA_X[1] - 7, 17)
    sc = [(x, zn * (y0 + (y1 - y0) * q)) for zn in (1, -1) for x in xs for q in (0.25, 0.75)]
    podpory = najblizsze(dol & (np.abs(C[1]) > y0) & (np.abs(C[1]) < y1), sc, 14)
    nacisk = najblizsze(gora, obrys_podstawy(), 7)
    pod_srubami = [dol & (np.hypot(C[0] - x, C[1] - y) < PODKLADKA / 2 + 1) for x, y in sr]
    # a strap pulls the bracket down on the outer edge of the plate
    pod_katownikiem = [gora & (np.abs(C[0] - x) < KATOWNIK[2] / 2 + 2) & (zn * C[1] > PLYTA_SZER / 2 - 8) for x, zn in pasy]
    # very soft springs on the top face (0.01 N/mm in total) only make the system non-singular
    w = np.unique(ib.get_dofs(facets=bf[gora]).all())
    K = K + csr_matrix((np.full(len(w), 0.03 / len(w)), (w, w)), shape=K.shape)
    # unknowns: housing forces (up), base pressure (down), screws (up), straps (down) and 3 rigid motions of the base
    grupy = [p[0] for p in podpory + nacisk] + pod_srubami + pod_katownikiem
    np_, nn, ns, nk = len(podpory), len(nacisk), len(sr), len(pasy)
    zn = np.r_[np.ones(np_), -np.ones(nn), np.ones(ns), -np.ones(nk)]
    F = np.column_stack([z * sila(q) for z, q in zip(zn, grupy)])
    U = pypardiso.PyPardisoSolver().solve(K.tocsr(), F)
    CC = F.T @ U
    n = len(zn)
    pos = np.array([p[1] for p in podpory + nacisk] + list(sr)
                   + [(C[:2, q] * A[q]).sum(1) / A[q].sum() for q in pod_katownikiem])
    J = np.column_stack([np.ones(n), pos]) * zn[:, None]
    baza = np.arange(n)
    baza = (baza >= np_) & (baza < np_ + nn + ns)       # forces between the arm base and the plate
    # stress is read 3 mm away from screws, as in mes_fem.py
    Xq = np.array([[0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], float)
    bs = Basis(m, e, quadrature=(Xq, np.ones(4) / 24))
    Xg = m.p[:, m.t].mean(1)
    dalej = np.min([np.hypot(Xg[0] - x, Xg[1] - y) for x, y in sr + [(x, z * KATOWNIK_Y) for x, z in pasy]], 0) > PODKLADKA / 2 + 3
    wynik = {}
    for pas, (e_pasa, _) in MATERIAL_PASA.items():
        k_pasa = sztywnosc_pasa(e_pasa)
        podat = np.r_[np.full(np_, 2 / PODPORA_K), np.full(nn, 1 / 5e3), np.full(ns, 1 / 1e4), np.full(nk, 1 / k_pasa)]
        for t0 in (0.0, NACIAG):
            wst = np.r_[np.zeros(n - nk), np.full(nk, t0 / k_pasa)]        # shortening of the straps from the tension
            w = dict(pas=(0,), theta=(0,), vm=(0,), sruba=(0,), u=(0,), docisk=(0,), pasy=[0.0] * nk)
            for fi in [None] + list(np.radians(np.arange(0, 360, 15))):
                Mx, My = (0, 0) if fi is None else (-MOMENT * 1000 * math.sin(fi), MOMENT * 1000 * math.cos(fi))
                akt = np.ones(n, bool)
                for _ in range(200):
                    a = np.where(akt)[0]
                    g = np.where(baza[a])[0]
                    na = len(a)
                    M, b = np.zeros((na + 3, na + 3)), np.zeros(na + 3)
                    M[:na, :na] = CC[np.ix_(a, a)] + np.diag(podat[a])
                    b[:na] = wst[a]
                    M[g, na:] = -J[a[g]]
                    M[na:, g] = -J[a[g]].T
                    b[na:] = [CIEZAR, CIEZAR * RAMIE_X + My, CIEZAR * RAMIE_Y - Mx]
                    x = np.linalg.solve(M, b)
                    p, W = np.zeros(n), x[na:]
                    p[a] = x[:na]
                    u = CC @ p
                    wcisk = np.where(baza, J @ W - u, wst - u)
                    nowe = np.where(akt, p > 0, wcisk > 0)
                    if (nowe == akt).all():
                        break
                    akt = nowe
                else:
                    raise RuntimeError(f'{material}, {uklad}: kontakt nie zbiegł się dla kierunku {fi}')
                uu = U @ p
                fk = p[-nk:]
                # equilibrium of the whole plate: housing minus straps carry the weight and the moment
                ma_byc = np.array([CIEZAR, CIEZAR * RAMIE_X + My, CIEZAR * RAMIE_Y - Mx])
                jest = (np.column_stack([np.ones(np_), pos[:np_]]).T @ p[:np_]
                        - np.column_stack([np.ones(nk), pos[-nk:]]).T @ fk)
                if np.any(np.abs(jest - ma_byc) > (0.02 * CIEZAR, 120, 120)):
                    raise RuntimeError(f'{material}: brak równowagi: {jest} zamiast {ma_byc}')
                if fi is None:
                    W0 = W
                    continue
                st = round(math.degrees(fi))
                w['pas'] = max(w['pas'], (float(fk.max()), st, tuple(np.round(pos[-nk:][int(np.argmax(fk))]).tolist())))
                w['pasy'] = [max(q, float(r)) for q, r in zip(w['pasy'], fk)]
                w['theta'] = max(w['theta'], (math.hypot(W[1] - W0[1], W[2] - W0[2]) * 1000, st))
                if st % 30 == 0:            # reading the stress is the slowest step
                    gr = bs.interpolate(uu).grad
                    ep = 0.5 * (gr + gr.transpose(1, 0, 2, 3))
                    s = 2 * mu * ep
                    for i in range(3):
                        s[i, i] += lam * (ep[0, 0] + ep[1, 1] + ep[2, 2])
                    vm = np.sqrt(0.5 * ((s[0, 0] - s[1, 1]) ** 2 + (s[1, 1] - s[2, 2]) ** 2 + (s[2, 2] - s[0, 0]) ** 2)
                                 + 3 * (s[0, 1] ** 2 + s[1, 2] ** 2 + s[0, 2] ** 2)).max(1)
                    w['vm'] = max(w['vm'], (float(vm[dalej].max()), st))
                w['sruba'] = max(w['sruba'], (float(p[np_ + nn:np_ + nn + ns].max()), st))
                w['u'] = max(w['u'], (float(np.ptp(uu[ib.nodal_dofs[2]])), st))
                pole = np.array([q[2] for q in podpory])
                w['docisk'] = max(w['docisk'], (float((p[:np_] / pole).max()), st))
            wynik[pas, t0] = w
    return wynik


def polaczenia(f, pas):
    """Stresses in one strap and its screws at the force f [N]. Returns (name, value, limit, unit, safety factor)."""
    rm = MATERIAL_PASA[pas][1]
    stos = SZPARA + COFNIECIE[1] - 1                            # thickest pack of spacers
    e = stos + PAS_GRUB / 2
    r = [z - np.mean(Z_M3) for z in Z_M3]
    wyrw = f * e * max(r) / sum(q * q for q in r)               # pull on the outer M3 from the eccentric strap
    w_m3 = math.pi * 2.39 ** 3 / 32
    zgin = f / OTWORY_ILE * e / w_m3                            # screws alone, as if the spacers were loose
    docisk = {k: m * 1000 / (0.2 * d) for k, (m, d) in DOKRECANIE.items()}       # N, one screw
    podkl = math.pi / 4 * (7.0 ** 2 - M3_PRZELOT ** 2)          # M3 washer
    out = [('pas przy szczelinie M4', f / ((PAS_SZER - OTWOR_M4) * PAS_GRUB), rm, 'MPa'),
           ('poślizg pasa pod 2 × M4 (samo tarcie)', f, 2 * docisk['M4'] * RELAKSACJA * TARCIE, 'N'),
           ('nacisk podkładki M3 na PLA od dokręcenia', docisk['M3'] / podkl, RM_PLA, 'MPa'),
           ('śruba M3 (5 szt.), zginanie bez pomocy dystansów', zgin, 640.0, 'MPa'),
           ('nacisk śruby M3 na otwór w ramie z PLA', f / OTWORY_ILE / (3.0 * SCIANKA_RAMY), RM_PLA, 'MPa'),
           ('nacisk śruby M3 na szczelinę pasa', f / OTWORY_ILE / (3.0 * PAS_GRUB), rm, 'MPa'),
           ('wyrywanie skrajnej śruby M3, nacisk podkładki na PLA', wyrw / podkl, RM_PLA, 'MPa'),
           ('hak (plan C), zginanie wargi', f * (SZPARA - HAK[0] + HAK[2] / 2) / (PAS_SZER * HAK[1] ** 2 / 6), 45.0, 'MPa')]
    return [(a, b, c, d, c / b) for a, b, c, d in out], wyrw


# ---------------------------------------------------------------------------
# CAD
# ---------------------------------------------------------------------------
def pudlo(x0, x1, y0, y1, z0, z1):
    return fp.pudelko(x0, x1, y0, y1, z0, z1)


def otwor_z(x, y, d, z0=-50.0, z1=50.0):
    return fp.walec_osi(fp.gp_Pnt(x, y, 0), fp.gp_Dir(0, 0, 1), z0, z1, d / 2)


def szczelina_z(x, y0, y1, d):
    """Through slot along y, round ends centred at y0 and y1."""
    s = fp.fuse(pudlo(x - d / 2, x + d / 2, y0, y1, -50, 50), otwor_z(x, y0, d))
    return fp.fuse(s, otwor_z(x, y1, d))


def pas_plaski(grub, dol_z=None):
    """Strap lying flat: x across, y = height above the top of the housing, z = thickness. Fits both plate thicknesses."""
    t = [m[0] for m in MATERIALY.values()]
    y0, y1 = min(t) + KATOWNIK_M4[0] - REG_PION, max(t) + KATOWNIK_M4[1] + REG_PION
    dol = Z_M3[-1] - M3_LUZ - M3_PRZELOT / 2 - 4.0
    gora = y1 + OTWOR_M4 / 2 + 4.0
    s = pudlo(-PAS_SZER / 2, PAS_SZER / 2, dol, gora, 0, grub)
    tn = [szczelina_z(0, y0, y1, OTWOR_M4)] + [szczelina_z(0, z - M3_LUZ, z + M3_LUZ, M3_PRZELOT) for z in Z_M3]
    return fp.one_solid(fp.cut(s, tn)), (dol, gora)


def dystans(grub):
    dl = OTWORY_Z[1] - OTWORY_Z[0]
    pol = dl / 2 + 0.75
    s = pudlo(-PAS_SZER / 2, PAS_SZER / 2, -pol - 4.7, pol + 4.7, 0, grub)
    return fp.one_solid(fp.cut(s, [szczelina_z(0, -pol, pol, M3_PRZELOT)]))


def pas_zapasowy():
    """Variant with the E-STOP left in place: wide strap for the 4 spare holes, 20 x 10."""
    t = [m[0] for m in MATERIALY.values()]
    y0, y1 = min(t) + KATOWNIK_M4[0] - REG_PION, max(t) + KATOWNIK_M4[1] + REG_PION
    dx, zz = ZAPASOWE
    s = pudlo(-dx / 2 - 6, dx / 2 + 6, -zz[1] - M3_LUZ - M3_PRZELOT / 2 - 4, y1 + OTWOR_M4 / 2 + 4, 0, PAS_GRUB)
    tn = [szczelina_z(-6.0, y0, y1, OTWOR_M4)]
    tn += [szczelina_z(zn * dx / 2, -z - M3_LUZ, -z + M3_LUZ, M3_PRZELOT) for zn in (1, -1) for z in zz]
    return fp.one_solid(fp.cut(s, tn))


def hak():
    """Plan C, printed on its side: x = distance from the strap towards the frame, y = height, z = width of the strap.

    Two hooks on both sides are tied by an M4 threaded rod under the frame, otherwise they would turn away from it."""
    leg, warga, zasieg = HAK
    x_ramy = SZPARA
    g, d = Z_M3[0] + 5.0, -RAMA_SPOD
    s = fp.fuse(pudlo(0, leg, d - warga, g, 0, PAS_SZER), pudlo(0, x_ramy + zasieg, d - warga, d, 0, PAS_SZER))
    r = x_ramy - leg - 0.5                                      # gusset in the corner, clear of the frame edge
    s = fp.fuse(s, fp.cut(pudlo(leg - 0.1, leg + r, d - 0.1, d + r, 0, PAS_SZER),
                          [fp.walec_osi(fp.gp_Pnt(leg + r, d + r, 0), fp.gp_Dir(0, 0, 1), -1, PAS_SZER + 1, r)]))
    os_x = fp.gp_Dir(1, 0, 0)
    tn = [fp.walec_osi(fp.gp_Pnt(0, z, PAS_SZER / 2), os_x, -1, leg + 1, M3_PRZELOT / 2) for z in Z_M3]
    tn += [fp.walec_osi(fp.gp_Pnt(0, z, PAS_SZER / 2), os_x, leg - 3.0, leg + 1, 3.2) for z in Z_M3]     # M3 nut, Ø6.4
    tn.append(fp.walec_osi(fp.gp_Pnt(0, d - warga / 2, PAS_SZER / 2), os_x, -1, x_ramy + zasieg + 1, OTWOR_M4 / 2))
    return fp.one_solid(fp.cut(s, tn))


def szablon_rogu():
    """Front left corner of the plate, 2 mm: bracket hole, arm screw hole, housing side and tray opening as grooves."""
    x0, x1, y1 = PAS_X - 17.0, PLYTA_X[1], PLYTA_SZER / 2
    lx, ly = max(sruby_ramienia(), key=lambda p: (p[0], p[1]))
    y0 = ly - 12.0
    s = pudlo(x0, x1, y0, y1, 0, 2.0)
    tn = [otwor_z(PAS_X, KATOWNIK_Y, OTWOR_M4), otwor_z(lx, ly, OTWOR_M4),
          pudlo(x0 - 1, x1 + 1, OBUDOWA_SZER / 2 - 0.4, OBUDOWA_SZER / 2 + 0.4, 1.2, 3),
          pudlo(x0 - 1, x1 + 1, OTWOR_KORYTKA[1] / 2 - 0.4, OTWOR_KORYTKA[1] / 2 + 0.4, 1.2, 3),
          pudlo(PAS_X - 0.4, PAS_X + 0.4, KATOWNIK_Y + 4, y1 + 1, 1.2, 3),
          pudlo(x0 - 1, lx - 14, y0 - 1, OTWOR_KORYTKA[1] / 2 - 8, -1, 3)]
    return fp.one_solid(fp.cut(s, tn))


def plyta_3d(t):
    """The plate with all holes, bottom at z = 0 (frame of this script). Countersinks from below, like in the DXF."""
    s = pudlo(PLYTA_X[0], PLYTA_X[1], -PLYTA_SZER / 2, PLYTA_SZER / 2, 0, t)
    r, kat = SZCZELINA_NAPINACZA / 2, [(x, zn * KATOWNIK_Y) for x, zn in UKLADY['4 pasy w rzędach']]
    tn = [otwor_z(x, y, OTWOR_M4) for x, y in sruby_ramienia() + kat] + [otwor_z(*przepust(), PRZEPUST[0])]
    tn += [fp.BRepPrimAPI_MakeCone(fp.gp_Ax2(fp.gp_Pnt(x, y, 0), fp.gp_Dir(0, 0, 1)), 4.5, 2.0, 2.5).Shape() for x, y in kat]
    for a, b in szczeliny():
        k = np.subtract(b, a) / math.dist(a, b)
        n = np.array([-k[1], k[0]]) * r
        pas = fp.graniastoslup([(tuple(p), tuple(q)) for p, q in ((a - n, b - n), (b - n, b + n), (b + n, a + n), (a + n, a - n))], -1, t + 1)
        tn += [fp.fuse(fp.fuse(pas, otwor_z(*a, 2 * r, -1, t + 1)), otwor_z(*b, 2 * r, -1, t + 1))]
    return fp.one_solid(fp.cut(s, tn))


def katownik_3d():
    """Steel angle: x along the plate edge, y = distance in from the edge, z up."""
    leg, g, b = KATOWNIK
    s = fp.fuse(pudlo(-b / 2, b / 2, 0, leg, 0, g), pudlo(-b / 2, b / 2, 0, g, 0, leg))
    os_y, y0 = fp.gp_Dir(0, 1, 0), PLYTA_SZER / 2 - KATOWNIK_Y
    tn = [fp.walec_osi(fp.gp_Pnt(0, 0, z), os_y, -1, g + 1, OTWOR_M4 / 2) for z in KATOWNIK_M4]
    sz = pudlo(-REG_WZDLUZ, REG_WZDLUZ, y0 - OTWOR_M4 / 2, y0 + OTWOR_M4 / 2, -1, g + 1)
    tn += [fp.fuse(fp.fuse(sz, otwor_z(-REG_WZDLUZ, y0, OTWOR_M4, -1, g + 1)), otwor_z(REG_WZDLUZ, y0, OTWOR_M4, -1, g + 1))]
    return fp.one_solid(fp.clean(fp.cut(s, tn)))


def do_zlozenia(material, z_podstawy):
    """Plate, brackets, straps and spacers for the arm assembly: (name, kind, solid, placement, description).

    z_podstawy: bottom of the arm base in the assembly, the plate touches it from below."""
    t = MATERIALY[material][0]

    def tr(p, x, z):        # placement from a point and the directions of local x and z, all in the plate frame
        def d(v):
            return fp.gp_Dir(-v[1], v[0], v[2])
        q = fp.gp_Trsf()
        q.SetDisplacement(fp.gp_Ax3(), fp.gp_Ax3(fp.gp_Pnt(RAMIE_Y - p[1], p[0] - RAMIE_X, p[2] - t + z_podstawy), d(z), d(x)))
        return q
    stos, reszta = [], SZPARA                       # spacers for the nominal gap, thickest first
    for g in sorted((g for g, n in DYSTANSE.items() for _ in range(n)), reverse=True):
        if g <= reszta + 1e-6:
            stos.append(g)
            reszta -= g
    if reszta > 1e-6:
        raise RuntimeError(f'dystanse nie wypełniają szpary {SZPARA}')
    out = [('ZAKUP_plyta_bazy_WSTEPNA', 'plyta', plyta_3d(t), tr((0, 0, 0), (1, 0, 0), (0, 0, 1)),
            f'{material}, {PLYTA_X[1] - PLYTA_X[0]:.0f} x {PLYTA_SZER:.0f}, wymiary bazy ze zdjęć (D23)')]
    for x, zn in UKLADY['4 pasy w rzędach']:
        n = ('przod' if x > 0 else 'tyl') + ('_lewy' if zn > 0 else '_prawy')
        wz, bok = (-zn, 0, 0), (0, zn, 0)
        out.append((f'ZAKUP_katownik_{n}', 'katownik', katownik_3d(), tr((x, zn * Y_PASA, t), wz, (0, 0, 1)), 'kątownik 25 x 25 x 2, szerokość 30'))
        out.append((f'DRUK_pas_{n}', 'pas', pas_plaski(PAS_GRUB)[0], tr((x, zn * Y_PASA, 0), wz, bok), 'pas 12 x 3 (cad/mocowanie_bazy)'))
        y = Y_RAMY
        for i, g in enumerate(stos, 1):
            out.append((f'DRUK_dystans_{g:.0f}_{n}_{i}', 'pas', dystans(g), tr((x, zn * y, float(np.mean(Z_M3))), wz, bok), f'dystans {g:.0f}'))
            y += g
    return out


def dxf(plik):
    """Plate outline and holes, DXF R12, mm. Layers: CIECIE (cut), POGLEBIENIE (countersink), OPIS (text)."""
    e = []

    def dodaj(typ, warstwa, **k):
        e.append('0\n%s\n8\n%s\n' % (typ, warstwa) + ''.join(f'{c[1:]}\n{v}\n' for c, v in k.items()))

    def linia(a, b):
        dodaj('LINE', 'CIECIE', c10=round(a[0], 4), c20=round(a[1], 4), c30=0, c11=round(b[0], 4), c21=round(b[1], 4), c31=0)

    def kolo(x, y, r, warstwa='CIECIE'):
        dodaj('CIRCLE', warstwa, c10=round(x, 4), c20=round(y, 4), c30=0, c40=round(r, 4))
    (x0, x1), y1 = PLYTA_X, PLYTA_SZER / 2
    rog = [(x0, -y1), (x1, -y1), (x1, y1), (x0, y1)]
    for i in range(4):
        linia(rog[i], rog[(i + 1) % 4])
    for x, y in sruby_ramienia():
        kolo(x, y, OTWOR_M4 / 2)
    for x, zn in UKLADY['4 pasy w rzędach']:
        kolo(x, zn * KATOWNIK_Y, OTWOR_M4 / 2)
        kolo(x, zn * KATOWNIK_Y, 4.5, 'POGLEBIENIE')
    kolo(*przepust(), PRZEPUST[0] / 2)
    r = SZCZELINA_NAPINACZA / 2
    for a, b in szczeliny():
        k = np.subtract(b, a) / math.dist(a, b)
        n = np.array([-k[1], k[0]]) * r
        kt = math.degrees(math.atan2(k[1], k[0]))
        linia(np.add(a, n), np.add(b, n))
        linia(np.subtract(a, n), np.subtract(b, n))
        for q, od in ((b, kt - 90), (a, kt + 90)):
            dodaj('ARC', 'CIECIE', c10=round(q[0], 4), c20=round(q[1], 4), c30=0, c40=r, c50=round(od % 360, 4),
                  c51=round((od + 180) % 360, 4))
    for i, tekst in enumerate(('WERSJA WSTEPNA, NIE CIAC PRZED PRZYMIARKA', 'przod robota ->',
                               '4 otwory przy krawedziach: poglebic stozkowo 90 st., fi 9, OD SPODU')):
        dodaj('TEXT', 'OPIS', c10=x0, c20=round(y1 + 8 + 9 * i, 3), c30=0, c40=5, c1=tekst)
    with open(plik, 'w', encoding='ascii', newline='\r\n') as h:
        h.write('0\nSECTION\n2\nHEADER\n9\n$ACADVER\n1\nAC1009\n9\n$INSUNITS\n70\n4\n0\nENDSEC\n0\nSECTION\n2\nENTITIES\n'
                + ''.join(e) + '0\nENDSEC\n0\nEOF\n')


def zapisz_cad(kat):
    os.makedirs(kat, exist_ok=True)
    czesci = {'pas': pas_plaski(PAS_GRUB)[0], 'przymiar_pas': pas_plaski(PRZYMIAR_GRUB)[0], 'przymiar_rog_plyty': szablon_rogu(),
              'wariant_pas_zapasowe_otwory': pas_zapasowy(), 'wariant_hak': hak()}
    czesci |= {f'dystans_{g:.0f}': dystans(g) for g in DYSTANSE}
    for n, s in czesci.items():
        if not fp.BRepCheck_Analyzer(s).IsValid():
            raise RuntimeError(f'{n}: niepoprawna bryła')
        base.write_step(s, os.path.join(kat, f'{n}.step'))
        fp.BRepMesh_IncrementalMesh(s, fp.STL_TOL, False, fp.STL_KAT, True)
        w = fp.StlAPI_Writer()
        w.ASCIIMode = False
        w.Write(s, os.path.join(kat, f'{n}.stl'))
        print(f'  {n}: ' + ' x '.join(f'{q:.1f}' for q in fp.bbox(s)) + f', {fp.volume(s) * 1.27 / 1000:.1f} g z PETG')
    dxf(os.path.join(kat, 'plyta_bazy_wstepny.dxf'))
    print('  plyta_bazy_wstepny.dxf')


# ---------------------------------------------------------------------------
# DRAWING
# ---------------------------------------------------------------------------
def rysuj(plik):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Rectangle
    PL, PA, RA, SZ, ST = '#f3e6cf', '#f0a030', '#8fa3b5', '#d9dde1', '#5b6670'
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(16, 8.4), width_ratios=(1.45, 1))
    # top view
    (x0, x1), y1 = PLYTA_X, PLYTA_SZER / 2
    ax.add_patch(Rectangle((-205, -OBUDOWA_SZER / 2), 390, OBUDOWA_SZER, fc=SZ, ec='#999999'))
    ax.add_patch(Rectangle((x0, -y1), x1 - x0, 2 * y1, fc=PL, ec=ST, lw=1.5))
    ax.add_patch(Rectangle((-RAMA[0] / 2, -RAMA[1] / 2), RAMA[0], RAMA[1], fc='none', ec='#33658a', ls='--', lw=1.2))
    ax.annotate('rama środkowa (pod spodem)', (0, -RAMA[1] / 2 + 4), color='#33658a', fontsize=8, ha='center')
    for zn in (1, -1):
        ax.plot([-205, 185], [zn * OTWOR_KORYTKA[1] / 2] * 2, color='#999999', ls=':', lw=1)
    ax.add_patch(Circle((RAMIE_X, RAMIE_Y), 100 * base.SCALE, fc='#d8e6f5', ec='#257de0', alpha=0.6))
    ax.add_patch(Rectangle((RAMIE_X - 165.84, RAMIE_Y - 42.19), 81.5, 84.38, fc='#d8e6f5', ec='#257de0', alpha=0.6))
    for x, y in sruby_ramienia():
        ax.add_patch(Circle((x, y), PODKLADKA / 2, fc='none', ec='#257de0'))
        ax.add_patch(Circle((x, y), OTWOR_M4 / 2, fc='white', ec='black'))
        ax.annotate(f'{x:.1f}; {y:.1f}', (x, y), xytext=(8, -12), textcoords='offset points', fontsize=8)
    for x, zn in UKLADY['4 pasy w rzędach']:
        y = zn * KATOWNIK_Y
        ax.add_patch(Rectangle((x - KATOWNIK[2] / 2, min(zn * y1, zn * (y1 - KATOWNIK[0]))), KATOWNIK[2], KATOWNIK[0], fc='#c9ced3', ec=ST))
        ax.add_patch(Rectangle((x - PAS_SZER / 2, min(zn * y1, zn * (y1 + PAS_GRUB))), PAS_SZER, PAS_GRUB, fc=PA, ec='black', lw=0.6))
        ax.add_patch(Circle((x, y), OTWOR_M4 / 2, fc='white', ec='black'))
        ax.annotate(f'{x:.1f}; {y:.1f}', (x, y), xytext=(-60 if x < 0 else 28, -3), textcoords='offset points', fontsize=8)
    ax.add_patch(Circle(przepust(), PRZEPUST[0] / 2, fc='white', ec='black'))
    ax.annotate('przewody\nØ20', przepust(), ha='center', va='center', fontsize=7)
    for a, b in szczeliny():
        ax.plot(*zip(a, b), color='black', lw=11, solid_capstyle='round')
        ax.plot(*zip(a, b), color='white', lw=9, solid_capstyle='round')
    for zn in (1, -1):
        ax.add_patch(Rectangle((zn * SZEW_X - ESTOP / 2, OBUDOWA_SZER / 2 - ESTOP + 5), ESTOP, ESTOP, fc='none', ec='#d03030', ls='--'))
    ax.annotate('E-STOP stoi w jednym z tych miejsc\n(strona i kierunek do sprawdzenia)', (0, y1 + 9), color='#d03030', fontsize=8, ha='center')
    ax.plot([RAMIE_X], [RAMIE_Y], '+', color='black', ms=12)
    ax.annotate(f'oś 1 ({RAMIE_X:.0f} przed środkiem ramy)', (RAMIE_X + 5, RAMIE_Y + 4), fontsize=8)
    ax.annotate('przód bazy →', (183, -y1 - 12), ha='right', fontsize=10)
    ax.set_title(f'Płyta {x1 - x0:.0f} × {PLYTA_SZER:.0f}, WSTĘPNA (nie ciąć przed przymiarką). Widok z góry', fontsize=10)
    ax.set_xlim(-212, 192)
    ax.set_ylim(-y1 - 20, y1 + 34)
    # section through a strap, plywood 10
    t = MATERIALY['sklejka 10'][0]
    yp, yr, yo = Y_PASA, Y_RAMY, OBUDOWA_SZER / 2
    dol, gora = pas_plaski(PAS_GRUB)[1]
    bx.add_patch(Rectangle((70, 0), yp - 70, t, fc=PL, ec=ST))
    bx.add_patch(Rectangle((OTWOR_KORYTKA[1] / 2, -4), yo - OTWOR_KORYTKA[1] / 2, 4, fc=SZ, ec='#888888'))
    bx.add_patch(Rectangle((yo - 3, -35), 3, 31, fc=SZ, ec='#888888'))
    bx.add_patch(Rectangle((yr - SCIANKA_RAMY, -RAMA_SPOD), SCIANKA_RAMY, RAMA_SPOD - 45, fc=RA, ec='#33658a'))
    bx.add_patch(Rectangle((70, -RAMA_SPOD), yr - 70, 4, fc=RA, ec='#33658a'))
    bx.add_patch(Rectangle((yp, dol), PAS_GRUB, gora - dol, fc=PA, ec='black', lw=0.7))
    pol = (OTWORY_Z[1] - OTWORY_Z[0]) / 2 + 5.45
    g0 = yr
    for g in (5, 5, 3, 2):
        bx.add_patch(Rectangle((g0, np.mean(Z_M3) - pol), g, 2 * pol, fc='#fbe3b5', ec='#a87820', lw=0.7))
        g0 += g
    kg = KATOWNIK[1]
    bx.add_patch(Rectangle((yp - KATOWNIK[0], t), KATOWNIK[0], kg, fc='#c9ced3', ec=ST))
    bx.add_patch(Rectangle((yp - kg, t), kg, KATOWNIK[0], fc='#c9ced3', ec=ST))
    for z in Z_M3:
        bx.add_patch(Rectangle((yr - SCIANKA_RAMY - 4, z - 1.5), yp + PAS_GRUB - yr + SCIANKA_RAMY + 4, 3, fc=ST, ec='none'))
        bx.add_patch(Rectangle((yp + PAS_GRUB, z - 2.75), 3, 5.5, fc=ST, ec='none'))
        bx.add_patch(Rectangle((yr - SCIANKA_RAMY - 2.4, z - 2.75), 2.4, 5.5, fc='#30363b', ec='none'))
    for z in KATOWNIK_M4:
        bx.add_patch(Rectangle((yp - kg - 5, t + z - 2), PAS_GRUB + kg + 9, 4, fc=ST, ec='none'))
    bx.add_patch(Rectangle((KATOWNIK_Y - 2, 0), 4, t + kg + 7, fc=ST, ec='none'))
    bx.axhline(-OBUDOWA_Z, color='#555555', lw=2)

    def opis(txt, xy, xt):
        bx.annotate(txt, xy, xytext=xt, fontsize=8.5, va='center', arrowprops=dict(arrowstyle='-', lw=0.6, color='#444444'))
    opis('kątownik 25 × 25 × 2,\n2 × M4 w szczelinie pasa (±8)', (yp - 1, t + 22), (145, 42))
    opis('M4 stożkowa od spodu,\nszczelina w kątowniku (±6)', (KATOWNIK_Y, t + 6), (76, 38))
    opis('płyta 10', (90, t / 2), (72, 22))
    opis('obudowa (PLA), wierzch\n175 nad podłogą', (105, -3), (60, -22))
    opis('pas 12 × 3', (yp + 2, -60), (146, -58))
    opis(f'dystanse, razem ok. {SZPARA:.0f}\n(tu 5 + 5 + 3 + 2)', (yr + 7, -94), (146, -84))
    opis('5 × M3, nakrętki w szczelinie\nramy (niepotwierdzona)', (yp + 5, Z_M3[2]), (146, Z_M3[2]))
    opis('rama środkowa (PLA)', (yr - 2, -70), (72, -70))
    opis('podłoga', (100, -OBUDOWA_Z), (72, -OBUDOWA_Z + 8))
    bx.set_title('Przekrój przez pas (grubości ścianek bazy założone)', fontsize=10)
    bx.set_xlim(58, 200)
    bx.set_ylim(-OBUDOWA_Z - 4, 58)
    for a in (ax, bx):
        a.set_aspect('equal')
        a.tick_params(labelsize=8)
    fig.tight_layout()
    fig.savefig(plik, dpi=110)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    arg = sys.argv[1:]
    cad = '--cad' in arg
    arg = [a for a in arg if a != '--cad']
    print(f'Płyta {PLYTA_X[1] - PLYTA_X[0]:.0f} x {PLYTA_SZER:.0f}, x od {PLYTA_X[0]:.0f} do {PLYTA_X[1]:.0f}, oś J1 w ({RAMIE_X:.0f}, '
          f'{RAMIE_Y:.0f}) od środka ramy (wymiary bazy ZE ZDJĘCIA, ok. ±5)')
    print('Otwory M4 ramienia: ' + '; '.join(f'({x:.1f}, {y:.1f})' for x, y in sruby_ramienia()))
    print('Szczeliny napinacza osi 1: ' + '; '.join(f'({a[0]:.1f}, {a[1]:.1f}) - ({b[0]:.1f}, {b[1]:.1f})' for a, b in szczeliny())
          + f', szerokość {SZCZELINA_NAPINACZA:.0f}')
    print(f'Przepust Ø{PRZEPUST[0]:.0f}: ({przepust()[0]:.1f}, {przepust()[1]:.1f}); kątowniki: (±{PAS_X:.1f}, ±{KATOWNIK_Y:.1f})')
    zle = [q for u in UKLADY.values() for q in sprawdz(u)]
    if zle:
        sys.exit('STOP: ' + '; '.join(zle))
    if cad:
        zapisz_cad(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cad', 'mocowanie_bazy'))
    if arg:
        rysuj(arg[0])
        print('Rysunek:', arg[0])
    if cad or arg:
        return
    print(f'\nMoment {MOMENT} N·m w najgorszym kierunku, ciężar {CIEZAR} N, zasięg ramienia {ZASIEG:.0f} mm')
    print('| płyta | masa [g] | układ | pas | naciąg [N] | największa siła w pasie [N] | śruba ramienia [N] | naprężenie płyty / dop. [MPa] | '
          'nacisk na obudowę [MPa] | ugięcie płyty [mm] | przechył [mrad] | koniec ramienia: płyta i pasy + podstawa [mm] |')
    print('|---|---|---|---|---|---|---|---|---|---|---|---|')
    h = float(os.environ.get('PLYTA_SIATKA', '9'))
    zad = [(mat, u, h) for mat in MATERIALY for u in UKLADY]
    with ProcessPoolExecutor(4) as pula:
        wyniki = list(pula.map(licz, *zip(*zad)))
    naj = 0.0
    for (mat, u, _), wyn in zip(zad, wyniki):
        t, _, dop, ro = MATERIALY[mat]
        for (pas, t0), w in wyn.items():
            th = w['theta'][0]
            naj = max(naj, w['pas'][0])
            print(f'| {mat} | {(PLYTA_X[1] - PLYTA_X[0]) * PLYTA_SZER * t * ro / 1000:.0f} | {u} | {pas} | {t0:.0f} | '
                  f'{w["pas"][0]:.0f} (kier. {w["pas"][1]}°, {w["pas"][2]}) | {w["sruba"][0]:.0f} | {w["vm"][0]:.1f} / {dop:.0f} | '
                  f'{w["docisk"][0]:.2f} | {w["u"][0]:.2f} | {th:.2f} | {th * ZASIEG / 1000:.1f} + {PODSTAWA_MRAD * ZASIEG / 1000:.1f} = '
                  f'{(th + PODSTAWA_MRAD) * ZASIEG / 1000:.1f} |')
    f = math.ceil(naj)
    for pas in MATERIAL_PASA:
        tab, wyrw = polaczenia(f, pas)
        print(f'\nJeden pas z {pas} przy {f} N; wyrywanie skrajnej śruby M3: {wyrw:.0f} N')
        for a, b, c, j, z in tab:
            print(f'  {a}: {b:.1f} {j}, granica {c:.0f}, zapas {z:.1f}' + ('' if z >= ZAPAS else '  << ZA MAŁO'))
    # friction: the tension and the weight hold the plate against braking and the axis 1 motor
    poziomo = CIEZAR / 9.81 * 1.0 + MOMENT_J1 * 1000 / (OBUDOWA_SZER / 2)
    for t0 in (NACIAG, 0.0):
        print(f'Przesuwanie płyty (hamowanie 1 m/s² i silnik osi 1): potrzeba {poziomo:.0f} N, tarcie przy naciągu {t0:.0f} N na pas: '
              f'{TARCIE * (4 * t0 + CIEZAR):.0f} N (gładko), {0.5 * (4 * t0 + CIEZAR):.0f} N (guma)')
    for mat, (t, *_) in MATERIALY.items():
        dl = fp.UCHO_GRUB + 1 + t + 1 + NAKRETKA_M4
        dk = t + KATOWNIK[1] + 1 + NAKRETKA_M4
        dlug = (12, 16, 20, 25, 30, 35)
        print(f'Śruby M4, {mat}: ucho {fp.UCHO_GRUB:.0f} + płyta {t:.0f} + 2 podkładki + nakrętka = {dl:.0f}, kupić M4x'
              f'{min(d for d in dlug if d >= dl + 1.4)}; stożkowa kątownika {dk:.0f}, kupić M4x{min(d for d in dlug if d >= dk + 1.4)}')
    m3 = [PAS_GRUB + 1 + SCIANKA_RAMY + 2.4 + 1 + SZPARA + z for z in (-COFNIECIE[1], 0, COFNIECIE[1] - 1)]
    print(f'Śruby M3 do ramy: potrzeba {m3[0]:.0f} / {m3[1]:.0f} / {m3[2]:.0f} przy dystansach {SZPARA - COFNIECIE[1]:.0f} / {SZPARA:.0f} / '
          f'{SZPARA + COFNIECIE[1] - 1:.0f} (ścianka ramy {SCIANKA_RAMY:.0f}: założenie)')


if __name__ == '__main__':
    main()
