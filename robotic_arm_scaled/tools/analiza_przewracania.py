"""Statyczna analiza przewracania bazy Mecanum z ramieniem 27/32 (wynik w RAMIE.md rozdz. 5).

Użycie (z katalogu robotic_arm_scaled):
    ../.venv/Scripts/python.exe tools/analiza_przewracania.py

Model:
- ramię: masy, środki mas i łańcuch przegubów z urdf/generated/robotic_arm_scaled_on_base.urdf
  (skala 27/32, napędy "small"), ładunek 130 g w punkcie TCP;
- baza: masa m_b nieznana (wszystko poza ramieniem: korpus, koła, akumulator, LiDAR), środek masy na środku
  między kołami, na wysokości H_BAZY nad podłogą;
- krawędzie przewracania: linie styku kół z podłogą (przód/tył: osie kół, bok: płaszczyzna środka kół);
- pozy: wszystkie kombinacje j1, j2, j3, j5 w granicach z URDF (siatka), j4 = j6 = 0, chwytak zamknięty;
  odrzucone pozy, w których ramię wchodzi w bazę albo w podłogę;
- hamowanie z opóźnieniem a: siła bezwładności m·a w środku masy każdego elementu, w stronę krawędzi.

Współczynnik bezpieczeństwa względem krawędzi: SF = momenty utrzymujące / momenty przewracające.
"""
import math
import os
import sys
import xml.etree.ElementTree as ET

import numpy as np

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URDF = os.path.join(PKG, 'urdf/generated/robotic_arm_scaled_on_base.urdf')
PNG = os.path.join(PKG, 'docs/img/przewracanie.png')

G = 9.81
LADUNEK = 0.130             # kg, w punkcie TCP
ROZSTAW_OSI = 0.350         # m, oś przednia - oś tylna
ROZSTAWY_KOL = (0.205, 0.220, 0.235)   # m, środek koła lewego - prawego (22 ± 1,5 cm, ze zdjęcia)
H_BAZY = 0.085              # m, wysokość środka masy bazy nad podłogą (ZAŁOŻENIE z base.xacro)
OPOZNIENIA = (0.0, 0.5, 1.0)
SF_CEL = 1.5
# obrys korpusu do odrzucania póz (base.xacro): długość, szerokość, wysokość tyłu i niższego przodu
KORPUS_L, KORPUS_W, KORPUS_H, PRZOD_H, PRZOD_L = 0.585, 0.260, 0.175, 0.150, 0.170
ODSTEP = 0.02               # m, ramię (grubość ~40 mm) nie może zejść bliżej niż tyle nad korpus / podłogę


def parse_urdf(path):
    root = ET.parse(path).getroot()
    links = {}
    for l in root.findall('link'):
        i = l.find('inertial')
        if i is None:
            links[l.get('name')] = (0.0, np.zeros(3))
            continue
        o = i.find('origin')
        c = np.array([float(v) for v in o.get('xyz').split()]) if o is not None else np.zeros(3)
        links[l.get('name')] = (float(i.find('mass').get('value')), c)
    joints = {}
    for j in root.findall('joint'):
        o = j.find('origin')
        xyz = np.array([float(v) for v in o.get('xyz', '0 0 0').split()]) if o is not None else np.zeros(3)
        rpy = [float(v) for v in o.get('rpy', '0 0 0').split()] if o is not None else [0, 0, 0]
        if any(abs(r) > 1e-12 for r in rpy):
            sys.exit(f'{j.get("name")}: rpy != 0, nieobsługiwane')
        ax = j.find('axis')
        lim = j.find('limit')
        joints[j.find('child').get('link')] = dict(
            name=j.get('name'), parent=j.find('parent').get('link'), type=j.get('type'), xyz=xyz,
            axis=np.array([float(v) for v in ax.get('xyz').split()]) if ax is not None else None,
            limit=(float(lim.get('lower')), float(lim.get('upper'))) if lim is not None and lim.get('lower') else None)
    return links, joints


def rot(axis, q):
    """Macierze obrotu (N,3,3) wokół osi axis o kąty q (N,)."""
    k = axis / np.linalg.norm(axis)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    s, c = np.sin(q)[:, None, None], np.cos(q)[:, None, None]
    return np.eye(3)[None] + s * K[None] + (1 - c) * (K @ K)[None]


def arm_subtree(joints, root='arm_base_link'):
    out, todo = [root], [root]
    while todo:
        p = todo.pop()
        for c, j in joints.items():
            if j['parent'] == p:
                out.append(c)
                todo.append(c)
    return out


