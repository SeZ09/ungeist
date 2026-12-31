# Engines

[Back to README](../README.md)

How engine codes work is explained in [Naming system](naming.md).

In three-digit model codes, `560` and `600` always mean the V12. Two-digit Rennsport codes simply follow their S engine, so `S56B` is a 5.6 V8.

## Families

| Family | Year | Design | Variants | Range | Used in |
|---|---|---|---|---|---|
| **G** | 1982 | Cast iron, SOHC, 2 valves per cylinder | I4, I6 | I4 1.8–2.3 · I6 2.0–2.7 | Base A and B |
| **H** | 1986 | DOHC, 4 valves per cylinder | I4, I5 turbo, I6 | I4 2.0–2.5 · I5 2.3 · I6 3.0–3.5 | S230A and Evos, S230CA Turbo, facelift A and B, B and F sixes, S350 models |
| **J** | 1994 | Modern DOHC turbo | I4 | 2.0 | 205A Turbo, successors |
| **P** | 1986 | Iron SOHC V8 | V8 | 3.8–5.0 | Pre-facelift F and K |
| **U** | 1990 | Alloy DOHC 32-valve V8 | V8 | 4.2–5.0 | Facelift F and K, 450B, S500B |
| **Y** | 1989 | F1-derived V12 | V12 | 5.6, stroked to 6.0 in 1990 | F flagship, K |
| **Z** | 1994 | V10 | V10 | 5.5 | S550CK, S555CK |
| **D / E** | — | Reserved | Diesel I4, I6 | — | Future |

### S engines (Ungeist Rennsport)

Hand-built Rennsport engines, developed from regular families and used only in two-digit S models.

| Engine | Based on | Used in |
|---|---|---|
| SH30R6 | H six | S30B, S30CK |
| SH25R4 | H four | S25CA |
| SH32R6 | H six | S32CA |
| SU56V8 | U V8 | S56B, S56CK |
| SY60V12 | Y V12 | S60CK, S60B GT |
| SY65V12 | Y V12 | S65F |
| SY70V12 | Y V12 | S70F |

### Bought in: Ferrandi

Two engines come from **Ferrandi**, a Fruinian exotic-car maker, and keep Ferrandi's own codes.

| Engine | Year | Type | Used in |
|---|---|---|---|
| **Tipo 358** | 1985 | 3.5 L 90° V8 | K Studie concept only |
| **Tipo 6212** | ~1992 | 6.2 L V12 | Five test cars (three F, two K), never sold |

## Geometry

In Automation each lore family is built as one family per layout. The four-cylinder family is a clone of the six with two cylinders removed, so both share every design choice. Some fours and sixes share an identical cylinder, the way BMW's B48 and B58 do.

### G family

Automation families: **G-I6** at 84.0 × 81.2 mm (cast iron, SOHC, 2 valves, standard valves) and **G-I4** cloned from it, then widened to 89 × 92 mm.

| Engine | Bore × stroke (mm) | Displacement | Note |
|---|---|---|---|
| G16R4 | 84 × 72 | 1,596 cc | 160A tax special |
| G18R4 | 84 × 81.2 | 1,800 cc | Same cylinder as G27R6 |
| G20R4 | 86 × 86 | 1,998 cc | Square |
| G23R4 | 89 × 92 | 2,289 cc | Long stroke |
| **G20R6** | **80 × 66.3** | **2,000 cc** | **The 200B engine** |
| G23R6 | 84 × 69 | 2,294 cc | 230B |
| G25R6 | 84 × 75 | 2,494 cc | 250A |
| G27R6 | 84 × 81.2 | 2,700 cc | Same cylinder as G18R4 |
| G28R6 | 86 × 81.2 | 2,830 cc | Sperber; its own Automation family |

### H family

| Engine | Bore × stroke (mm) | Displacement | Note |
|---|---|---|---|
| H16R4 Turbo | 80 × 80 | 1,608 cc | 1985 show concept, never produced |
| H20R4 | 86 × 86 | 1,998 cc | Same cylinder as H30R6 |
| H23R4 | 93 × 84 | 2,282 cc | S230A |
| H25R4 | 93 × 92 | 2,500 cc | S250A Evo, enlarged by stroke |
| H23R5 Turbo | 86 × 79 | 2,294 cc | S230CA Turbo |
| H30R6 | 86 × 86 | 2,997 cc | Same cylinder as H20R4 |
| H35R6 | 93 × 86 | 3,505 cc | S350 models, Sperber B3 and B4 |
| H15R4 | 93 × 55 | 1,494 cc | Ungeist Scharf Typ 1. Destroked Evo engine for 12,500 rpm: 22 m/s mean piston speed |

## Engine codes

Built engines show their final figures. The rest are targets until built.

From 1986 every engine runs with a catalytic converter on unleaded fuel; carried-over G engines become revision B (`G20R6-12N67-B`). Black Edition and Werk engines get their own codes, since power and redline change.

