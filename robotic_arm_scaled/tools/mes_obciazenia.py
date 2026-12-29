"""Obciążenia części nośnych do MES (wynik: docs/mes/obciazenia.json, skrót w RAMIE.md rozdz. 5).

Użycie (z katalogu robotic_arm_scaled):
    ../.venv/Scripts/python.exe tools/mes_obciazenia.py <katalog 3d_models>

Katalog 3d_models jest potrzebny tylko po położenia części w złożeniu (jak w fix_print.py).

Przypadek obciążenia (jeden, statyczny): ramię w pełnym wysięgu poziomo (j2 = 10° = dolny limit, przedramię
i dłoń poziomo, j1 = j4 = j6 = 0), 130 g w chwytaku. Masy i środki mas z URDF (wydruki z pracy Pasia × (27/32)³,
napędy "small"); masa wydruków członu rozdzielona na części według szacunku masy wydruku (ścianki + 20% wypełnienia).
Momenty w przegubach 2, 3 i 5 przenoszą paski GT2: siła użyteczna F = M / r koła na osi, naciąg wstępny T0 na cięgno;
na oś działa F + 2·T0 (cięgno czynne T0 + F, bierne T0: wariant ostrożny).

Wszystkie siły i momenty w wynikach są w układzie współrzędnych pliku cad/step/<część>.step (tak jak po imporcie
do Inventora), momenty względem środka ciężkości zaznaczonych ścian.
"""
import json
import math
import os
import sys

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepGProp import BRepGProp
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Torus
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Trsf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analiza_przewracania as ap   # noqa: E402  (URDF i kinematyka)
import build_scaled_cad as base     # noqa: E402
import fix_print as fp              # noqa: E402

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(PKG, 'docs/mes/obciazenia.json')
S = base.SCALE
G = 9.81
LADUNEK = 0.130
T0 = 20.0                    # N, naciąg wstępny jednego cięgna paska GT2 6 mm (ZAŁOŻENIE, typowo 10–30 N)
POZA = {'arm_joint2': 10.0, 'arm_joint3': -10.0}   # stopnie; pozostałe przeguby 0
SCIANKA = 1.2                # mm, ścianki wydruku do szacunku masy (3 obrysy 0,4)
WYPELNIENIE = 0.20           # wypełnienie do szacunku masy (jak typowo u Pasia)

# Osie przegubów i kąty rysunku złożenia (z tools/build_arm_meshes.py, oryginał 1:1, mm)
J2o = np.array([0.0, -0.139, 187.3])
J3o = np.array([0.0, -167.939, 477.938])
J5o = np.array([-70.3, 60.56, 424.782])
Q2 = math.degrees(math.atan2(J3o[2] - J2o[2], J3o[1] - J2o[1]))
Q23 = math.degrees(math.atan2(J5o[2] - J3o[2], J5o[1] - J3o[1]))
Q235 = 22.0
UKLAD_CZLONU = {'arm_link1': (J2o, 0.0), 'arm_link2': (J2o, Q2), 'arm_link3': (J3o, Q23),
                'arm_link4': (np.array([J5o[0], J3o[1], J3o[2]]), Q23), 'arm_link5': (J5o, Q235)}
J2, J3, J5 = J2o * S, J3o * S, J5o * S
# części członów (do podziału masy wydruków) i położenia kół pasowych (złożenie, mm)
CZESCI = {
    'arm_link1': ['1_zebatka_108', '1_gora_obrotowa', '2_trzymacz_silnika', '2_stojak_lewy',
                  '2_stojak_prawy_silnik', '2_laczenie_stojakow'],
    'arm_link2': ['2_zebatka_108', '3_ramie_glowne', '3_ramie_klapa', '3_lokiec_lacznik', '3_lokiec_silnik'],
    'arm_link4': ['4_na_wal_silnika', '4_przedramie_silnik', '4_przedramie_klapa'],
}
SILNIK2_KOLO = np.array([0.0, J2[1], J2[2] - 0.108 * 1000 * S])   # koło 20 z. silnika barku, pod osią J2
SILNIK3_OS = np.array([22.4, -29.264, 208.518])    # silnik osi 3 (środek otworu Ø25,31 w 3_ramie_glowne)
POSREDNI = np.array([10.0, -75.248, 288.166])      # oś koła pośredniego 54/27
SILNIK5_OS = np.array([-73.7, -83.509, 389.723])   # silnik osi 5 (otwór Ø22,4 w 4_przedramie_silnik)
R108, R54, R27, R20, R16 = (z * 2.0 / (2 * math.pi) for z in (108, 54, 27, 20, 16))   # mm, średnice podziałowe
LOZ_J2 = (np.array([-30.7, J2[1], J2[2]]), np.array([30.7, J2[1], J2[2]]))   # łożyska 607 w 2_zebatka_108
# Do własnego MES bęben bez zębów (108 zębów z zaokrągleniami dawało siatkę ponad pamięć): pierścień od tuż pod dnem
# wrębów (r 33,35) do ponad wierzchołki (r 34,12) wycięty w paśmie zębów; pasek działa na łuku opasania.
BEBEN_BEZ_ZEBOW = dict(r=[33.30, 35.0], z=[27.4219, 40.0781])
OPASANIE = 216.0     # stopnie, łuk opasania paska barku na kole 108 (koło 20 pod spodem)
LOZ_J5 = (np.array([-65.2, J5[1], J5[2]]), np.array([-53.4, J5[1], J5[2]]))  # łożyska 607 w 5_zebatka_54


