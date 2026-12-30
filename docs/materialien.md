# Materialien

Der **Schlüssel** in der ersten Spalte steht in den Schichten der Gebäudedatei ({doc}`gebaeudedatei`), zum Beispiel
`[vollziegel, 0.365]`. Dazu kommt `luft` für eine ruhende Luftschicht. Die Werte sind typische Bemessungswerte. Für Nachweise gelten
die Werte des verbauten Produkts. Die Quellen stehen in `homesweethome/data/materials.csv`; das Skript
`scripts/make_material_table.py` schreibt daraus diese Seite.

λ ist die Wärmeleitfähigkeit in W/(mK), ρ die Rohdichte in kg/m³, μ der Diffusionswiderstand. Bei Folien gilt
stattdessen ein fester s<sub>d</sub>-Wert, egal wie dick sie sind.

## Bahnen und Folien

| Schlüssel | Material | λ | ρ | μ |
|---|---|---|---|---|
| `pe_folie` | PE-Folie (Dampfsperre) | 0,4 | 980 | s<sub>d</sub> = 100 m |
| `dampfbremse_2` | Dampfbremse s<sub>d</sub> 2 m | 0,2 | 1000 | s<sub>d</sub> = 2 m |
| `dampfbremse_var` | Feuchtevariable Dampfbremse (Winterwert s<sub>d</sub> 5 m) | 0,2 | 1000 | s<sub>d</sub> = 5 m |
| `unterdeckbahn` | Diffusionsoffene Unterdeckbahn s<sub>d</sub> 0.02 m | 0,2 | 1000 | s<sub>d</sub> = 0,02 m |
| `bitumenbahn` | Bitumenbahn (V13) | 0,17 | 1100 | s<sub>d</sub> = 300 m |
| `epdm` | EPDM-Dachbahn | 0,25 | 1150 | 6000 |
| `pvc_bahn` | PVC-Dachbahn (1.5 mm) | 0,17 | 1200 | 20000 |
| `fpo_bahn` | FPO-Dachbahn (1.5 mm) | 0,2 | 1100 | 120000 |
| `alu_dampfsperre` | Bitumen-Dampfsperre mit Alu-Einlage (s<sub>d</sub> 1500 m) | 0,17 | 1100 | s<sub>d</sub> = 1500 m |

## Beläge und Deckungen

| Schlüssel | Material | λ | ρ | μ |
|---|---|---|---|---|
| `fliesen` | Fliesen / Keramik | 1,3 | 2300 | 200 |
| `parkett` | Parkett (Eiche) | 0,18 | 700 | 50 bis 200 |
| `laminat` | Laminat | 0,11 | 850 | 50 bis 1000 |
| `kork_belag` | Korkboden | 0,065 | 450 | 20 bis 40 |
| `linoleum` | Linoleum | 0,17 | 1200 | 800 bis 1000 |
| `pvc_belag` | PVC- / Vinylbelag | 0,17 | 1390 | 10000 |
| `gummi_belag` | Gummi- / Kautschukboden | 0,17 | 1200 | 10000 |
| `teppich` | Teppichboden | 0,06 | 200 | 5 |
| `dachziegel` | Dachziegel (Ton) | 1 | 2000 | 30 bis 40 |
| `betondachstein` | Betondachstein | 1,5 | 2100 | 60 bis 100 |
| `schiefer` | Schiefer | 2,2 | 2400 | 800 bis 1000 |
| `gruendach_substrat` | Gründach-Substrat (extensiv; erdfeucht) | 0,7 | 1300 | 5 bis 10 |

## Dämmstoffe