def fk(joints, chain, q, mount):
    """Położenia (N,3) i obroty (N,3,3) wszystkich ogniw ramienia w układzie podłogi (środek bazy)."""
    n = len(next(iter(q.values())))
    R = {chain[0]: np.repeat(np.eye(3)[None], n, 0)}
    P = {chain[0]: np.repeat(mount[None], n, 0)}
    for c in chain[1:]:
        j = joints[c]
        Rp, Pp = R[j['parent']], P[j['parent']]
        P[c] = Pp + np.einsum('nij,j->ni', Rp, j['xyz'])
        if j['type'] == 'revolute':
            R[c] = Rp @ rot(j['axis'], q.get(j['name'], np.zeros(n)))
        else:
            R[c] = Rp
    return R, P


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    links, joints = parse_urdf(URDF)
    # układ podłogi: base_footprint (środek bazy na podłodze) -> base_link -> arm_mount
    mount = joints['base_link']['xyz'] + joints['arm_base_link']['xyz']
    chain = arm_subtree(joints)
    lim = {joints[c]['name']: joints[c]['limit'] for c in chain if joints[c]['type'] == 'revolute'}

    # siatka póz
    def grid(name, step):
        lo, hi = lim[name]
        return np.radians(np.arange(math.degrees(lo), math.degrees(hi) + 1e-6, step))
    g1, g2, g3, g5 = grid('arm_joint1', 15), grid('arm_joint2', 5), grid('arm_joint3', 5), grid('arm_joint5', 15)
    Q = np.array(np.meshgrid(g1, g2, g3, g5, indexing='ij')).reshape(4, -1)
    q = {'arm_joint1': Q[0], 'arm_joint2': Q[1], 'arm_joint3': Q[2], 'arm_joint5': Q[3]}
    R, P = fk(joints, chain, q, mount)

    # elementy masowe ramienia
    mass, com = [], []
    for c in chain:
        m, ci = links[c]
        if m > 0:
            mass.append(m)
            com.append(P[c] + np.einsum('nij,j->ni', R[c], ci))
    mass.append(LADUNEK)
    com.append(P['arm_tcp'])
    mass = np.array(mass)
    com = np.stack(com, 1)                  # (N, elementy, 3)
    m_arm = mass.sum()

    # odrzucenie póz: punkty wzdłuż osi ramienia nie mogą wejść w korpus ani w podłogę
    kosci = ['arm_link2', 'arm_link3', 'arm_link4', 'arm_link5', 'arm_link6', 'arm_tcp']
    ok = np.ones(Q.shape[1], bool)
    for a, b in zip(kosci[:-1], kosci[1:]):
        for t in np.linspace(0, 1, 6):
            p = P[a] * (1 - t) + P[b] * t
            nad = (np.abs(p[:, 0]) <= KORPUS_L / 2) & (np.abs(p[:, 1]) <= KORPUS_W / 2)
            gora = np.where(p[:, 0] > KORPUS_L / 2 - PRZOD_L, PRZOD_H, KORPUS_H)
            zmin = np.where(nad, gora + ODSTEP, ODSTEP)
            ok &= p[:, 2] >= zmin
    print(f'Ramię: {m_arm - LADUNEK:.3f} kg + ładunek {LADUNEK:.3f} kg; podstawa ramienia x={mount[0]:.3f} m, '
          f'z={mount[2]:.3f} m nad podłogą')
    print(f'Pozy: {Q.shape[1]} w siatce, {ok.sum()} bez kolizji z bazą/podłogą')

    # krawędzie: (nazwa, kierunek na zewnątrz n, odległość od środka d)
    def krawedzie(track):
        return [('przód', np.array([1, 0, 0]), ROZSTAW_OSI / 2), ('tył', np.array([-1, 0, 0]), ROZSTAW_OSI / 2),
                ('bok prawy', np.array([0, -1, 0]), track / 2), ('bok lewy', np.array([0, 1, 0]), track / 2)]

    def momenty(n, d, a, idx=None):
        """S_arm, O_arm (N·m) dla póz (z ramieniem + ładunkiem)."""
        c = com if idx is None else com[idx]
        r = d - c @ n                       # ramię siły ciężaru względem krawędzi, >0 = po stronie bazy
        S = (mass * G * np.clip(r, 0, None)).sum(-1)
        O = (mass * G * np.clip(-r, 0, None)).sum(-1) + (mass * a * c[..., 2]).sum(-1)
        return S, O

    def m_min(S, O, d, a, sf):
        """masa bazy, przy której SF = sf: (m_b·g·d + S) = sf·(O + m_b·a·h)."""
        den = G * d - sf * a * H_BAZY
        return np.where(sf * O - S <= 0, 0.0, (sf * O - S) / den)

    def sf_of(S, O, d, a, mb):
        return (mb * G * d + S) / (O + mb * a * H_BAZY)

    wyniki = {}
    stopnie = np.degrees(Q)
    print('\n## Najgorsze pozy i minimalna masa bazy')
    print('| kierunek | rozstaw kół | opóźnienie | najgorsza poza j1/j2/j3/j5 [°] | środek masy ramienia+ładunku '
          'x/y/z [mm] | m_b przy SF=1 [kg] | m_b przy SF=1,5 [kg] |')
    print('|---|---|---|---|---|---|---|')
    for track in ROZSTAWY_KOL:
        for nazwa, n, d in krawedzie(track):
            if nazwa.startswith('bok') or track == ROZSTAWY_KOL[1]:
                for a in OPOZNIENIA:
                    S, O = momenty(n, d, a)
                    need = np.where(ok, m_min(S, O, d, a, SF_CEL), -1)
                    i = int(np.argmax(need))
                    m1 = float(m_min(S[i], O[i], d, a, 1.0))
                    cm = (mass[:, None] * com[i]).sum(0) / m_arm
                    wyniki[(nazwa, track, a)] = dict(i=i, S=S[i], O=O[i], d=d, m15=float(need[i]), m1=m1)
                    if nazwa.startswith('bok') or track == ROZSTAWY_KOL[1]:
                        print(f'| {nazwa} | {track * 100:.1f} cm | {a:.1f} m/s² | '
                              f'{"/".join(f"{v:.0f}" for v in stopnie[:, i])} | '
                              f'{cm[0] * 1000:.0f} / {cm[1] * 1000:.0f} / {cm[2] * 1000:.0f} | {m1:.2f} | '
                              f'{float(need[i]):.2f} |')

    # pełny wysięg poziomo (j2 = 10°, przedramię i dłoń poziomo), dla porównania
    print('\n## Pełny wysięg poziomo (j2=10°, j3=-10°, j5=0)')
    for j1, nazwa, n, d in ((0, 'przód', np.array([1, 0, 0]), ROZSTAW_OSI / 2),
                            (-90, 'bok prawy', np.array([0, -1, 0]), ROZSTAWY_KOL[1] / 2)):
        qq = {'arm_joint1': np.radians([j1]), 'arm_joint2': np.radians([10.0]), 'arm_joint3': np.radians([-10.0]),
              'arm_joint5': np.zeros(1)}
        Rh, Ph = fk(joints, chain, qq, mount)
        cc = [Ph[c] + np.einsum('nij,j->ni', Rh[c], links[c][1]) for c in chain if links[c][0] > 0] + [Ph['arm_tcp']]
        cc = np.stack(cc, 1)[0]
        r = d - cc @ n
        S = float((mass * G * np.clip(r, 0, None)).sum())
        O = float((mass * G * np.clip(-r, 0, None)).sum())
        tcp = Ph['arm_tcp'][0]
        print(f'{nazwa}: TCP x={tcp[0] * 1000:.0f} y={tcp[1] * 1000:.0f} z={tcp[2] * 1000:.0f} mm, '
              f'm_b przy SF=1: {float(m_min(S, O, d, 0, 1)):.2f} kg, przy SF=1,5: {float(m_min(S, O, d, 0, 1.5)):.2f} kg')

    # tabela SF od masy bazy (najgorsza poza dla każdego przypadku)
    masy = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8]
    print('\n## SF w najgorszej pozie w zależności od masy bazy (rozstaw kół 22 cm)')
    print('| kierunek | opóźnienie | ' + ' | '.join(f'{m:g} kg' for m in masy) + ' |')
    print('|---|---|' + '---|' * len(masy))
    for nazwa in ('przód', 'tył', 'bok prawy', 'bok lewy'):
        for a in OPOZNIENIA:
            w = wyniki[(nazwa, ROZSTAWY_KOL[1], a)]
            # najgorsza poza zależy od m_b; liczymy min SF po wszystkich pozach dla każdej masy
            n, d = [(k[1], k[2]) for k in krawedzie(ROZSTAWY_KOL[1]) if k[0] == nazwa][0]
            S, O = momenty(n, d, a, np.where(ok)[0])
            with np.errstate(divide='ignore'):
                vals = [float(np.min(sf_of(S, O, d, a, m))) for m in masy]
            print(f'| {nazwa} | {a:.1f} m/s² | ' + ' | '.join(f'{v:.2f}' for v in vals) + ' |')

    rysuj(wyniki, momenty, sf_of, krawedzie, ok)