def to_ros(v):
    v = np.asarray(v, float)
    return np.array([v[..., 1], -v[..., 0], v[..., 2]]).T if v.ndim > 1 else np.array([v[1], -v[0], v[2]])


def from_ros(v):
    return np.array([-v[1], v[0], v[2]])


def rp(a_deg):
    a = math.radians(a_deg)
    return np.column_stack([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])


class Kinematyka:
    """Złożenie (mm, skala 27/32) <-> człon URDF <-> świat w pozie obliczeniowej (m)."""

    def __init__(self):
        links, joints = ap.parse_urdf(ap.URDF)
        chain = ap.arm_subtree(joints)
        q = {n: np.radians([v]) for n, v in POZA.items()}
        R, P = ap.fk(joints, chain, q, np.zeros(3))
        self.R = {k: v[0] for k, v in R.items()}
        self.P = {k: v[0] for k, v in P.items()}
        self.links, self.joints, self.chain = links, joints, chain

    def pkt(self, p_cad, link):
        o, a = UKLAD_CZLONU[link]
        p_l = rp(a).T @ (to_ros(np.asarray(p_cad, float)) - to_ros(o * S)) / 1000.0
        return self.P[link] + self.R[link] @ p_l

    def wek(self, v_cad, link):
        return self.R[link] @ rp(UKLAD_CZLONU[link][1]).T @ to_ros(np.asarray(v_cad, float))

    def wek_do_cad(self, v_w, link):
        return from_ros(rp(UKLAD_CZLONU[link][1]) @ self.R[link].T @ np.asarray(v_w, float))

    def bryly(self, root):
        """Masy URDF w poddrzewie root (bez ładunku): lista (nazwa, m, środek masy w świecie)."""
        out, todo = [], [root]
        while todo:
            c = todo.pop()
            m, com = self.links[c]
            if m > 0:
                out.append((c, m, self.P[c] + self.R[c] @ com))
            todo += [k for k, j in self.joints.items() if j['parent'] == c]
        return out


def placement(name):
    fcstd, body, _ = base.PARTS[name]
    loc = base.load(fcstd, body).Location().Transformation()
    Rm = np.array([[loc.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)])
    v = loc.TranslationPart()
    return Rm, np.array([v.X(), v.Y(), v.Z()]) * S


def sciany(shape, Rm, t):
    """Opis ścian części: typ, średnica, oś/normalna, pole, środek (lokalnie i w złożeniu)."""
    out = []
    for i, f in enumerate(fp.faces(shape)):
        ad = BRepAdaptor_Surface(f)
        g = GProp_GProps()
        BRepGProp.SurfaceProperties_s(f, g)
        c = g.CentreOfMass()
        d = dict(i=i, A=g.Mass(), c=np.array([c.X(), c.Y(), c.Z()]), typ='inne', D=0.0, n=np.zeros(3))
        if ad.GetType() == GeomAbs_Cylinder:
            ax = ad.Cylinder().Axis().Direction()
            d.update(typ='cyl', D=2 * ad.Cylinder().Radius(), n=np.array([ax.X(), ax.Y(), ax.Z()]))
        elif ad.GetType() == GeomAbs_Plane:
            ax = ad.Plane().Axis().Direction()
            d.update(typ='pl', n=np.array([ax.X(), ax.Y(), ax.Z()]))
        elif ad.GetType() == GeomAbs_Torus:
            d.update(typ='tor', D=2 * ad.Torus().MajorRadius(), r=ad.Torus().MinorRadius())
        d['c_cad'] = Rm @ d['c'] + t
        d['n_cad'] = Rm @ d['n']
        out.append(d)
    return out


