// Kompilacja: typst compile docs/propozycja.typ docs/propozycja.pdf
#set document(title: "Ramię z katedry w skali 27/32: propozycja", author: "IDS AGH, SO-101 Mecanum")
#set page(paper: "a4", margin: (x: 2.1cm, y: 2cm), numbering: "1 / 1",
  header: context if counter(page).get().first() > 1 { text(8.5pt, fill: luma(110))[Ramię z katedry w skali 27/32 #h(1fr) propozycja, 16.12.2026] })
#set text(font: "Libertinus Serif", size: 11pt, lang: "pl")
#set par(leading: 0.68em, spacing: 1em)
#set heading(numbering: "1.")
#let green = rgb("#2f7d1a")
#let amber = rgb("#9a5b00")
#show heading.where(level: 1): it => block(above: 1.5em, below: 0.8em, sticky: true, text(15pt, fill: green, it))
#show heading.where(level: 2): it => block(above: 1.2em, below: 0.6em, sticky: true, text(11.5pt, it))
#show link: it => text(fill: rgb("#1a5fb4"), it)
#show figure.caption: set text(9pt, fill: luma(80))
#show raw.where(block: true): it => block(fill: luma(245), inset: 9pt, radius: 4pt, width: 100%, text(8.8pt, it))
#set table(stroke: (x, y) => (bottom: 0.5pt + luma(205)), inset: (x: 6pt, y: 5pt), align: left + horizon,
  fill: (x, y) => if y == 0 { rgb("#e8f3e3") })
#show table.cell.where(y: 0): strong
#show table: set text(10pt)
#show table: set par(leading: 0.55em, justify: false)
#let box-note(color, title, body) = block(fill: color.lighten(88%), stroke: (left: 3pt + color), inset: 10pt, width: 100%, radius: (right: 4pt), breakable: false)[#text(fill: color, weight: "bold", title) \ #body]

#text(23pt, weight: "bold", fill: green)[Ramię z katedry w skali 27/32]
#v(-0.6em)
#text(12.5pt, fill: luma(80))[Propozycja dla projektu SO-101 Mecanum, IDS AGH, 16.12.2026]

#box-note(green, "W skrócie")[
  Proponujemy zbudować własną, zmniejszoną do 84% wersję 6-osiowego ramienia z katedry i postawić ją na bazie Mecanum.
  Waży ok. 2,1 kg zamiast 4,4 kg, mieści się nad korytkiem na elektronikę i powinna podnieść ok. 130 g razem z chwytakiem.
  *Nie wystarczy przeskalować plików STL*: zębatki i kilka gniazd trzeba przerysować, a silniki wymienić.
  Zanim wydrukujemy całość, trzeba sprawdzić na stole jeden napęd, czyli bark.
]

#figure(image("img/ramie_na_bazie.png", width: 100%), caption: [Ten sam model bazy z ramieniem 1:1 (z lewej) i 27/32 (w środku i z prawej). Baza jest uproszczona do brył.])

= Co mamy ustalić
#table(columns: (auto, 1fr, 1fr),
  table.header([Decyzja], [Możliwości], [Propozycja]),
  [Skąd ramię], [pożyczyć oryginał, zbudować kopię 1:1 albo zbudować wersję 27/32], [pożyczyć oryginał na stół do oprogramowania, a na bazę zbudować 27/32],
  [Co kupić najpierw], [wszystko naraz albo tylko napęd barku], [tylko bark: silnik z przekładnią, sterownik, pasek, koła],
  [Komputer], [stary Jetson Nano (mamy samo pudełko), nowszy Jetson, RPi 5 lub laptop], [na bazę RPi 5 lub laptop, trening i duże modele poza robotem],
  [LiDAR], [przód, pod ramieniem, tył], [przód, przed ramieniem],
)

= Co już wiemy
Stan według ustaleń zespołu na Discordzie, pomiarów i repozytoriów z 16.12.2026.