def rysuj(wyniki, momenty, sf_of, krawedzie, ok):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    INK, INK2, GRID, SURF = '#191919', '#666666', '#e6e6e6', '#ffffff'
    KOL = {'przód': '#257de0', 'tył': '#f47230', 'bok prawy': '#00b894'}
    mb = np.linspace(0.5, 8, 151)
    idx = np.where(ok)[0]
    fig, axs = plt.subplots(1, 3, figsize=(13, 4.6), sharey=True, facecolor=SURF)
    for ax, a in zip(axs, OPOZNIENIA):
        ax.set_facecolor(SURF)
        ponad = []
        for nazwa, col in KOL.items():
            curves = {}
            for track in ROZSTAWY_KOL if nazwa.startswith('bok') else (ROZSTAWY_KOL[1],):
                n, d = [(k[1], k[2]) for k in krawedzie(track) if k[0] == nazwa][0]
                S, O = momenty(n, d, a, idx)
                with np.errstate(divide='ignore'):
                    curves[track] = np.array([np.min(sf_of(S, O, d, a, m)) for m in mb])
            if len(curves) > 1:
                ax.fill_between(mb, curves[ROZSTAWY_KOL[0]], curves[ROZSTAWY_KOL[2]], color=col, alpha=0.18, lw=0)
            y = curves[ROZSTAWY_KOL[1]]
            ax.plot(mb, y, color=col, lw=2)
            ymax = 3.9
            if y[0] > ymax:                 # cała krzywa ponad skalą
                ponad.append(nazwa)
            elif y[-1] <= ymax:             # etykieta na końcu linii
                ax.annotate(nazwa, (mb[-1], y[-1]), xytext=(4, 0), textcoords='offset points', va='center',
                            fontsize=9, color=INK, annotation_clip=False)
            else:                           # etykieta tam, gdzie linia wychodzi górą
                k = int(np.argmax(y > ymax))
                ax.annotate(nazwa, (mb[k], ymax), xytext=(6, -2), textcoords='offset points', va='top', ha='left',
                            fontsize=9, color=INK)
            if nazwa == 'bok prawy' and y[0] < SF_CEL < y[-1]:
                k = int(np.argmax(y >= SF_CEL))
                x0 = np.interp(SF_CEL, y[k - 1:k + 1], mb[k - 1:k + 1])
                ax.plot([x0], [SF_CEL], 'o', ms=8, color=col, mec=SURF, mew=2, zorder=5)
                ax.annotate(f'{x0:.1f} kg'.replace('.', ','), (x0, SF_CEL), xytext=(8, -12), textcoords='offset points',
                            fontsize=9, color=INK, fontweight='bold')
        if ponad:
            ax.text(0.98, 0.03, ', '.join(ponad) + ': SF > 4 (poza skalą)', transform=ax.transAxes, ha='right', va='bottom',
                    fontsize=8, color=INK2)
        ax.axhline(SF_CEL, color=INK2, lw=1, ls=(0, (4, 3)), zorder=1)
        ax.axhline(1.0, color=INK2, lw=1, zorder=1)
        ax.text(7.95, SF_CEL + 0.05, 'SF = 1,5 (cel)', fontsize=8, color=INK2, ha='right')
        ax.text(7.95, 1.05, 'SF = 1 (przewrócenie)', fontsize=8, color=INK2, ha='right')
        ax.set_title('stoi w miejscu' if a == 0 else f'hamowanie {a:.1f} m/s²'.replace('.', ','), fontsize=11,
                     color=INK, loc='left')
        ax.set_xlim(0.5, 8)
        ax.set_ylim(0, 4)
        ax.set_xlabel('masa bazy bez ramienia [kg]', color=INK2, fontsize=9)
        ax.grid(True, color=GRID, lw=0.8)
        for s in ('top', 'right'):
            ax.spines[s].set_visible(False)
        for s in ('left', 'bottom'):
            ax.spines[s].set_color(GRID)
        ax.tick_params(colors=INK2, labelsize=8)
    axs[0].set_ylabel('współczynnik bezpieczeństwa SF\n(najgorsza poza, 130 g w chwytaku)', color=INK2, fontsize=9)
    fig.text(0.01, 0.005, 'Pas wokół linii „bok prawy”: rozstaw kół 20,5–23,5 cm (linia: 22 cm). Bok lewy jest '
             'mniej groźny (j1 tylko do +45°), tylko w tabeli.', fontsize=8, color=INK2)
    fig.tight_layout(rect=(0, 0.04, 0.97, 1))
    os.makedirs(os.path.dirname(PNG), exist_ok=True)
    fig.savefig(PNG, dpi=130, facecolor=SURF)
    print(f'\nWykres: {os.path.relpath(PNG, PKG)}')


if __name__ == '__main__':
    main()