| Schlüssel | Material | λ | ρ | μ |
|---|---|---|---|---|
| `mineralwolle_032` | Glaswolle WLS 032 | 0,032 | 20 | 1 |
| `mineralwolle_035` | Mineralwolle WLS 035 | 0,035 | 30 | 1 |
| `mineralwolle_040` | Mineralwolle WLG 040 (Bestand 1970-2000) | 0,04 | 20 | 1 |
| `steinwolle_035` | Steinwolle-Putzträgerplatte (WDVS) WLS 035 | 0,035 | 100 | 1 |
| `steinwolle_040` | Steinwolle WLS 040 | 0,04 | 80 | 1 |
| `eps_032` | EPS WLS 032 (grau; Styropor) | 0,032 | 15 | 20 bis 100 |
| `eps_035` | EPS WLS 035 (Styropor) | 0,035 | 20 | 20 bis 100 |
| `eps_040` | EPS WLG 040 (Styropor; Bestand 1970-2000) | 0,04 | 15 | 20 bis 100 |
| `eps_t_045` | EPS-T Trittschalldämmung WLS 045 (Styropor) | 0,045 | 12 | 20 bis 30 |
| `xps_035` | XPS WLS 035 | 0,035 | 35 | 80 bis 250 |
| `pir_024` | PUR/PIR WLS 024 | 0,024 | 30 | 40 bis 200 |
| `pur_030` | PUR-Hartschaum WLG 030 (Bestand) | 0,03 | 30 | 40 bis 200 |
| `uf_schaum_040` | UF-Ortschaum (Kerndämmung; Bestand) WLG 040 | 0,04 | 10 | 1 bis 3 |
| `holzfaser_040` | Holzfaserdämmplatte WLS 040 (druckfest) | 0,04 | 160 | 3 bis 5 |
| `holzfaser_038` | Holzfaser flexibel WLS 038 | 0,038 | 50 | 1 bis 2 |
| `holzfaser_einblas_040` | Holzfaser (eingeblasen) WLS 040 | 0,04 | 45 | 1 bis 3 |
| `zellulose_040` | Zellulose (eingeblasen) WLS 040 | 0,04 | 50 | 1 bis 2 |
| `hanf_040` | Hanfdämmung WLS 040 | 0,04 | 40 | 1 bis 2 |
| `flachs_040` | Flachsdämmung WLS 040 | 0,04 | 35 | 1 bis 2 |
| `seegras_045` | Seegrasdämmung WLS 045 | 0,045 | 70 | 1 bis 2 |
| `kork_045` | Backkork WLS 045 | 0,045 | 110 | 5 bis 10 |
| `calciumsilikat` | Calciumsilikatplatte (Innendämmung) | 0,06 | 250 | 3 bis 6 |
| `schlackenwolle` | Schlackenwolle-Matte (alte Mineralwolle) | 0,045 | 80 | 1 |
| `torfoleum` | Torfoleum-Platte | 0,047 | 200 | 2 bis 5 |
| `mw_t_035` | Mineralwolle-Trittschalldämmplatte WLS 035 | 0,035 | 100 | 1 |
| `schaumglas_041` | Schaumglasplatte WLS 041 | 0,041 | 115 | dampfdicht |
| `holzfaser_udp` | Holzfaser-Unterdeckplatte WLS 048 | 0,048 | 260 | 3 bis 5 |
| `pf_022` | Phenolharz-Hartschaum (PF) WLS 022 | 0,022 | 35 | 35 |
| `mineraldaemmplatte` | Mineraldämmplatte (Innendämmung) WLS 045 | 0,045 | 115 | 3 |
| `perliteplatte_045` | Perlitedämmplatte (Innendämmung) WLS 045 | 0,045 | 97 | 5 bis 6 |
| `schafwolle_040` | Schafwolle WLS 040 | 0,04 | 25 | 1 bis 2 |
| `strohballen` | Strohballen (Halme quer zum Wärmestrom) | 0,052 | 100 | 2 |
| `vip_008` | Vakuumdämmpaneel (VIP; Bemessungswert 0.008) | 0,008 | 200 | dampfdicht |
| `aerogel_matte` | Aerogel-Dämmmatte WLS 016 | 0,016 | 150 | 5 |
| `mw_einblas_035` | Mineralwolle-Flocken wasserabweisend (Kerndämmung) WLS 035 | 0,035 | 60 | 1 |
| `eps_einblas_033` | EPS-Granulat (Kerndämmung) WLS 033 | 0,033 | 18 | 5 |

## Estrich und Beton

| Schlüssel | Material | λ | ρ | μ |
|---|---|---|---|---|
| `zementestrich` | Zementestrich | 1,4 | 2000 | 15 bis 35 |
| `anhydritestrich` | Calciumsulfatestrich | 1,2 | 2100 | 15 bis 35 |
| `beton` | Normalbeton (unbewehrt) | 2 | 2300 | 60 bis 100 |
| `stahlbeton` | Stahlbeton (2 % Bewehrung) | 2,5 | 2400 | 80 bis 130 |
| `leichtbeton` | Leichtbeton (ρ 1000) | 0,49 | 1000 | 70 bis 150 |
| `gussasphalt` | Gussasphaltestrich | 0,9 | 2300 | dampfdicht |