== Uwagi zespołu i odpowiedź tej propozycji
#table(columns: (1fr, 1.25fr),
  table.header([Uwaga zespołu], [Co z nią robi propozycja]),
  [Ramię waży ok. 4,5 kg i wyprostowane ma ok. 1 m, może być za duże na bazę.], [Masa spada do ok. 2,1 kg, wysokość do ok. 0,81 m, a zapas na przewrócenie rośnie (rozdział 4).],
  [Nie ma URDF-a, są tylko pliki CAD.], [URDF jest gotowy i zgodny z kinematyką firmware'u. Ma też wariant na bazie.],
  [Udźwig na pełnym wysięgu to 130–180 g.], [To wynik z lekkim wskaźnikiem. Z chwytakiem szacujemy ok. 100 g dla 1:1 i ok. 130 g dla 27/32.],
  [Elektronika jest na płytce stykowej, może trzeba zrobić PCB.], [PCB zostaje w planie, dla pięciu jednakowych sterowników będzie prostsza.],
  [Firmware nie przyjmuje ciągle kątów i nie zwraca stanu przegubów.], [Bez zmian, to osobne zadanie. Opis w rozdziale 7.],
  [Nie wiadomo, czy ramię pożyczymy, czy zrobimy sami.], [Decyzja jest nadal otwarta, patrz tabela wyżej.],
)

== Baza (pomiary zespołu)
#table(columns: (1fr, 1fr, 1fr, 1fr),
  table.header([Długość × szerokość × wysokość], [Osie kół i średnica koła], [Korytko na elektronikę], [LiDAR]),
  [58,5 × 26 × 17,5 cm], [35 cm, Ø 7,5 cm], [32 × 19,5 cm], [Ø 7 cm, wysokość 4 cm],
)
Nadal brakuje masy bazy, rozstawu kół lewo–prawo, napięcia baterii oraz typu serw i enkoderów. W komunikacji z ESP32 i Jetsonem obowiązuje logika 3,3 V.

== Ramię oryginalne
Źródłem jest praca magisterska A. Pasia (AGH 2026) i jej repozytorium. Osie 1–5 napędzają silniki krokowe w pętli otwartej, oś 6 i chwytak to serwa. Steruje NUCLEO-H755ZI-Q przez UART 115200, zasilanie 24 V.

= Dlaczego akurat 27/32
Wydruk można zmniejszyć dowolnie, ale silniki, łożyska, śruby i paski mają stałe rozmiary. Przy 27/32 (0,84375) trafiają w standardowe części:

#table(columns: (1.1fr, 0.9fr, 0.9fr, 1.6fr),
  table.header([Element], [Oryginał], [× 27/32], [Standardowa część]),
  [rozstaw śrub silnika], [31 mm], [26,16 mm], [NEMA 14, 26 mm],
  [korpus silnika], [42,3 mm], [35,7 mm], [NEMA 14, 35,2 mm],
  [łożysko], [608: 8×22×7], [6,75×18,6×5,9], [607: 7×19×6, gniazdo powiększone],
  [koła pasowe GT2], [128 / 64 zęby], [108 / 54], [liczby całkowite, skok paska zostaje 2 mm],
  [śruby konstrukcyjne], [M5 / M4 / M3], [otwory 4,7 / 3,9 / 3,0], [M4 / M3 / M2,5],
)
Śruby samych silników NEMA 14 to nadal M3, dlatego te otwory są w plikach STEP powiększone do 3,4 mm.

= Porównanie 1:1 i 27/32
#table(columns: (1.5fr, 1fr, 1fr),
  table.header([], [1:1], [27/32]),
  [masa ramienia], [4,4 kg], [ok. 2,1 kg],
  [zasięg od barku], [776 mm], [655 mm],
  [podstawa razem z silnikiem osi 1], [306 × 200 mm], [258 × 169 mm],
  [wysokość barku nad podłogą, na bazie], [367 mm], [338 mm],
  [moment od ciężaru ramienia w barku], [4,5 Nm], [2,2 Nm],
  [udźwig na pełnym wysięgu, z chwytakiem], [ok. 100 g], [ok. 130 g],
  [zapas na przewrócenie w bok, postój, 100 g], [1,4–1,8×], [1,9–2,6×],
)
#box-note(amber, "Na czym stoją te liczby")[
  *Udźwig* zakłada, że mniejsze ramię wykorzysta taką samą część momentu silników, jaką zmierzono w pracy: 27% w barku i 70% w łokciu.
  *Przewrócenie* zakłada bazę 3 kg i rozstaw kół 21 cm (dolna wartość liczona do wewnętrznej krawędzi koła). Przy ruszaniu i hamowaniu zapas będzie mniejszy.
  *Zasięg* podano według wymiarów z pracy. CAD ma przedramię dłuższe o 6 mm.
]