def masa_wydruku(shape):
    gv, gs = GProp_GProps(), GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, gv)
    BRepGProp.SurfaceProperties_s(shape, gs)
    V, A = gv.Mass(), gs.Mass()
    sc = min(V, A * SCIANKA)
    c = gv.CentreOfMass()
    return sc + WYPELNIENIE * (V - sc), V, np.array([c.X(), c.Y(), c.Z()])


# --- wybór ścian (współrzędne złożenia) ---
def cyl(D, near=None, R=2.0):
    pts = None if near is None else np.atleast_2d(near)
    return lambda f: f['typ'] == 'cyl' and abs(f['D'] - D) < 0.03 and (
        pts is None or np.min(np.linalg.norm(pts - f['c_cad'], axis=1)) < R)


def pl(n, near, R=2.0, A=(0, 1e9)):
    n = np.asarray(n, float) / np.linalg.norm(n)
    pts = np.atleast_2d(near)
    return lambda f: f['typ'] == 'pl' and abs(f['n_cad'] @ n) > 0.99 and A[0] < f['A'] < A[1] and \
        np.min(np.linalg.norm(pts - f['c_cad'], axis=1)) < R


def tor(r, D):
    """Zaokrąglenie (torus) o promieniu r wokół krawędzi okręgu Ø D."""
    return lambda f: f['typ'] == 'tor' and abs(f['r'] - r) < 0.01 and abs(f['D'] - D) < 0.05


