"""Plate between the arm and the base tray, PRELIMINARY: holes, bracket forces, deflection (RAMIE.md D23).

Usage (from the robotic_arm_scaled directory):
    ../.venv/Scripts/python.exe tools/plyta_bazy.py [drawing.png]

The script writes no cutting files: the tray has to be measured first (constants marked "do pomiaru").
The printed tables are in Polish, like RAMIE.md.

Plate frame: tray centre = (0, 0), x forward, y left, z = 0 at the bottom of the plate.

Model: FEM plate (P2 elements) resting on the tray walls, which only push, and on the brackets, which hold both ways.
The arm base on top is rigid: it pushes along its outline and pulls on 6 M4 screws. The 12 N·m moment is applied in
24 directions together with the arm weight. Contact forces cannot be negative. The deflection of the PLA arm base
itself is added separately (PODSTAWA_MRAD, from the FEM of both base parts).
"""
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import gmsh
import numpy as np
import pypardiso
from skfem import Basis, ElementTetP2, ElementVector, MeshTet, asm
from skfem.models.elasticity import lame_parameters, linear_elasticity

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_scaled_cad as base  # noqa: E402
import fix_print as fp  # noqa: E402

# ---------------------------------------------------------------------------
# TRAY (mm): everything DO POMIARU (to be measured)
# ---------------------------------------------------------------------------
KORYTKO = (320.0, 195.0)        # outer length and width (do pomiaru)
KORYTKO_SCIANKA = 3.0           # wall thickness (do pomiaru)
KORYTKO_WYSOKOSC = 40.0         # wall height (do pomiaru)
KORYTKO_PODZIAL_X = 0.0         # where the two halves meet (do pomiaru; assumed: the middle)

# ---------------------------------------------------------------------------
# PLATE AND MOUNTING (mm)
# ---------------------------------------------------------------------------
# material: thickness, E [MPa], allowable stress [MPa], density [g/cm3]
# ASSUMPTION: cautious values, the same in both directions; check them against the datasheet of the purchased sheet.
MATERIALY = {'sklejka 10': (10.0, 6000.0, 10.0, 0.68), 'aluminium 4': (4.0, 70000.0, 50.0, 2.70)}
RAMIE_X, RAMIE_Y = 40.0, 0.0    # J1 axis relative to the tray centre
OTWOR_M4 = 4.5
PODKLADKA = 12.0                # DIN 9021 M4, 1 mm
NAKRETKA_M4 = 5.0               # height of a nylon lock nut (DIN 985)
PRZEPUST = (20.0, -118.0, 68.0)     # Ø, x and y from the J1 axis: arm cables, next to the axis 1 motor (left side)
SZCZELINA_NAPINACZA = 10.0      # width: Ø7 head and the key; cut through, so it also clears the screw heads
                                # that stick out 0.6 below the base (normal M4 head; a low DIN 7984 head does not)
# the axis 1 tensioner screws slide in slots of 1_podstawa_silnik_dol: slot ends in the assembly frame
NAPINACZ = ((10.21, -97.03), (26.74, -100.45))
KATOWNIK_X = (-130.0, 130.0)    # bracket positions along the long walls (one on each wall)
KATOWNIK_X_8 = (-130.0, -50.0, 50.0, 130.0)     # variant with 8 brackets
KATOWNIK_RAMIE = 25.0           # bracket leg (25 x 25, 2 mm steel)
KATOWNIK_SZER = 30.0
KATOWNIK_K = 1000.0             # N/mm, bracket with its screws in the PLA wall (estimate)
SRUBY_W_SCIANCE = 2             # M4 screws per bracket, through the long wall

# ---------------------------------------------------------------------------
# LOAD
# ---------------------------------------------------------------------------
MOMENT = 12.0                   # N·m, in any direction
CIEZAR = 30.0                   # N, arm with hardware and payload (analiza_przewracania.py: 3.15 kg)
MOMENT_J1 = 1.2                 # N·m, axis 1 motor: 0.18 N·m x 108/16
PODSTAWA_MRAD = 1.8             # mrad at 12 N·m: tilt of the axis 1 cover relative to a rigid plate (FEM of the base)
ZASIEG = 656.0                  # mm, TCP from the J1 axis at full horizontal reach (URDF)
PLA_DOP = 25.0 / 3              # MPa, across the layers, safety factor 3
E_PLA = 2500.0