= Napędy, elektronika i zakupy
#table(columns: (auto, 1.25fr, 1.5fr, 1fr),
  table.header([Oś], [Oryginał], [Wersja 27/32], [Przełożenie]),
  [1], [NEMA 17, 0,4 Nm], [NEMA 14, 34 mm, 0,18 Nm], [108:16],
  [2, bark], [NEMA 23, 3 Nm], [NEMA 17, 0,44 Nm, z przekładnią 5,18:1], [5,18 × 108:20],
  [3, łokieć], [NEMA 17, 0,4 Nm], [NEMA 14, 34 mm, 0,18 Nm], [54:27 × 54:16],
  [4], [NEMA 17, 0,4 Nm], [NEMA 14, 34 mm, 0,18 Nm], [1:1],
  [5], [NEMA 17, 0,14 Nm], [NEMA 14, 26 mm, 0,14 Nm], [54:16],
  [6, chwytak], [2 × MG995], [2 × MG92B], [1:1],
)
Sam NEMA 17 bez przekładni barku nie utrzyma: wychodzi ok. 0,65 Nm użytecznego momentu, a potrzeba 2,2 Nm.

== Lista zakupów (bez cen, do uzupełnienia)
#table(columns: (1.9fr, auto, 2fr),
  table.header([Część], [Szt.], [Uwaga]),
  [NEMA 14, 34 mm, 0,18 Nm, 0,8 A], [3], [osie 1, 3 i 4],
  [NEMA 14, 26 mm, 0,14 Nm, 0,4 A], [1], [oś 5],
  [NEMA 17 z przekładnią planetarną 5,18:1, 1,68 A], [1], [oś 2, *kupić jako pierwszy do próby*],
  [sterownik TMC2209], [5], [zastępuje też duży DM556],
  [serwo MG92B], [2], [wersja zwykła, nie 360°],
  [NUCLEO-H755ZI-Q], [1], [jak w oryginale],
  [przetwornica 24 V → 5 V], [1], [logika i serwa],
  [krańcówki], [5], [oryginalny kod obsługuje tylko 3],
  [łożysko 607ZZ], [4], [],
  [paski GT2 i koła 16 oraz 20 zębów], [–], [długości po przerysowaniu zębatek],
  [filament], [ok. 1 kg], [masa wydruków z bilansu, bez prób],
  [bezpiecznik i E-STOP na 24 V], [1], [patrz rozdział 8],
)

= Układy współrzędnych (TF)
#figure(image("img/tf_ramie.png", width: 88%), caption: [Układy z URDF. Czerwona oś x, zielona y, niebieska z.])
#table(columns: (1.15fr, 1.15fr, 1.25fr, 1.3fr, 1.1fr),
  table.header([Rodzic], [Dziecko], [Przegub], [Przesunięcie (mm)], [Zakres]),
  [baza], [`arm_base_link`], [stały], [na bazie: 30, 0, 142,5], [–],
  [`arm_base_link`], [`arm_link1`], [`arm_joint1`, oś z], [0, 0, 158,0], [−90…45°],
  [`arm_link1`], [`arm_link2`], [`arm_joint2`, oś −y], [0, 0, 0], [10…135°],
  [`arm_link2`], [`arm_link3`], [`arm_joint3`, oś −y], [283,2, 0, 0], [−170…0°],
  [`arm_link3`], [`arm_link4`], [`arm_joint4`, oś x], [0, 59,3, 0], [−90…90°],
  [`arm_link4`], [`arm_link5`], [`arm_joint5`, oś −y], [197,9, 0, 0], [−90…90°],
  [`arm_link5`], [`arm_link6`], [`arm_joint6`, oś x], [60,8, 0, 0], [−90…90°],
  [`arm_link6`], [`arm_tcp`], [stały], [118,1, 0, 0], [–],
  [`base_link`], [`lidar_link`], [stały, przez `lidar_mount`], [192,5, 0, 188,5], [–],
)
Kąty przegubów są takie same jak w firmwarze, tylko w radianach. Dłoń jest przesunięta o ok. 6 cm w lewo od osi barku, w pracy tego wymiaru brakuje, jest tylko w kodzie.