def lub(*sel):
    return lambda f: any(s(f) for s in sel)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    base.SRC = sys.argv[1]
    k = Kinematyka()
    gw = np.array([0.0, 0.0, -G])
    os_x_cad = np.array([1.0, 0.0, 0.0])

    # --- masy części członów 1, 2, 4 ---
    czesc = {}   # nazwa -> dict(m, com_w, link, shape, Rm, t, V)
    for link, names in CZESCI.items():
        est = {}
        for n in names:
            sh = fp.read_step(os.path.join(PKG, 'cad/step', f'{n}.step'))
            Rm, t = placement(n)
            me, V, com = masa_wydruku(sh)
            est[n] = (me, V, com, sh, Rm, t)
        tot = sum(v[0] for v in est.values())
        m_link = k.links[link][0]
        for n, (me, V, com, sh, Rm, t) in est.items():
            czesc[n] = dict(m=m_link * me / tot, V=V, com_w=k.pkt(Rm @ com + t, link), link=link, shape=sh,
                            Rm=Rm, t=t)

    def ciezar(m, p):
        return (m * gw, p)

    # bryły URDF za przegubami (z ładunkiem w TCP)
    tcp = k.P['arm_tcp']
    za_j5 = [ciezar(m, p) for _, m, p in k.bryly('arm_link5')] + [ciezar(LADUNEK, tcp)]
    za_j3 = [ciezar(m, p) for _, m, p in k.bryly('arm_link3')] + [ciezar(LADUNEK, tcp)]
    silnik3 = [ciezar(m, p) for c, m, p in k.bryly('arm_link2') if c == 'arm_motor3']
    silnik5 = [ciezar(m, p) for c, m, p in k.bryly('arm_link4') if c == 'arm_motor5']
    silnik2 = [ciezar(m, p) for c, m, p in k.bryly('arm_link1') if c == 'arm_motor2']

    def moment(sily, o):
        return sum((np.cross(p - o, F) for F, p in sily), np.zeros(3))

    def suma(sily):
        return sum((F for F, _ in sily), np.zeros(3))

    def u(a, b):
        d = b - a
        return d / np.linalg.norm(d)

    def pasek(a, ra, b, rb, tau_a, os_):
        """Pasek między kołem A (środek a, promień ra) i kołem B. tau_a = moment paska na kole A (wektor osiowy).
        Zwraca (siła paska na koło A, siła użyteczna F, moment paska na kole B). Na koło B działa -R_A.
        Wypadkowa: wzdłuż linii środków F + 2·T0 (cięgno czynne T0 + F, bierne T0) plus składowa poprzeczna,
        bo przy różnych kołach cięgna nie są równoległe: (b - a) × R_A = tau_a·(1 - rb/ra)."""
        d = b - a
        d -= (d @ os_) * os_
        F = np.linalg.norm(tau_a) / (ra / 1000)
        R = (F + 2 * T0) * d / np.linalg.norm(d) + np.cross(tau_a * (1 - rb / ra), d) / (d @ d)
        return R, F, -tau_a * rb / ra

    # --- oś 5 ---
    j5w, a5 = k.pkt(J5, 'arm_link4'), k.wek(os_x_cad, 'arm_link4')
    m5w = k.pkt(SILNIK5_OS, 'arm_link4')
    M5 = a5 @ moment(za_j5, j5w)
    C5 = -M5 * a5
    R5, F5, tau_m5 = pasek(j5w, R54, m5w, R16, C5, a5)
    pas5 = [(R5, j5w)]
    # obciążenie łożysk J5 (z kołem 5_zebatka_54 i dłonią)
    sily_j5 = za_j5 + pas5
    Fj5 = suma(sily_j5)
    pk, ps = k.pkt(LOZ_J5[1], 'arm_link4'), k.pkt(LOZ_J5[0], 'arm_link4')
    pm = (pk + ps) / 2
    Mj5 = moment(sily_j5, pm) + C5
    Mj5 -= (Mj5 @ a5) * a5
    e5 = np.linalg.norm(pk - ps) / 2
    roz5 = np.cross(Mj5, a5) / e5                  # F_klapa(+a) - F_silnik(-a) ... a5 wskazuje +x złożenia
    # a5 = kierunek +x złożenia; łożysko klapy ma większe x niż łożysko silnika
    sgn = 1.0 if (pk - ps) @ a5 > 0 else -1.0
    F_lk = Fj5 / 2 + sgn * roz5 / 2
    F_ls = Fj5 / 2 - sgn * roz5 / 2

    # --- oś 3 ---
    j3w, a3 = k.pkt(J3, 'arm_link2'), k.wek(os_x_cad, 'arm_link2')
    M3 = a3 @ moment(za_j3, j3w)
    C3 = -M3 * a3
    pw = k.pkt(POSREDNI, 'arm_link2')
    m3w = k.pkt(SILNIK3_OS, 'arm_link2')
    R3_2, F3_2, tau_p2 = pasek(j3w, R54, pw, R27, C3, a3)      # stopień 2: koło pośrednie 27 -> 54 na osi 3
    R3_1, F3_1, tau_m3 = pasek(pw, R54, m3w, R16, -tau_p2, a3)  # stopień 1: silnik 16 -> koło pośrednie 54
    pas3_na_os3 = (R3_2, j3w)
    pas3_posredni = -R3_2 + R3_1                    # momenty obu stopni na kole pośrednim się znoszą
    pas3_silnik = -R3_1

    # --- oś 2 ---
    j2w, a2 = k.pkt(J2, 'arm_link1'), k.wek(os_x_cad, 'arm_link1')
    lok = [ciezar(czesc[n]['m'], czesc[n]['com_w']) for n in ('3_lokiec_lacznik', '3_lokiec_silnik')]
    pol = [ciezar(czesc[n]['m'], czesc[n]['com_w']) for n in ('3_ramie_glowne', '3_ramie_klapa')]
    D2 = lok + pol + silnik3 + za_j3                   # wszystko, co wisi na bębnie barku
    M2 = a2 @ moment(D2, j2w)
    C2 = -M2 * a2
    m2w = k.pkt(SILNIK2_KOLO, 'arm_link1')
    u2 = u(j2w, m2w)
    R2, F2, tau_m2 = pasek(j2w, R108, m2w, R20, C2, a2)
    pas2 = (R2, j2w)
    beben = ciezar(czesc['2_zebatka_108']['m'], czesc['2_zebatka_108']['com_w'])
    sily_j2 = D2 + [beben, pas2]
    Fj2 = suma(sily_j2)
    pL, pR = k.pkt(LOZ_J2[0], 'arm_link2'), k.pkt(LOZ_J2[1], 'arm_link2')
    pm2 = (pL + pR) / 2
    Mj2 = moment(sily_j2, pm2) + C2
    Mj2 -= (Mj2 @ a2) * a2
    e2 = np.linalg.norm(pR - pL) / 2
    d2 = np.cross(Mj2, a2) / e2
    sg2 = 1.0 if (pR - pL) @ a2 > 0 else -1.0
    F_lR = Fj2 / 2 + sg2 * d2 / 2
    F_lL = Fj2 / 2 - sg2 * d2 / 2

    print(f'Poza: j2={POZA["arm_joint2"]}°, j3={POZA["arm_joint3"]}° (przedramię poziomo), ładunek {LADUNEK} kg')
    print(f'Momenty od ciężaru: M2 = {abs(M2):.2f} Nm, M3 = {abs(M3):.2f} Nm, M5 = {abs(M5):.3f} Nm')
    print(f'Paski: oś 2 F = {F2:.1f} N (na oś {F2 + 2 * T0:.1f} N); oś 3 stopień 2 F = {F3_2:.1f} N, stopień 1 '
          f'F = {F3_1:.1f} N; oś 5 F = {F5:.1f} N; naciąg wstępny T0 = {T0} N na cięgno')
    print(f'Łożyska J2: lewe |F| = {np.linalg.norm(F_lL):.1f} N, prawe |F| = {np.linalg.norm(F_lR):.1f} N; '
          f'J5: silnik {np.linalg.norm(F_ls):.1f} N, klapa {np.linalg.norm(F_lk):.1f} N')
    print(f'Moment silnika na wale (wynika z pasków): oś 2 {np.linalg.norm(tau_m2):.2f} Nm, '
          f'oś 3 {np.linalg.norm(tau_m3):.3f} Nm, oś 5 {np.linalg.norm(tau_m5):.3f} Nm')
    for n in sorted(czesc):
        print(f'  masa wydruku {n:24s} {czesc[n]["m"] * 1000:6.1f} g (V = {czesc[n]["V"] / 1000:6.1f} cm3)')

    # --- układ E: łokieć z przedramieniem, na połówkach ramienia ---
    sily_E = lok + za_j3 + [pas3_na_os3]

    # --- definicje części: utwierdzenia i obciążenia (współrzędne złożenia) ---
    os_ramienia = np.array([0.0, -0.5, 0.866])
    os_przedr = np.array([0.0, 0.974, -0.227])
    defs = {
        '2_zebatka_108': dict(
            opis='bęben barku (koło 108 z.): wisi na dwóch łożyskach 607 na osi J2, ramię przykręcone 4 śrubami M3',
            fixed=('gniazda łożysk 607 (Ø19,15) z dnami', lub(cyl(19.15), pl([1, 0, 0], [[-27.7, J2[1], J2[2]],
                                                                                         [27.7, J2[1], J2[2]]], 1.0))),
            loads=[
                ('ramie', 'ramię z łokciem, przedramieniem, silnikiem osi 3 i ładunkiem: 4 otwory Ø4,56 + płaski '
                          'blat pod ramieniem', lub(cyl(4.56), pl(os_ramienia, [-19.9, -19.5, 191.6], 2.0)),
                 'sily', D2),
                ('pasek', 'pasek osi 2 na zębach (dolne ok. 216° wieńca, opasanie): siła w stronę silnika + moment '
                          'trzymający ramię', 'zeby', 'pasek2', None),
            ]),
        '3_ramie_glowne': dict(
            opis='połówka ramienia (strona silnika osi 3): przykręcona 2 śrubami M3 do bębna barku',
            fixed=('2 otwory Ø3,88 (śruby do bębna) + płaskie dno pod łbami',
                   lub(cyl(3.88), pl(os_ramienia, [16.8, -19.5, 191.6], 2.0))),
            loads=[
                ('lokiec', 'połowa obciążenia z łokcia (części łokcia, przedramię, dłoń, ładunek, pasek na osi 3): '
                           '2 otwory Ø4,73', cyl(4.73, [[29.3, -126.9, 346.9], [29.3, -100.3, 362.3]], 1.5),
                 'polowa_E', None),
                ('posredni', 'połowa siły od pasków na kole pośrednim: otwór wkładki Ø4,00', cyl(4.00, [25.3, *POSREDNI[1:]]),
                 'posredni', None),
                ('silnik3', 'silnik osi 3 (ciężar + pasek stopnia 1): 4 otwory Ø3,4', cyl(3.40, SILNIK3_OS, 25),
                 'silnik3', None),
            ]),
        '3_ramie_klapa': dict(
            opis='połówka ramienia (klapa): przykręcona 2 śrubami M3 do bębna barku',
            fixed=('2 otwory Ø3,88 (śruby do bębna) + płaskie dno pod łbami',
                   lub(cyl(3.88), pl(os_ramienia, [-16.8, -19.5, 191.6], 2.0))),
            loads=[
                ('lokiec', 'połowa obciążenia z łokcia: 2 otwory Ø4,73',
                 cyl(4.73, [[-29.1, -126.9, 346.9], [-29.1, -100.3, 362.3]], 1.5), 'polowa_E', None),
                ('posredni', 'połowa siły od pasków na kole pośrednim: otwór Ø7 stalowego kołka', cyl(7.0, [-22.0, *POSREDNI[1:]]),
                 'posredni', [-7.5, *POSREDNI[1:]]),     # punkt siły: środek łożyska na kołku
            ]),
        '2_stojak_lewy': dict(
            opis='lewy stojak barku: stoi na płycie obrotowej (2 śruby M3), trzyma stalowy kołek łożyska J2',
            fixed=('spód stopy + 2 pionowe otwory Ø3,88', lub(pl([0, 0, 1], [-43.0, -0.1, 31.2], 3.0),
                                                              cyl(3.88, [[-43.0, -47.4, 32.7], [-43.0, 47.1, 32.7]]))),
            # RAMIE.md D2 (b): łożysko siedzi na stalowym kołku Ø7, kołek przenosi siłę (i moment z ramienia
            # 3 mm od opory do środka łożyska) na ścianę otworu Ø7 × 12 w stojaku
            loads=[('lozysko', 'łożysko lewe J2 (ciężar ramienia + pasek) przez stalowy kołek: otwór Ø7,0',
                    cyl(7.00), 'lozL', None)]),
        '2_stojak_prawy_silnik': dict(
            opis='prawy stojak barku: stoi na płycie obrotowej (2 śruby M3), tulejka łożyska J2 na śrubie M2,5',
            fixed=('spód obu stóp + 2 pionowe otwory Ø3,88', lub(pl([0, 0, 1], [[43.0, 41.3, 31.2], [43.0, -41.6, 31.2]],
                                                                   3.0),
                                                                cyl(3.88, [[43.0, -47.4, 32.7], [43.0, 47.1, 32.7]]))),
            loads=[('lozysko', 'łożysko prawe J2: otwór wkładki Ø3,71 + czoło pod tulejką',
                    lub(cyl(3.71), pl([1, 0, 0], [33.7, J2[1], J2[2]], 1.0)), 'lozR', None)]),
        '1_gora_obrotowa': dict(
            opis='płyta obrotowa osi 1: leży na kulkach bieżni, przykręcona 4 śrubami M3 do koła 1_zebatka_108',
            fixed=('bieżnia kulek (kieszenie i kołnierzyki, spód płyty) + 4 otwory Ø3,88 przy osi', 'bieznia'),
            loads=[
                ('stojak_lewy', 'lewy stojak: 2 otwory wkładek Ø4,72', cyl(4.72, [[-43.0, -47.4, 29.1],
                                                                                   [-43.0, 47.1, 29.1]]), 'stopaL', None),
                ('stojak_prawy', 'prawy stojak: 2 otwory wkładek Ø4,72', cyl(4.72, [[43.0, -47.4, 29.1],
                                                                                     [43.0, 47.1, 29.1]]), 'stopaR', None),
                ('trzymacz', 'uchwyt silnika barku (ciężar silnika + reakcja paska): 2 otwory wkładek Ø4,72',
                 cyl(4.72, [[25.7, -31.3, 29.1], [25.7, 31.1, 29.1]]), 'trzymacz', None),
            ]),
        '4_przedramie_silnik': dict(
            opis='połówka przedramienia z silnikiem osi 5: przykręcona 4 śrubami M2,5 do 4_na_wal_silnika',
            fixed=('4 otwory wkładek Ø3,38 w ściance czołowej + ta ścianka',
                   lub(cyl(3.38, [[-52.6, -103.4, 387.4], [-66.1, -103.4, 387.4], [-52.6, -100.3, 400.6],
                                  [-66.1, -100.3, 400.6]]), pl(os_przedr, [-64.9, -103.9, 394.5], 2.0))),
            loads=[
                ('J5', 'łożysko J5 po stronie silnika: otwór wkładki Ø4,00 + czoło występu pod tulejką',
                 lub(cyl(4.00, [-70.7, J5[1], J5[2]]), pl([1, 0, 0], [-68.6, J5[1], J5[2]], 1.0, (40, 60))), 'J5s', None),
                ('klapa', 'klapa przedramienia (jej łożysko J5 + ciężar): 4 otwory wkładek Ø3,2', cyl(3.20), 'klapa5', None),
                ('silnik5', 'silnik osi 5 (ciężar + pasek): 4 otwory Ø3,4 + otwór Ø22,4', lub(cyl(3.40, SILNIK5_OS, 21.0), cyl(22.4)),
                 'silnik5', None),
            ]),
        '4_przedramie_klapa': dict(
            opis='klapa przedramienia: 4 śruby M2 do 4_przedramie_silnik, trzyma tulejkę łożyska J5',
            fixed=('4 otwory przelotowe Ø2,4', cyl(2.40)),
            loads=[('J5', 'łożysko J5 po stronie klapy: otwór wkładki Ø4,00 + czoło występu',
                    lub(cyl(4.00, [-47.9, J5[1], J5[2]]), pl([1, 0, 0], [-50.0, J5[1], J5[2]], 3.0, (40, 60))),
                    'J5k', None)]),
    }

    wynik = dict(poza=POZA, ladunek_kg=LADUNEK, T0_N=T0, M2_Nm=abs(M2), M3_Nm=abs(M3), M5_Nm=abs(M5),
                 F_pasek_N=dict(os2=F2, os3_st2=F3_2, os3_st1=F3_1, os5=F5), czesci={})
    for name, d in defs.items():
        link = czesc[name]['link'] if name in czesc else None
        Rm, t = placement(name)
        sh = fp.read_step(os.path.join(PKG, 'cad/step', f'{name}.step'))
        fs = sciany(sh, Rm, t)
        link = link or {'2_zebatka_108': 'arm_link2'}[name]
        for f in fs:
            f['c_w'] = k.pkt(f['c_cad'], link)

        def wybierz(sel):
            if sel == 'bieznia':
                return [f for f in fs if 69.5 < math.hypot(f['c_cad'][0], f['c_cad'][1] + 0.12) < 74.5
                        and f['c_cad'][2] < 27.6] + [f for f in fs if cyl(3.88)(f)]
            if sel == 'zeby':
                out = []
                for f in fs:
                    r = f['c_cad'] - J2
                    r[0] = 0.0
                    if 32.8 < np.linalg.norm(r) < 34.3 and abs(f['c_cad'][0]) < 6.4:
                        rw = k.wek(r, 'arm_link2')
                        if rw @ u2 / np.linalg.norm(rw) >= math.cos(math.radians(OPASANIE / 2)):
                            out.append(f)
                return out
            return [f for f in fs if sel(f)]

        def srodek(fl):
            A = sum(f['A'] for f in fl)
            return sum(f['A'] * f['c_w'] for f in fl) / A, sum(f['A'] * f['c'] for f in fl) / A

        def lokalnie(v_w):
            return Rm.T @ k.wek_do_cad(v_w, link)

        part = dict(opis=d['opis'], czlon=link, masa_kg=czesc[name]['m'], objetosc_mm3=czesc[name]['V'],
                    g_lokalnie=lokalnie(gw).tolist(), obciazenia=[])
        ff = wybierz(d['fixed'][1])
        uzyte = [f['i'] for f in ff]
        for L in d['loads']:
            uzyte += [f['i'] for f in wybierz(L[2])]
        if len(uzyte) != len(set(uzyte)):
            raise RuntimeError(f'{name}: ta sama ściana w dwóch warunkach brzegowych')
        if 'kontrola' in d:
            fk = wybierz(d['kontrola'][1])
            if not fk:
                raise RuntimeError(f'{name}: brak ścian miejsca kontrolnego')
            part['kontrola'] = dict(opis=d['kontrola'][0], sciany=[dict(A=f['A'], c=f['c'].tolist(), typ=f['typ'],
                                                                          D=f['D']) for f in fk])
        part['utwierdzenie'] = dict(opis=d['fixed'][0], sciany=[dict(A=f['A'], c=f['c'].tolist(), typ=f['typ'], D=f['D']) for f in ff])
        for lname, lopis, sel, rodzaj, extra in d['loads']:
            fl = wybierz(sel)
            cw, cl = srodek(fl)
            if rodzaj == 'sily':
                F, M = suma(extra), moment(extra, cw)
            elif rodzaj == 'pasek2':
                F = pas2[0]
                M = np.cross(j2w - cw, F) + C2
            elif rodzaj == 'polowa_E':
                # ośrodek E: środek 4 otworów obu połówek (x≈0); każda połówka: F/2 i M/2 względem własnego środka
                F = suma(sily_E) / 2
                cE = k.pkt(np.array([0.0, -113.6, 354.6]), 'arm_link2')
                M = (moment(sily_E, cE) + C3) / 2
            elif rodzaj == 'posredni':
                F = pas3_posredni / 2
                M = np.zeros(3) if extra is None else np.cross(k.pkt(np.array(extra), 'arm_link2') - cw, F)
            elif rodzaj == 'silnik3':
                F = suma(silnik3) + pas3_silnik
                M = moment(silnik3, cw) + np.cross(m3w - cw, pas3_silnik) + tau_m3
            elif rodzaj in ('lozL', 'lozR'):
                Fb, pb = (F_lL, pL) if rodzaj == 'lozL' else (F_lR, pR)
                F, M = Fb, np.cross(pb - cw, Fb)
            elif rodzaj in ('stopaL', 'stopaR'):
                Fb, pb = (F_lL, pL) if rodzaj == 'stopaL' else (F_lR, pR)
                st = czesc['2_stojak_lewy' if rodzaj == 'stopaL' else '2_stojak_prawy_silnik']
                W = st['m'] * gw
                F = Fb + W
                M = np.cross(pb - cw, Fb) + np.cross(st['com_w'] - cw, W)
            elif rodzaj == 'trzymacz':
                tr = czesc['2_trzymacz_silnika']
                sil = silnik2 + [ciezar(tr['m'], tr['com_w']), (-R2, m2w)]
                F = suma(sil)
                M = moment(sil, cw) + tau_m2
            elif rodzaj in ('J5s', 'J5k'):
                Fb, pb = (F_ls, ps) if rodzaj == 'J5s' else (F_lk, pk)
                F, M = Fb, np.cross(pb - cw, Fb)
            elif rodzaj == 'klapa5':
                kl = czesc['4_przedramie_klapa']
                W = kl['m'] * gw
                F = F_lk + W
                M = np.cross(pk - cw, F_lk) + np.cross(kl['com_w'] - cw, W)
            elif rodzaj == 'silnik5':
                F = suma(silnik5) - R5
                M = moment(silnik5, cw) + np.cross(m5w - cw, -R5) + tau_m5
            part['obciazenia'].append(dict(
                nazwa=lname, opis=lopis, sciany=[dict(A=f['A'], c=f['c'].tolist(), typ=f['typ'], D=f['D'])
                                                 for f in fl],
                srodek=cl.tolist(), F_N=lokalnie(F).tolist(), M_Nm=lokalnie(M).tolist()))
            if rodzaj == 'pasek2':
                kier = lokalnie(u2)
                kier[2] = 0.0
                part['uproszczenie_mes'] = dict(opis='zęby wycięte do dna wrębów (tylko własny MES)',
                                                pierscien=BEBEN_BEZ_ZEBOW)
                part['obciazenia'][-1]['mes_cyl'] = dict(r=BEBEN_BEZ_ZEBOW['r'][0], z=BEBEN_BEZ_ZEBOW['z'],
                                                         kierunek=(kier / np.linalg.norm(kier)).tolist(),
                                                         kat=OPASANIE / 2)
        cf_w, cf_l = srodek(ff)
        Fs = czesc[name]['m'] * gw
        Ms = np.cross(czesc[name]['com_w'] - cf_w, Fs)
        for L, (lname, _, sel, _, _) in zip(part['obciazenia'], d['loads']):
            cw_, _ = srodek(wybierz(sel))
            Fw = k.wek(Rm @ np.array(L['F_N']), link)
            Fs = Fs + Fw
            Ms = Ms + k.wek(Rm @ np.array(L['M_Nm']), link) + np.cross(cw_ - cf_w, Fw)
        part['reakcja_utwierdzenia'] = dict(srodek=cf_l.tolist(), F_N=(-lokalnie(Fs)).tolist(),
                                            M_Nm=(-lokalnie(Ms)).tolist())
        wynik['czesci'][name] = part
        print(f'\n== {name}: masa {czesc[name]["m"] * 1000:.0f} g, utwierdzenie: {len(ff)} ścian')
        for L in part['obciazenia']:
            F, M = np.array(L['F_N']), np.array(L['M_Nm'])
            print(f'   {L["nazwa"]:12s} {len(L["sciany"]):3d} ścian  F = ({F[0]:+7.2f}, {F[1]:+7.2f}, {F[2]:+7.2f}) N '
                  f'|F| = {np.linalg.norm(F):6.2f}   M = ({M[0]:+6.3f}, {M[1]:+6.3f}, {M[2]:+6.3f}) Nm '
                  f'|M| = {np.linalg.norm(M):5.3f}   środek ({L["srodek"][0]:.1f}, {L["srodek"][1]:.1f}, '
                  f'{L["srodek"][2]:.1f})')
        R_ = part['reakcja_utwierdzenia']
        print(f'   reakcja utwierdzenia F = ({R_["F_N"][0]:+7.2f}, {R_["F_N"][1]:+7.2f}, {R_["F_N"][2]:+7.2f}) N, '
              f'M = ({R_["M_Nm"][0]:+6.3f}, {R_["M_Nm"][1]:+6.3f}, {R_["M_Nm"][2]:+6.3f}) Nm, ściany utwierdzenia: '
              + ', '.join(f'{f["typ"]} D={f["D"]:.2f} A={f["A"]:.0f}' for f in ff[:6]) + (' ...' if len(ff) > 6 else ''))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(wynik, f, ensure_ascii=False, indent=1)
    print(f'\nZapisano {os.path.relpath(OUT, PKG)}')


if __name__ == '__main__':
    main()