| Code | Engine | Used in | Status |
|---|---|---|---|
| **G20R6-12N67-A** | 2.0 I6, 124.4 hp @ 6,200, 160.8 Nm @ 4,100 | 200B | **Built** |
| G23R6-14N66-A | 2.3 I6, ~142 hp | 230B | Target (estimate in the BeamNG version) |
| G20R6-14N70-A | 2.0 I6, ~143 hp, 7,000 rpm | 200B Black Edition | Target (estimate in the BeamNG version) |
| G18R4-10N60-A | 1.8 I4, ~105 hp | 180A | Target |
| G20R4-11N60-A | 2.0 I4, ~115 hp | 200A | Target |
| G23R4-13N60-A | 2.3 I4, ~130 hp | 230A | Target |
| G25R6-15N63-A | 2.5 I6, ~150 hp | 250A | Target |
| G27R6-16N62-A | 2.7 I6, ~165 hp | 270B | Target |
| G20R6-12N67-B | 2.0 I6, ~120 hp | 203B | Target (estimate in the BeamNG version) |
| G23R6-13N66-B | 2.3 I6, ~138 hp | 233B, 230XB | Target (estimate in the BeamNG version) |
| G27R6-16N62-B | 2.7 I6, ~160 hp | 273B, 273TB | Target (estimate in the BeamNG version) |
| G27R6-20N65-B | 2.7 I6, ~200 hp | 273B Werk | Target (estimate in the BeamNG version) |
| H16R4-15T65-A | 1.6 I4 turbo, ~150 hp | 1985 concept | Target |
| H20R4-14N65-A | 2.0 I4 16v, ~140 hp | 205A | Target |
| H23R4-19N75-A | 2.3 I4 16v, ~195 hp | S230A | Target |
| H25R4-22N78-A | 2.5 I4 16v, ~220 hp | S250A Evo | Target |
| H25R4-24N80-B | 2.5 I4 16v, ~235 hp | S255A Evo II | Target |
| H23R5-22T65-A | 2.3 I5 turbo, ~220 hp | S230CA Turbo | Target |
| H30R6-22N68-A | 3.0 I6 24v, ~220 hp | 300B, 300F | Target |
| H35R6-30N72-A | 3.5 I6 24v, ~300 hp | S350B, S350STA, S350STB | Target |
| J20R4-17T60-A | 2.0 I4 turbo, ~170 hp | 205A Turbo | Target |
| P38V8-20N58-A | 3.8 V8, ~205 hp | 380F, 380CK | Target |
| P50V8-25N57-A | 5.0 V8, ~250 hp | 500F, 500CK | Target |
| U45V8-28N65-A | 4.5 V8 32v, ~280 hp | 450B | Target |
| U45V8-xxNxx-S1 | 4.5 V8, Sperber rework | Sperber B6 4.5 | Target |
| U50V8-33N65-A | 5.0 V8 32v, ~330 hp | S500B, 505F | Target |
| U45V8-38T60-A | 4.5 V8 twin-turbo, ~380 hp | 450B/F/CK Turbo | Target |
| U50V8-40K60-A | 5.0 V8 supercharged, ~400 hp | 505CK Kompressor | Target |
| H23R4-17K62-A | 2.3 I4 supercharged, ~170 hp | 233A Kompressor | Target |
| H30R6-25K65-A | 3.0 I6 supercharged, ~250 hp | 300B Kompressor | Target |
| J23R4-20T60-A | 2.3 I4 turbo, ~200 hp | 235A Turbo | Target |
| H30R6-27T62-A | 3.0 I6 turbo, ~270 hp | 305B Turbo | Target |
| Y56V12-38N65-A | 5.6 V12, ~380 hp | 560F | Target |
| Y60V12-41N62-A | 6.0 V12, ~410 hp | 600F | Target |
| Y60V12-45N65-A | 6.0 V12, ~450 hp | S600F | Target |
| Y35V12-70N140-A | 3.5 V12 F1 engine, ~700 hp | Formula 1 | Target |
| Z55V10-55N82-A | 5.5 V10, ~550 hp | S550CK | Target |
| Z55V10-60N85-B | 5.5 V10, ~600 hp | S555CK | Target |
| H15R4-19N125-HB | 1.5 I4, forged, ~190 hp, 12,500 rpm | Ungeist Scharf Typ 1 | Target |
| SH30R6-28N72-A | 3.0 I6 S, ~280 hp | S30B, S30CK | Target (estimate in the BeamNG version) |
| SH25R4-23N80-A | 2.5 I4 S, ~230 hp | S25CA | Target |
| SH32R6-32N73-A | 3.2 I6 S, ~320 hp (93 × 78.5 mm) | S32CA | Target |
| SU56V8-40N68-A | 5.6 V8 S, ~400 hp | S56B, S56CK | Target |
| SY60V12-45N68-A | 6.0 V12 S, ~450 hp | S60CK | Target |
| SY60V12-48N70-B | 6.0 V12 S, ~480 hp | S60B GT | Target |
| SY65V12-50N68-A | 6.5 V12 S, ~500 hp | S65F | Target |
| SY70V12-55N66-A | 7.0 V12 S, ~550 hp | S70F | Target |