= Firmware i LeRobot
Poniższe punkty wynikają z czytania `main.c`, nie z testów na sprzęcie. Dotyczą też oryginału.
#table(columns: (1.4fr, 1.6fr),
  table.header([Co jest teraz], [Co z tego wynika]),
  [`STOP` kończy tylko tryb demo], [nie przerywa trwającego ruchu],
  [bazują się tylko osie 1–3], [osie 4 i 5 trzeba ustawić ręcznie przed `HOME`],
  [`IK_DONE` przychodzi, gdy zwolni się bufor], [nie oznacza końca ruchu],
  [ruch `R` lub `M` nie aktualizuje pozycji dla kinematyki], [kolejne `G:` jedzie źle aż do ponownego `HOME`],
  [brak raportu kątów], [nie ma stanu do nagrywania demonstracji],
  [brak enkoderów], [zgubione kroki nie wychodzą na jaw],
  [cel z nadgarstkiem za osią ramienia przechodzi bez błędu], [ramię pojedzie w inne miejsce],
)
*Minimum pod LeRobot:* komenda z kątami wszystkich osi naraz, raport kątów kilkadziesiąt razy na sekundę i działający `STOP`. Firmware już liczy kroki, więc raport osi 1–5 jest prosty. Integracja idzie przez „Bring Your Own Hardware”, a pierwsza teleoperacja może być z telefonu.

Stałe dla wersji 27/32:
```c
float a2 = 283.2f, a3 = 192.9f, d1 = 158.0f, d6 = 178.9f;  // a3 = 197.9f wg CAD
float d2 = 59.5f;                                          // w compute_IK
float steps_per_deg[5] = {-60.0f*2, 248.64f*2, -60.0f*2, 8.8889f*2, 30.0f*2};
// oś 2: configTargetDelay ok. 70 zamiast 300, żeby zachować prędkość
```

== Symulacja
Zadanie symulacyjne zakłada scenę w MuJoCo z bazą na przegubach x, y i yaw, chwytanie przez mink i eksport do LeRobotDataset.
Katalog zawiera na to punkt startowy: model `mujoco_arm_on_base.urdf` z tymi przegubami oraz `sim.launch.py`.
Symulator publikuje tylko `/clock` i `/joint_states`, a launcher dokłada `/tf` i `/robot_description`. Scena, siłowniki, kamera i chwytanie należą do zespołu symulacji. Szczegóły są w `SIM.md`.

= LiDAR i bezpieczeństwo
#figure(image("img/lidar_widocznosc.png", width: 92%), caption: [Symulacja promieni w 120 pozach pracy ramienia. Przerywany okrąg to zasięg ramienia.])
#table(columns: (1.5fr, auto, auto, 1.8fr),
  table.header([Miejsce], [Średnio widać], [Przód ±60°], [Ocena]),
  [*z przodu*, skan 226 mm nad podłogą], [290°], [97%], [wybrane: widzi pole pracy, martwe pole z tyłu],
  [pod ramieniem, na słupkach], [337°], [90%], [bark wyżej o 52 mm, lepsze do samej jazdy],
  [z tyłu], [319°], [66%], [ramię zasłania pole pracy],
  [na ramieniu], [–], [–], [odpada, waży 190 g],
)
LiDAR pomoże ustawić bazę względem nóg stołu przed chwytem i zatrzymać ramię, gdy ktoś wejdzie w zasięg. *Nie zobaczy blatu ani obiektu*, bo skanuje jedną płaszczyznę. Do chwytania potrzebna jest kamera, najlepiej na nadgarstku.