## Holz und Holzwerkstoffe

| Schlüssel | Material | λ | ρ | μ |
|---|---|---|---|---|
| `nadelholz` | Nadelholz (Fichte/Kiefer) | 0,13 | 500 | 20 bis 50 |
| `brettsperrholz` | Brettsperρlz (Fichte) | 0,12 | 480 | 20 bis 50 |
| `laubholz` | Laubholz (Eiche/Buche) | 0,18 | 700 | 50 bis 200 |
| `osb` | OSB-Platte | 0,13 | 650 | 30 bis 50 |
| `dhf` | Diffusionsoffene Holzfaserplatte (DHF) | 0,1 | 600 | 11 |
| `spanplatte` | Spanplatte | 0,14 | 600 | 15 bis 50 |
| `sperrholz` | Sperρlz | 0,13 | 500 | 70 bis 200 |

## Mauerwerk

| Schlüssel | Material | λ | ρ | μ |
|---|---|---|---|---|
| `vollziegel` | Vollziegel (ρ 1800) | 0,81 | 1800 | 5 bis 10 |
| `vollziegel_1600` | Vollziegel (ρ 1600) | 0,68 | 1600 | 5 bis 10 |
| `vollziegel_2000` | Vollziegel (ρ 2000) | 0,96 | 2000 | 5 bis 10 |
| `hlz_1200` | Hochlochziegel alt (ρ 1200) | 0,5 | 1200 | 5 bis 10 |
| `hlz_1400` | Hochlochziegel alt (ρ 1400) | 0,58 | 1400 | 5 bis 10 |
| `hlz_w_800` | Leichthochlochziegel (ρ 800; Bestand 1970-1995) | 0,33 | 800 | 5 bis 10 |
| `hlz_daemm_014` | Wärmedämmziegel (λ 0.14; Bestand ab 1995) | 0,14 | 700 | 5 bis 10 |
| `hlz_daemm_010` | Wärmedämmziegel (λ 0.10) | 0,1 | 700 | 5 bis 10 |
| `ks_1800` | Kalksandstein (ρ 1800) | 0,99 | 1800 | 15 bis 25 |
| `ks_1400` | Kalksandstein (ρ 1400) | 0,7 | 1400 | 5 bis 10 |
| `ks_2000` | Kalksandstein (ρ 2000) | 1,1 | 2000 | 15 bis 25 |
| `porenbeton_350` | Porenbeton (ρ 350) | 0,09 | 350 | 5 bis 10 |
| `porenbeton_400` | Porenbeton (ρ 400) | 0,1 | 400 | 5 bis 10 |
| `porenbeton_500` | Porenbeton (ρ 500) | 0,16 | 500 | 5 bis 10 |
| `porenbeton_alt_600` | Porenbeton-Blockstein alt (Gasbeton ρ 600) | 0,24 | 600 | 5 bis 10 |
| `bims_800` | Bimsstein (ρ 800) | 0,3 | 800 | 5 bis 10 |
| `naturstein` | Naturstein (Sandstein) | 2,3 | 2600 | 30 bis 40 |
| `kalkstein` | Kalkstein (halbhart) | 1,4 | 2000 | 40 bis 50 |
| `granit` | Granit | 2,8 | 2600 | 10000 |
| `tuffstein` | Tuffstein / poröse Lava | 0,55 | 1600 | 15 bis 20 |
| `hanfkalk` | Hanfkalkstein (ρ 320) | 0,075 | 320 | 3 |
| `lehmstein_1600` | Lehmstein / Massivlehm (ρ 1600) | 0,73 | 1600 | 5 bis 10 |
| `huettenstein` | Hüttenstein (Hochofenschlacke) | 0,68 | 1600 | 5 bis 10 |
| `klinker_2000` | Vormauerziegel / Klinker (ρ 2000) | 0,96 | 2000 | 50 bis 100 |
| `plz_007` | Planziegel perlitgefüllt (λ 0.07) | 0,07 | 650 | 5 bis 10 |
| `hbl_lb_800` | Leichtbeton-Hohlblock (ρ 800) | 0,41 | 800 | 5 bis 10 |
| `hbl_lb_1200` | Leichtbeton-Hohlblock (ρ 1200; Bestand 1950-1970) | 0,6 | 1200 | 5 bis 10 |

## Metalle und Glas