def sruby_ramienia():
    """The 6 M4 holes, from the same constants as the lugs in fix_print.py (assembly: x_plate = y, y_plate = -x)."""
    cad = [(fp.USZY_R * math.cos(math.radians(k)), fp.USZY_R * math.sin(math.radians(k))) for k in fp.USZY_KATY]
    r_sc, x_sc, y_tyl = 100.0 * base.SCALE, 50.0 * base.SCALE, -165.84      # base wall, side and rear of the motor part
    cad += [(zn * (x_sc + fp.USZY_R - r_sc), y_tyl + fp.UCHO_POL_SZER) for zn in (1, -1)]
    return [(RAMIE_X + y, RAMIE_Y - x) for x, y in cad]


def katowniki(xs=KATOWNIK_X):
    """Bracket screws in the plate: (x, y)."""
    y = KORYTKO[1] / 2 - KORYTKO_SCIANKA - KATOWNIK_RAMIE / 2
    return [(x, zn * y) for x in xs for zn in (1, -1)]


def szczeliny():
    return [tuple((RAMIE_X + y, RAMIE_Y - zn * x) for x, y in NAPINACZ) for zn in (1, -1)]


def obrys_podstawy():
    """Points where the base pushes on the plate: the Ø168.75 wall and the walls of the motor part."""
    pts = [(83.0 * math.cos(t), 83.0 * math.sin(t)) for t in np.radians(np.arange(-65, 246, 11.0))]
    pts += [(zn * 41.0, y) for zn in (1, -1) for y in np.arange(-95.0, -165.0, -13.5)]
    pts += [(x, -164.5) for x in np.arange(-27.0, 28.0, 13.5)]
    return [(RAMIE_X + y, RAMIE_Y - x) for x, y in pts]


def odleglosc_odcinka(p, a, b):
    ab, ap = np.subtract(b, a), np.subtract(p, a)
    return float(np.linalg.norm(ap - ab * np.clip(ap @ ab / (ab @ ab), 0, 1)))


def sprawdz(kat):
    """Check that holes, nuts and brackets clear each other and the arm fits on the plate. Returns a list of problems."""
    zle, sr, (d, px, py) = [], sruby_ramienia(), PRZEPUST
    prz = (RAMIE_X + px, RAMIE_Y + py)
    brzeg = [KORYTKO[0] / 2 - KORYTKO_SCIANKA, KORYTKO[1] / 2 - KORYTKO_SCIANKA]
    for p in sr:
        if any(b - abs(v) < PODKLADKA / 2 + 1 for v, b in zip(p, brzeg)):
            zle.append(f'nakrętka śruby ramienia {np.round(p, 1)} wchodzi na ściankę korytka')
        for k in kat:
            dx, dy = max(abs(p[0] - k[0]) - KATOWNIK_SZER / 2, 0), max(abs(p[1] - k[1]) - KATOWNIK_RAMIE / 2, 0)
            if math.hypot(dx, dy) < PODKLADKA / 2 + 1:
                zle.append(f'nakrętka śruby ramienia {np.round(p, 1)} przy kątowniku {np.round(k, 1)}')
        if math.dist(p, prz) < PODKLADKA / 2 + d / 2 + 2:
            zle.append(f'przepust za blisko śruby ramienia {np.round(p, 1)}')
    for k in kat:
        if math.hypot(max(abs(prz[0] - k[0]) - KATOWNIK_SZER / 2, 0), max(abs(prz[1] - k[1]) - KATOWNIK_RAMIE / 2, 0)) < d / 2 + 2:
            zle.append(f'przepust za blisko kątownika {np.round(k, 1)}')
        if abs(k[0] - KORYTKO_PODZIAL_X) < KATOWNIK_SZER / 2 + 5:
            zle.append(f'kątownik {np.round(k, 1)} na styku połówek korytka')
    if any(b - abs(v) < d / 2 + 2 for v, b in zip(prz, brzeg)):
        zle.append('przepust wchodzi na ściankę korytka')
    if min(math.dist(prz, p) for p in obrys_podstawy()) < d / 2 + 3:
        zle.append('przepust pod podstawą ramienia')
    ob = np.array(obrys_podstawy() + sr)
    if np.any(np.abs(ob) > np.array(KORYTKO) / 2 - 1.5):
        zle.append('podstawa ramienia wystaje poza płytę')
    return zle