#box-note(amber, "Bezpieczeństwo")[
  - Ramię nie ma hamulców. *Po odcięciu 24 V może opaść*, więc E-STOP wymaga podparcia albo pozycji spoczynkowej.
  - Przy pierwszym uruchomieniu jedna osoba podtrzymuje ramię, a druga trzyma rękę na wyłączniku 24 V.
  - Na bazie wiszą luźne przewody zasilania. Przed podłączeniem baterii trzeba je zabezpieczyć.
  - Obowiązują zasady projektu: sesje do 3 h, przerwa co 45 min, E-STOP pod ręką.
]

= Story i plan
#block(inset: (left: 10pt), stroke: (left: 2pt + green))[
  _Jako zespół mobilnego manipulatora chcemy mieć lżejsze ramię dopasowane do bazy Mecanum, żeby nagrywać demonstracje i porównywać polityki na jeżdżącym robocie, a nie tylko na stole._
]
#table(columns: (auto, 1.5fr, 2fr),
  table.header([Krok], [Zadanie], [Gotowe, gdy]),
  [0], [Zgoda autora i decyzja o ramieniu], [mamy zgodę na użycie i publikację plików oraz wybrany wariant],
  [1], [Pomiary], [znamy masę bazy, rozstaw kół, napięcie baterii i prawdziwą długość przedramienia],
  [2], [*Próba barku na stole*], [napęd przez 10 minut trzyma 3 Nm i nie gubi kroków],
  [3], [CAD], [zębatki 108 / 54 / 27 mają profil GT2, a gniazda serw i silnika barku pasują],
  [4], [Firmware], [działa `STOP`, komenda kątów i raport stanu],
  [5], [Wydruk i montaż], [ramię bazuje się i podnosi 100 g na pełnym wysięgu],
  [6], [Baza], [ramię, LiDAR i zasilanie na bazie, próba przewrócenia zaliczona],
)
Jeśli krok 2 się nie uda, zostaje ramię 1:1 na stole i nie tracimy czasu na wydruk. Kroki 1 i 4 przydadzą się w każdym wariancie. Symulacja może ruszyć od razu. Pełna lista poprawek do odhaczania jest w `STORY.md`.

== Czego jeszcze nie wiemy
- Jaki moment wytrzyma przekładnia 5,18:1 (karta katalogowa do sprawdzenia).
- Czy przedramię ma 228,6 mm (praca, firmware), czy 234,6 mm (CAD).
- Jaki jest znak osi 4 i 6 oraz dokładne położenie silników.
- Jak wygląda prawdziwa dłoń. Nie ma jej w złożeniu CAD, w modelu jest złożona z osobnych części.
- Czy LiDAR to seria A2/A3 i na jakiej wysokości skanuje.

= Źródła
- Praca i pliki ramienia: #link("https://github.com/pasadrian/6-axis-robot-arm")[github.com/pasadrian/6-axis-robot-arm]. *Repozytorium nie ma licencji.*
- Silniki: #link("https://www.omc-stepperonline.com/nema-14-bipolar-1-8deg-18ncm-25-5oz-in-0-8a-5-4v-35x35x34mm-4-wires-14hs13-0804s")[NEMA 14, 34 mm], #link("https://www.omc-stepperonline.com/hybrid-stepper-motor/nema-14-bipolar-18deg-14ncm-20ozin-04a-12v-35x35x26mm-4-wires-14hs10-0404s.html")[NEMA 14, 26 mm], #link("https://www.omc-stepperonline.com/nema-17-stepper-motor-bipolar-l-48mm-w-gear-ratio-5-1-planetary-gearbox-17hs19-1684s-pg5")[NEMA 17 z przekładnią]
- #link("https://botland.com.pl/en/servos/2976-servo-towerpro-mg-92b-micro.html")[Serwo MG92B], #link("https://kramp.com/shop-ro/en/p/deep-groove-ball-bearing-7x19x6mm-ina-fag--607ZZ")[łożysko 607ZZ], #link("https://www.slamtec.com/en/Lidar/A2Spec")[RPLIDAR A2]
- #link("https://huggingface.co/docs/lerobot/integrate_hardware")[LeRobot: Bring Your Own Hardware], #link("https://huggingface.co/docs/lerobot/phone_teleop")[teleoperacja z telefonu]

#text(9pt, fill: luma(90))[Dane części pochodzą z wyników wyszukiwania. Przed zakupem trzeba sprawdzić karty katalogowe.]