| Schlüssel | Material | λ | ρ | μ |
|---|---|---|---|---|
| `stahl` | Stahl | 50 | 7800 | dampfdicht |
| `edelstahl` | Edelstahl | 17 | 7900 | dampfdicht |
| `aluminium` | Aluminium | 160 | 2800 | dampfdicht |
| `blei` | Bleiblech | 35 | 11300 | dampfdicht |
| `glas` | Floatglas | 1 | 2500 | dampfdicht |
| `zink` | Titanzinkblech | 110 | 7200 | dampfdicht |
| `kupfer` | Kupferblech | 380 | 8900 | dampfdicht |

## Platten

| Schlüssel | Material | λ | ρ | μ |
|---|---|---|---|---|
| `gipskarton` | Gipskartonplatte | 0,25 | 900 | 4 bis 10 |
| `gipsfaser` | Gipsfaserplatte | 0,32 | 1150 | 13 |
| `zementbauplatte` | Zementbauplatte (Nassraum; Fassade) | 0,36 | 1230 | 40 bis 50 |
| `zementspanplatte` | Zementgebundene Spanplatte | 0,23 | 1200 | 30 bis 50 |
| `lehmbauplatte` | Lehmbauplatte | 0,35 | 1400 | 5 bis 10 |
| `holzwolle_hwl` | Holzwolle-Leichtbauplatte (Heraklith) | 0,09 | 400 | 2 bis 5 |
| `faserzement` | Faserzementplatte (Eternit; vor 1993 Asbestzement) | 0,3 | 1800 | 50 bis 100 |
| `schilfrohr` | Schilfrohrplatte / Putzträger | 0,09 | 250 | 1 bis 2 |

## Putz und Mörtel

| Schlüssel | Material | λ | ρ | μ |
|---|---|---|---|---|
| `kalkzementputz` | Kalkzementputz | 1 | 1800 | 15 bis 35 |
| `kalkputz` | Kalkputz | 1 | 1800 | 15 bis 35 |
| `gipsputz` | Gipsputz | 0,43 | 1200 | 4 bis 10 |
| `gipskalkputz` | Gipskalkputz | 0,7 | 1400 | 10 |
| `lehmputz` | Lehmputz | 0,8 | 1700 | 5 bis 10 |
| `dämmputz` | Wärmedämmputz | 0,07 | 250 | 5 bis 20 |
| `kunstharzputz` | Kunstharzputz (WDVS) | 0,7 | 1100 | 50 bis 200 |
| `leichtputz_700` | Leichtputz (ρ 700) | 0,25 | 700 | 15 bis 20 |
| `leichtputz_1000` | Leichtputz (ρ 1000) | 0,38 | 1000 | 15 bis 20 |
| `strohlehm_1200` | Strohlehm (ρ 1200; Lehmschlag; Gefach) | 0,47 | 1200 | 5 bis 10 |
| `leichtlehm_800` | Leichtlehm (ρ 800) | 0,25 | 800 | 5 bis 10 |
| `aerogel_putz` | Aerogel-Dämmputz | 0,028 | 220 | 5 |
| `silikatputz` | Silikatputz | 0,7 | 1800 | 25 bis 50 |

## Schüttungen

| Schlüssel | Material | λ | ρ | μ |
|---|---|---|---|---|
| `schlacke` | Steinkohlenschlacke-Schüttung (Fehlboden) | 0,19 | 800 | 2 bis 3 |
| `huettenbims` | Hochofenschaumschlacke / Hüttenbims-Schüttung | 0,22 | 750 | 2 bis 3 |
| `sand_schuettung` | Sandschüttung (trocken) | 0,62 | 1600 | 50 |
| `kies` | Kies, Sand-Kies-Gemisch (erdfeucht: Kiesbett, Dachkies) | 2 | 2000 | 50 |
| `ziegelsplitt` | Ziegelsplitt-Schüttung | 0,35 | 1200 | 5 bis 10 |
| `bimskies` | Bimskies-Schüttung | 0,18 | 700 | 2 bis 3 |
| `spreu` | Spreu / Dinkelspelzen-Schüttung | 0,06 | 110 | 1 bis 2 |
| `holzspaene` | Sägespäne / Hobelspäne | 0,08 | 150 | 1 bis 2 |
| `schaumglasschotter` | Schaumglasschotter (verdichtet; unter Bodenplatte) | 0,1 | 200 | 1 |
| `blaehton` | Blähton-Schüttung | 0,16 | 400 | 3 |
| `perlite` | Blähperlit-Schüttung | 0,06 | 100 | 3 |