def siatka(t, kat):
    sr, (d, px, py) = sruby_ramienia(), PRZEPUST
    gmsh.initialize()
    o = gmsh.option.setNumber
    o('General.Terminal', 0)
    occ = gmsh.model.occ
    plyta = occ.addBox(-KORYTKO[0] / 2, -KORYTKO[1] / 2, 0, KORYTKO[0], KORYTKO[1], t)
    otw = [occ.addCylinder(x, y, -1, 0, 0, t + 2, OTWOR_M4 / 2) for x, y in sr + kat]
    otw.append(occ.addCylinder(RAMIE_X + px, RAMIE_Y + py, -1, 0, 0, t + 2, d / 2))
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
    o('Mesh.MeshSizeMax', 12)
    o('Mesh.MeshSizeFromCurvature', 0)
    o('Mesh.MeshSizeMin', 5)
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
        raise RuntimeError(f'siatka płyty ma płaski element ({v.min():.1e} mm3): zmień MeshSizeMax albo położenie kątowników')
    return m


def licz(material, xs=KATOWNIK_X):
    """Worst moment directions: bracket force, tilt, plate stress."""
    t, E, dop, _ = MATERIALY[material]
    kat, sr = katowniki(xs), sruby_ramienia()
    m = siatka(t, kat)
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
    # tray walls: a support every 15 mm or so, on a 6 mm strip along the edge (the mesh does not allow less)
    lx, ly = KORYTKO[0] / 2 - 3, KORYTKO[1] / 2 - 3
    sc = [(x, zn * ly) for zn in (1, -1) for x in np.linspace(-lx, lx, 22)]
    sc += [(zn * lx, y) for zn in (1, -1) for y in np.linspace(-ly, ly, 14)[1:-1]]
    pas = (np.abs(C[0]) > KORYTKO[0] / 2 - 6) | (np.abs(C[1]) > KORYTKO[1] / 2 - 6)
    podpory = najblizsze(dol & pas, sc, 12)
    nacisk = najblizsze(gora, obrys_podstawy(), 6)
    pod_srubami = [dol & (np.hypot(C[0] - x, C[1] - y) < PODKLADKA / 2 + 1) for x, y in sr]
    # brackets: springs in three directions (they also make the system non-singular)
    kat_f = [[sila(dol & (np.hypot(C[0] - x, C[1] - y) < 9), i) for i in range(3)] for x, y in kat]
    for f3 in kat_f:
        for f in f3:
            i = np.nonzero(f)[0]
            w = np.zeros((len(i), len(i))) + np.outer(f[i], f[i]) * KATOWNIK_K
            K = K + type(K)((w.ravel(), (np.repeat(i, len(i)), np.tile(i, len(i)))), shape=K.shape)
    # unknowns: wall forces (up), base pressure (down), screws (up) and 3 rigid motions of the base
    zn = np.r_[np.ones(len(podpory)), -np.ones(len(nacisk)), np.ones(len(sr))]
    F = np.column_stack([z * sila(q) for z, q in zip(zn, [p[0] for p in podpory + nacisk] + pod_srubami)])
    U = pypardiso.PyPardisoSolver().solve(K.tocsr(), F)
    CC = F.T @ U
    np_, n = len(podpory), len(zn)
    pos = np.array([p[1] for p in podpory + nacisk] + list(sr))
    k_sc = E_PLA / KORYTKO_WYSOKOSC * KORYTKO_SCIANKA * 15.0                # N/mm per support: compressed PLA wall
    podat = np.r_[np.full(np_, 1 / k_sc), np.full(len(nacisk), 1 / 5e3), np.full(len(sr), 1 / 1e4)]
    J = np.column_stack([np.ones(n), pos]) * zn[:, None]
    # stress is read 3 mm away from screws and brackets, as in mes_fem.py
    Xq = np.array([[0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], float)
    bs = Basis(m, e, quadrature=(Xq, np.ones(4) / 24))
    Xg = m.p[:, m.t].mean(1)
    dalej = np.min([np.hypot(Xg[0] - x, Xg[1] - y) for x, y in sr + kat], 0) > PODKLADKA / 2 + 3
    w = dict(kat=(0,), theta=(0,), vm=(0,), sruba=(0,), u=(0,))
    for fi in np.radians(np.arange(0, 360, 15)):
        Mx, My = -MOMENT * 1000 * math.sin(fi), MOMENT * 1000 * math.cos(fi)     # tilt towards fi
        akt = np.ones(n, bool)
        for _ in range(100):
            a = np.where(akt)[0]
            g = np.where(a >= np_)[0]
            na = len(a)
            M, b = np.zeros((na + 3, na + 3)), np.zeros(na + 3)
            M[:na, :na] = CC[np.ix_(a, a)] + np.diag(podat[a])
            M[g, na:] = -J[a[g]]
            M[na:, g] = -J[a[g]].T
            # equilibrium of the base: plate forces balance the weight on the J1 axis and the moment
            b[na:] = [CIEZAR, CIEZAR * RAMIE_X + My, CIEZAR * RAMIE_Y - Mx]
            x = np.linalg.solve(M, b)
            p, W = np.zeros(n), x[na:]
            p[a] = x[:na]
            u = CC @ p
            szpara = np.where(np.arange(n) < np_, -u, J @ W - u)
            nowe = np.where(akt, p > 0, szpara > 0)
            if (nowe == akt).all():
                break
            akt = nowe
        else:
            raise RuntimeError(f'{material}: kontakt nie zbiegł się dla kierunku {math.degrees(fi):.0f}°')
        uu = U @ p
        gr = bs.interpolate(uu).grad
        ep = 0.5 * (gr + gr.transpose(1, 0, 2, 3))
        s = 2 * mu * ep
        for i in range(3):
            s[i, i] += lam * (ep[0, 0] + ep[1, 1] + ep[2, 2])
        vm = np.sqrt(0.5 * ((s[0, 0] - s[1, 1]) ** 2 + (s[1, 1] - s[2, 2]) ** 2 + (s[2, 2] - s[0, 0]) ** 2)
                     + 3 * (s[0, 1] ** 2 + s[1, 2] ** 2 + s[0, 2] ** 2)).max(1)
        fk = [KATOWNIK_K * float(f3[2] @ uu) for f3 in kat_f]                   # > 0: the bracket is pulled up
        # equilibrium check of the whole plate: walls and brackets carry the weight and the moment
        ma_byc = np.array([CIEZAR, CIEZAR * RAMIE_X + My, CIEZAR * RAMIE_Y - Mx])
        jest = np.column_stack([np.ones(np_), pos[:np_]]).T @ p[:np_] - np.column_stack([np.ones(len(kat)), kat]).T @ fk
        if np.any(np.abs(jest - ma_byc) > (0.02 * CIEZAR, 100, 100)):
            raise RuntimeError(f'{material}: brak równowagi: {jest} zamiast {ma_byc}')
        st = round(math.degrees(fi))
        w['kat'] = max(w['kat'], (max(fk), st, tuple(np.round(kat[int(np.argmax(fk))]).tolist())))
        w['theta'] = max(w['theta'], (math.hypot(W[1], W[2]) * 1000, st))
        w['vm'] = max(w['vm'], (float(vm[dalej].max()), st))
        w['sruba'] = max(w['sruba'], (float(p[-len(sr):].max()), st))
        w['u'] = max(w['u'], (float(np.abs(uu[ib.nodal_dofs[2]]).max()), st))
    return w


def sciana(f_odr, ile):
    """Long PLA wall at one bracket: screw bearing pressure, bending across the layers. Result in MPa."""
    f_wzdluz = MOMENT_J1 * 1000 / KORYTKO[1] / (ile / 2)
    d_sruby = math.hypot(f_odr, f_wzdluz) / (SRUBY_W_SCIANCE * 4.0 * KORYTKO_SCIANKA)
    # the pull acts at the distance from the wall to the plate screw; plate and wall take half of the moment each
    ramie = KORYTKO_SCIANKA / 2 + KATOWNIK_RAMIE / 2
    zgin = f_odr * ramie / 2 / (KATOWNIK_SZER * KORYTKO_SCIANKA ** 2 / 6)
    return d_sruby, zgin


def rysuj(plik):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Rectangle
    fig, ax = plt.subplots(figsize=(11, 7.2))
    lx, ly = KORYTKO
    ax.add_patch(Rectangle((-lx / 2, -ly / 2), lx, ly, fc='#f3e6cf', ec='#555555', lw=1.5))
    s = KORYTKO_SCIANKA
    ax.add_patch(Rectangle((-lx / 2 + s, -ly / 2 + s), lx - 2 * s, ly - 2 * s, fc='none', ec='#999999', ls='--', lw=0.8))
    ax.plot([KORYTKO_PODZIAL_X] * 2, [-ly / 2, ly / 2], color='#999999', ls=':', lw=1)
    ax.add_patch(Circle((RAMIE_X, RAMIE_Y), 100 * base.SCALE, fc='#d8e6f5', ec='#257de0', alpha=0.6))
    ax.add_patch(Rectangle((RAMIE_X - 165.84, RAMIE_Y - 42.19), 81.5, 84.38, fc='#d8e6f5', ec='#257de0', alpha=0.6))
    for i, (x, y) in enumerate(sruby_ramienia()):
        ax.add_patch(Circle((x, y), PODKLADKA / 2, fc='none', ec='#257de0'))
        ax.add_patch(Circle((x, y), OTWOR_M4 / 2, fc='white', ec='black'))
        ax.annotate(f'{x:.1f}; {y:.1f}', (x, y), xytext=(8, 7), textcoords='offset points', fontsize=8)
    for x, y in katowniki():
        ax.add_patch(Rectangle((x - KATOWNIK_SZER / 2, y - KATOWNIK_RAMIE / 2), KATOWNIK_SZER, KATOWNIK_RAMIE, fc='#f4c7b0', ec='#c4501b'))
        ax.add_patch(Circle((x, y), OTWOR_M4 / 2, fc='white', ec='black'))
        ax.annotate(f'{x:.0f}; {y:.0f}', (x, y), xytext=(0, 9), textcoords='offset points', fontsize=8, ha='center')
    ax.add_patch(Circle((RAMIE_X + PRZEPUST[1], RAMIE_Y + PRZEPUST[2]), PRZEPUST[0] / 2, fc='white', ec='black'))
    ax.annotate('przewody Ø20', (RAMIE_X + PRZEPUST[1], RAMIE_Y + PRZEPUST[2]), ha='center', va='center', fontsize=7)
    for a, b in szczeliny():
        r = SZCZELINA_NAPINACZA / 2
        n = np.subtract(b, a) / math.dist(a, b)
        kt = math.atan2(n[1], n[0])
        q = [(b[0] + r * math.cos(kt + v), b[1] + r * math.sin(kt + v)) for v in np.linspace(-math.pi / 2, math.pi / 2, 20)]
        q += [(a[0] + r * math.cos(kt + v), a[1] + r * math.sin(kt + v)) for v in np.linspace(math.pi / 2, 1.5 * math.pi, 20)]
        ax.fill(*zip(*q), fc='white', ec='black')
    ax.annotate('oś J1', (RAMIE_X, RAMIE_Y), ha='center', fontsize=9)
    ax.annotate('przód bazy, LiDAR →', (lx / 2, -ly / 2 - 12), ha='right', fontsize=10)
    ax.set_title(f'Płyta {lx:.0f} × {ly:.0f}, WERSJA WSTĘPNA (korytko niezmierzone, nie ciąć). Widok z góry, mm od środka korytka', fontsize=10)
    ax.set_aspect('equal')
    ax.set_xlim(-lx / 2 - 12, lx / 2 + 12)
    ax.set_ylim(-ly / 2 - 20, ly / 2 + 12)
    fig.tight_layout()
    fig.savefig(plik, dpi=120)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    print(f'Płyta {KORYTKO[0]:.0f} x {KORYTKO[1]:.0f}, oś J1 w ({RAMIE_X:.0f}, {RAMIE_Y:.0f}) od środka korytka (wymiary korytka DO POMIARU)')
    print('Otwory M4 ramienia: ' + '; '.join(f'({x:.1f}, {y:.1f})' for x, y in sruby_ramienia()))
    print('Szczeliny napinacza osi 1: ' + '; '.join(f'({a[0]:.1f}, {a[1]:.1f}) - ({b[0]:.1f}, {b[1]:.1f})' for a, b in szczeliny())
          + f', szerokość {SZCZELINA_NAPINACZA:.0f}')
    print(f'Przepust Ø{PRZEPUST[0]:.0f}: ({RAMIE_X + PRZEPUST[1]:.1f}, {RAMIE_Y + PRZEPUST[2]:.1f}); '
          'kątowniki: ' + '; '.join(f'({x:.1f}, {y:.1f})' for x, y in katowniki()))
    zle = sprawdz(katowniki()) + sprawdz(katowniki(KATOWNIK_X_8))
    if zle:
        sys.exit('STOP: ' + '; '.join(zle))
    print(f'\nMoment {MOMENT} N·m w najgorszym kierunku, ciężar {CIEZAR} N, zasięg ramienia {ZASIEG:.0f} mm')
    print('| płyta | masa [g] | kątowniki | odrywanie jednego [N] | docisk śrub do ścianki [MPa] | zginanie ścianki [MPa] | '
          'śruba ramienia [N] | naprężenie płyty / dop. [MPa] | największe ugięcie płyty [mm] | przechył płyty [mrad] | koniec ramienia: płyta + podstawa [mm] |')
    print('|---|---|---|---|---|---|---|---|---|---|---|')
    warianty = [(mat, xs) for mat in MATERIALY for xs in (KATOWNIK_X, KATOWNIK_X_8)]
    with ProcessPoolExecutor(2) as pula:
        wyniki = list(pula.map(licz, *zip(*warianty)))
    for (mat, xs), w in zip(warianty, wyniki):
        t, _, dop, ro = MATERIALY[mat]
        ile = 2 * len(xs)
        docisk, zgin = sciana(w['kat'][0], ile)
        th = w['theta'][0]
        print(f'| {mat} | {KORYTKO[0] * KORYTKO[1] * t * ro / 1000:.0f} | {ile} | {w["kat"][0]:.0f} (kier. {w["kat"][1]}°, {w["kat"][2]}) | '
              f'{docisk:.1f} | {zgin:.1f} (dop. {PLA_DOP:.1f}) | {w["sruba"][0]:.0f} | {w["vm"][0]:.1f} / {dop:.0f} | {w["u"][0]:.2f} | {th:.2f} | '
              f'{th * ZASIEG / 1000:.1f} + {PODSTAWA_MRAD * ZASIEG / 1000:.1f} = {(th + PODSTAWA_MRAD) * ZASIEG / 1000:.1f} |')
    for mat, (t, *_) in MATERIALY.items():
        dl = fp.UCHO_GRUB + 1 + t + 1 + NAKRETKA_M4
        print(f'Śruba M4 ramienia, {mat}: ucho {fp.UCHO_GRUB:.0f} + płyta {t:.0f} + 2 podkładki + nakrętka = {dl:.0f}, '
              f'kupić M4x{min(d for d in (16, 20, 25, 30, 35) if d >= dl + 1.4)}')     # 2 threads out of the nut
    if len(sys.argv) > 1:
        rysuj(sys.argv[1])
        print('Rysunek:', sys.argv[1])


if __name__ == '__main__':
    main()
