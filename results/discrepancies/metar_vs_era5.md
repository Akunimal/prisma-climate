# METAR vs ERA5 Observational Discrepancy Report

Generated on 2026-12-07T11:02:33.709067Z for 2026-11-17 to 2026-12-01.

## 1. Executive Summary

- **Evaluated stations:** 112 stations across 7 active regions.
- **Total paired station-days:** 2,880.
- **Global mean bias (METAR − ERA5):** 0.001 °C.
- **Global mean MAE:** 1.164 °C.
- **Flagged stations (|bias| ≥ 3.0 °C or corr < 0.9):** 69.

## 2. Regional Breakdown

| Region | Stations | Flagged | Mean Bias (°C) | Mean MAE (°C) | Mean RMSE (°C) |
|---|---:|---:|---:|---:|---:|
| `africa` | 14 | 13 | 0.196 | 1.107 | 1.28 |
| `asia` | 18 | 12 | 0.237 | 1.177 | 1.375 |
| `europe` | 18 | 2 | -0.321 | 0.873 | 1.073 |
| `middle_east` | 12 | 9 | -0.495 | 1.242 | 1.448 |
| `north_america` | 18 | 8 | -0.047 | 1.251 | 1.494 |
| `oceania` | 15 | 11 | 0.248 | 1.283 | 1.517 |
| `south_america` | 17 | 14 | 0.114 | 1.251 | 1.507 |

## 3. Station Detail Table

| Region | Location | ICAO | Variable | Days | Bias (°C) | MAE (°C) | Corr | Flags |
|---|---|---|---|---:|---:|---:|---:|---|
| `africa` | Accra Kotoka International | `DGAA` | `t2m_max` | 13 | -0.44 | 0.52 | 0.736 | `corr < 0.9` |
| `africa` | Accra Kotoka International | `DGAA` | `t2m_min` | 13 | +1.32 | 1.32 | 0.343 | `corr < 0.9` |
| `africa` | Addis Ababa Bole International | `HAAB` | `t2m_max` | 6 | +0.40 | 0.67 | 0.887 | `corr < 0.9` |
| `africa` | Addis Ababa Bole International | `HAAB` | `t2m_min` | 6 | +1.68 | 1.68 | 0.651 | `corr < 0.9` |
| `africa` | Algiers Houari Boumediene | `DAAG` | `t2m_max` | 14 | +0.74 | 0.95 | 0.982 | ✓ OK |
| `africa` | Algiers Houari Boumediene | `DAAG` | `t2m_min` | 14 | -3.61 | 3.61 | 0.909 | `|bias| >= 3 C` |
| `africa` | Antananarivo Ivato International | `FMMI` | `t2m_max` | 14 | -0.63 | 0.84 | 0.777 | `corr < 0.9` |
| `africa` | Antananarivo Ivato International | `FMMI` | `t2m_min` | 14 | -0.44 | 0.63 | 0.921 | ✓ OK |
| `africa` | Cairo International | `HECA` | `t2m_max` | 13 | -0.38 | 0.56 | 0.969 | ✓ OK |
| `africa` | Cairo International | `HECA` | `t2m_min` | 13 | +0.54 | 0.75 | 0.871 | `corr < 0.9` |
| `africa` | Cape Town International | `FACT` | `t2m_max` | 14 | +0.39 | 1.19 | 0.861 | `corr < 0.9` |
| `africa` | Cape Town International | `FACT` | `t2m_min` | 14 | -0.05 | 1.06 | 0.288 | `corr < 0.9` |
| `africa` | Casablanca Mohammed V International | `GMMN` | `t2m_max` | 13 | +0.55 | 0.85 | 0.962 | ✓ OK |
| `africa` | Casablanca Mohammed V International | `GMMN` | `t2m_min` | 13 | -1.85 | 1.92 | 0.906 | ✓ OK |
| `africa` | Dar es Salaam Julius Nyerere | `HTDA` | `t2m_max` | 14 | +0.55 | 0.68 | 0.869 | `corr < 0.9` |
| `africa` | Dar es Salaam Julius Nyerere | `HTDA` | `t2m_min` | 14 | -0.48 | 0.61 | 0.736 | `corr < 0.9` |
| `africa` | Johannesburg O. R. Tambo | `FAOR` | `t2m_max` | 14 | -0.10 | 0.54 | 0.960 | ✓ OK |
| `africa` | Johannesburg O. R. Tambo | `FAOR` | `t2m_min` | 14 | +0.82 | 1.36 | 0.567 | `corr < 0.9` |
| `africa` | Lagos Murtala Muhammed | `DNMM` | `t2m_max` | 6 | +2.67 | 2.67 | 0.468 | `corr < 0.9` |
| `africa` | Lagos Murtala Muhammed | `DNMM` | `t2m_min` | 6 | -0.38 | 0.72 | 0.224 | `corr < 0.9` |
| `africa` | Mauritius Sir Seewoosagur Ramgoolam | `FIMP` | `t2m_max` | 14 | +1.53 | 1.53 | 0.592 | `corr < 0.9` |
| `africa` | Mauritius Sir Seewoosagur Ramgoolam | `FIMP` | `t2m_min` | 14 | -0.42 | 0.68 | 0.856 | `corr < 0.9` |
| `africa` | Nairobi Jomo Kenyatta International | `HKJK` | `t2m_max` | 11 | +0.83 | 0.99 | 0.859 | `corr < 0.9` |
| `africa` | Nairobi Jomo Kenyatta International | `HKJK` | `t2m_min` | 11 | -0.27 | 0.53 | 0.297 | `corr < 0.9` |
| `africa` | Niamey Diori Hamani International | `DRRN` | `t2m_max` | 14 | +0.52 | 0.54 | 0.847 | `corr < 0.9` |
| `africa` | Niamey Diori Hamani International | `DRRN` | `t2m_min` | 14 | +1.24 | 1.24 | 0.840 | `corr < 0.9` |
| `africa` | Tunis Carthage International | `DTTA` | `t2m_max` | 14 | +1.26 | 1.26 | 0.993 | ✓ OK |
| `africa` | Tunis Carthage International | `DTTA` | `t2m_min` | 14 | -0.46 | 1.10 | 0.810 | `corr < 0.9` |
| `asia` | Almaty International | `UAAA` | `t2m_max` | 14 | -0.13 | 1.44 | 0.927 | ✓ OK |
| `asia` | Almaty International | `UAAA` | `t2m_min` | 14 | -1.66 | 1.80 | 0.667 | `corr < 0.9` |
| `asia` | Bangkok Suvarnabhumi | `VTBS` | `t2m_max` | 14 | -0.24 | 0.64 | 0.850 | `corr < 0.9` |
| `asia` | Bangkok Suvarnabhumi | `VTBS` | `t2m_min` | 14 | +1.29 | 1.29 | 0.528 | `corr < 0.9` |
| `asia` | Beijing Capital International | `ZBAA` | `t2m_max` | 14 | +0.51 | 0.71 | 0.950 | ✓ OK |
| `asia` | Beijing Capital International | `ZBAA` | `t2m_min` | 14 | -0.74 | 0.86 | 0.925 | ✓ OK |
| `asia` | Delhi Indira Gandhi International | `VIDP` | `t2m_max` | 14 | -1.20 | 1.20 | 0.931 | ✓ OK |
| `asia` | Delhi Indira Gandhi International | `VIDP` | `t2m_min` | 14 | +1.38 | 1.38 | 0.729 | `corr < 0.9` |
| `asia` | Ho Chi Minh City Tan Son Nhat | `VVTS` | `t2m_max` | 14 | +2.26 | 2.26 | 0.756 | `corr < 0.9` |
| `asia` | Ho Chi Minh City Tan Son Nhat | `VVTS` | `t2m_min` | 14 | -0.11 | 0.71 | 0.324 | `corr < 0.9` |
| `asia` | Jakarta Soekarno-Hatta International | `WIII` | `t2m_max` | 14 | +1.69 | 1.69 | 0.885 | `corr < 0.9` |
| `asia` | Jakarta Soekarno-Hatta International | `WIII` | `t2m_min` | 14 | +0.17 | 0.47 | 0.528 | `corr < 0.9` |
| `asia` | Karachi Jinnah International | `OPKC` | `t2m_max` | 14 | -0.14 | 0.53 | 0.785 | `corr < 0.9` |
| `asia` | Karachi Jinnah International | `OPKC` | `t2m_min` | 14 | -1.66 | 1.66 | 0.895 | `corr < 0.9` |
| `asia` | Kuala Lumpur International | `WMKK` | `t2m_max` | 14 | +1.13 | 1.63 | 0.728 | `corr < 0.9` |
| `asia` | Kuala Lumpur International | `WMKK` | `t2m_min` | 14 | -0.71 | 0.80 | 0.587 | `corr < 0.9` |
| `asia` | Manila Ninoy Aquino International | `RPLL` | `t2m_max` | 14 | +0.99 | 1.08 | 0.915 | ✓ OK |
| `asia` | Manila Ninoy Aquino International | `RPLL` | `t2m_min` | 14 | -0.26 | 0.55 | 0.179 | `corr < 0.9` |
| `asia` | Moscow Sheremetyevo | `UUEE` | `t2m_max` | 14 | +0.37 | 0.43 | 0.993 | ✓ OK |
| `asia` | Moscow Sheremetyevo | `UUEE` | `t2m_min` | 14 | +0.26 | 0.45 | 0.987 | ✓ OK |
| `asia` | Mumbai Chhatrapati Shivaji Maharaj | `VABB` | `t2m_max` | 14 | +2.06 | 2.06 | 0.733 | `corr < 0.9` |
| `asia` | Mumbai Chhatrapati Shivaji Maharaj | `VABB` | `t2m_min` | 14 | +3.11 | 3.11 | 0.741 | `|bias| >= 3 C; corr < 0.9` |
| `asia` | Novosibirsk Tolmachevo | `UNNT` | `t2m_max` | 14 | -0.05 | 0.45 | 0.994 | ✓ OK |
| `asia` | Novosibirsk Tolmachevo | `UNNT` | `t2m_min` | 14 | -0.07 | 0.63 | 0.980 | ✓ OK |
| `asia` | Seoul Incheon International | `RKSI` | `t2m_max` | 14 | +0.57 | 0.77 | 0.965 | ✓ OK |
| `asia` | Seoul Incheon International | `RKSI` | `t2m_min` | 14 | +0.62 | 1.11 | 0.979 | ✓ OK |
| `asia` | Shanghai Pudong International | `ZSPD` | `t2m_max` | 14 | +1.69 | 1.69 | 0.962 | ✓ OK |
| `asia` | Shanghai Pudong International | `ZSPD` | `t2m_min` | 14 | -2.21 | 2.21 | 0.909 | ✓ OK |
| `asia` | Singapore Changi | `WSSS` | `t2m_max` | 14 | +0.54 | 0.96 | 0.676 | `corr < 0.9` |
| `asia` | Singapore Changi | `WSSS` | `t2m_min` | 14 | +0.09 | 0.53 | 0.317 | `corr < 0.9` |
| `asia` | Taipei Taoyuan International | `RCTP` | `t2m_max` | 14 | +0.74 | 0.94 | 0.951 | ✓ OK |
| `asia` | Taipei Taoyuan International | `RCTP` | `t2m_min` | 14 | -0.42 | 0.55 | 0.901 | ✓ OK |
| `asia` | Tokyo Haneda | `RJTT` | `t2m_max` | 14 | +0.95 | 1.06 | 0.945 | ✓ OK |
| `asia` | Tokyo Haneda | `RJTT` | `t2m_min` | 14 | -0.28 | 0.99 | 0.844 | `corr < 0.9` |
| `asia` | Yakutsk Airport | `UEEE` | `t2m_max` | 14 | -1.31 | 2.34 | 0.714 | `corr < 0.9` |
| `asia` | Yakutsk Airport | `UEEE` | `t2m_min` | 14 | -0.70 | 1.40 | 0.859 | `corr < 0.9` |
| `europe` | Amsterdam Schiphol | `EHAM` | `t2m_max` | 14 | +0.26 | 0.56 | 0.983 | ✓ OK |
| `europe` | Amsterdam Schiphol | `EHAM` | `t2m_min` | 14 | -1.31 | 1.34 | 0.969 | ✓ OK |
| `europe` | Athens Eleftherios Venizelos | `LGAV` | `t2m_max` | 14 | -0.03 | 0.44 | 0.993 | ✓ OK |
| `europe` | Athens Eleftherios Venizelos | `LGAV` | `t2m_min` | 14 | -1.31 | 1.49 | 0.951 | ✓ OK |
| `europe` | Bucharest Henri Coandă | `LROP` | `t2m_max` | 14 | +0.15 | 0.55 | 0.996 | ✓ OK |
| `europe` | Bucharest Henri Coandă | `LROP` | `t2m_min` | 14 | -0.48 | 0.82 | 0.984 | ✓ OK |
| `europe` | Frankfurt am Main | `EDDF` | `t2m_max` | 14 | +0.52 | 0.59 | 0.994 | ✓ OK |
| `europe` | Frankfurt am Main | `EDDF` | `t2m_min` | 14 | -0.38 | 0.64 | 0.988 | ✓ OK |
| `europe` | Helsinki-Vantaa | `EFHK` | `t2m_max` | 14 | -0.08 | 0.41 | 0.987 | ✓ OK |
| `europe` | Helsinki-Vantaa | `EFHK` | `t2m_min` | 14 | -0.59 | 0.68 | 0.976 | ✓ OK |
| `europe` | Keflavík International | `BIKF` | `t2m_max` | 13 | +0.05 | 0.64 | 0.962 | ✓ OK |
| `europe` | Keflavík International | `BIKF` | `t2m_min` | 13 | -1.49 | 1.49 | 0.986 | ✓ OK |
| `europe` | Lisbon Humberto Delgado | `LPPT` | `t2m_max` | 13 | +0.77 | 0.92 | 0.900 | `corr < 0.9` |
| `europe` | Lisbon Humberto Delgado | `LPPT` | `t2m_min` | 13 | -1.71 | 1.75 | 0.905 | ✓ OK |
| `europe` | London Heathrow | `EGLL` | `t2m_max` | 13 | +0.84 | 0.92 | 0.981 | ✓ OK |
| `europe` | London Heathrow | `EGLL` | `t2m_min` | 13 | +0.10 | 0.55 | 0.953 | ✓ OK |
| `europe` | Madrid Barajas | `LEMD` | `t2m_max` | 14 | -0.34 | 0.71 | 0.942 | ✓ OK |
| `europe` | Madrid Barajas | `LEMD` | `t2m_min` | 14 | -1.38 | 1.38 | 0.960 | ✓ OK |
| `europe` | Oslo Gardermoen | `ENGM` | `t2m_max` | 14 | -0.14 | 0.50 | 0.993 | ✓ OK |
| `europe` | Oslo Gardermoen | `ENGM` | `t2m_min` | 14 | -1.04 | 1.21 | 0.971 | ✓ OK |
| `europe` | Paris Charles de Gaulle | `LFPG` | `t2m_max` | 14 | +0.11 | 0.31 | 0.997 | ✓ OK |
| `europe` | Paris Charles de Gaulle | `LFPG` | `t2m_min` | 14 | +0.50 | 0.67 | 0.983 | ✓ OK |
| `europe` | Prague Václav Havel | `LKPR` | `t2m_max` | 14 | -0.37 | 0.63 | 0.988 | ✓ OK |
| `europe` | Prague Václav Havel | `LKPR` | `t2m_min` | 14 | -0.31 | 0.46 | 0.995 | ✓ OK |
| `europe` | Rome Leonardo da Vinci | `LIRF` | `t2m_max` | 14 | +0.43 | 0.51 | 0.988 | ✓ OK |
| `europe` | Rome Leonardo da Vinci | `LIRF` | `t2m_min` | 14 | -1.59 | 1.75 | 0.955 | ✓ OK |
| `europe` | Stockholm Arlanda | `ESSA` | `t2m_max` | 14 | -0.92 | 0.96 | 0.945 | ✓ OK |
| `europe` | Stockholm Arlanda | `ESSA` | `t2m_min` | 14 | -1.31 | 1.43 | 0.970 | ✓ OK |
| `europe` | Tromsø Langnes | `ENTC` | `t2m_max` | 14 | +0.32 | 1.16 | 0.587 | `corr < 0.9` |
| `europe` | Tromsø Langnes | `ENTC` | `t2m_min` | 14 | +0.36 | 1.36 | 0.793 | `corr < 0.9` |
| `europe` | Vienna International | `LOWW` | `t2m_max` | 14 | +0.02 | 0.79 | 0.983 | ✓ OK |
| `europe` | Vienna International | `LOWW` | `t2m_min` | 14 | -0.14 | 0.56 | 0.992 | ✓ OK |
| `europe` | Warsaw Chopin | `EPWA` | `t2m_max` | 14 | +0.79 | 0.88 | 0.989 | ✓ OK |
| `europe` | Warsaw Chopin | `EPWA` | `t2m_min` | 14 | -0.39 | 0.56 | 0.995 | ✓ OK |
| `europe` | Zurich Airport | `LSZH` | `t2m_max` | 14 | -0.36 | 0.61 | 0.986 | ✓ OK |
| `europe` | Zurich Airport | `LSZH` | `t2m_min` | 14 | -1.12 | 1.19 | 0.961 | ✓ OK |
| `middle_east` | Amman Queen Alia International | `OJAI` | `t2m_max` | 7 | +0.99 | 1.04 | 0.962 | ✓ OK |
| `middle_east` | Amman Queen Alia International | `OJAI` | `t2m_min` | 7 | -1.84 | 1.84 | 0.878 | `corr < 0.9` |
| `middle_east` | Baghdad International | `ORBI` | `t2m_max` | 7 | -1.94 | 1.94 | 0.924 | ✓ OK |
| `middle_east` | Baghdad International | `ORBI` | `t2m_min` | 7 | -1.66 | 1.66 | 0.963 | ✓ OK |
| `middle_east` | Bahrain International | `OBBI` | `t2m_max` | 9 | +2.36 | 2.36 | 0.536 | `corr < 0.9` |
| `middle_east` | Bahrain International | `OBBI` | `t2m_min` | 9 | -0.69 | 0.93 | 0.177 | `corr < 0.9` |
| `middle_east` | Basra International | `ORMM` | `t2m_max` | 7 | -0.84 | 0.96 | 0.960 | ✓ OK |
| `middle_east` | Basra International | `ORMM` | `t2m_min` | 7 | -2.63 | 2.63 | 0.964 | ✓ OK |
| `middle_east` | Damascus International | `OSDI` | `t2m_max` | 9 | -0.54 | 0.94 | 0.938 | ✓ OK |
| `middle_east` | Damascus International | `OSDI` | `t2m_min` | 9 | -2.89 | 3.38 | 0.425 | `corr < 0.9` |
| `middle_east` | Doha Hamad International | `OTHH` | `t2m_max` | 9 | -0.17 | 0.86 | 0.315 | `corr < 0.9` |
| `middle_east` | Doha Hamad International | `OTHH` | `t2m_min` | 9 | +0.44 | 0.91 | -0.084 | `corr < 0.9` |
| `middle_east` | Dubai International | `OMDB` | `t2m_max` | 9 | -0.12 | 0.41 | 0.893 | `corr < 0.9` |
| `middle_east` | Dubai International | `OMDB` | `t2m_min` | 9 | +1.58 | 1.58 | 0.656 | `corr < 0.9` |
| `middle_east` | Erbil International | `ORER` | `t2m_max` | 7 | +0.31 | 0.54 | 0.968 | ✓ OK |
| `middle_east` | Erbil International | `ORER` | `t2m_min` | 7 | -0.96 | 1.27 | 0.960 | ✓ OK |
| `middle_east` | Jeddah King Abdulaziz International | `OEJN` | `t2m_max` | 9 | +0.19 | 0.59 | 0.332 | `corr < 0.9` |
| `middle_east` | Jeddah King Abdulaziz International | `OEJN` | `t2m_min` | 9 | +0.36 | 0.44 | 0.962 | ✓ OK |
| `middle_east` | Muscat International | `OOMS` | `t2m_max` | 9 | -1.29 | 1.29 | 0.444 | `corr < 0.9` |
| `middle_east` | Muscat International | `OOMS` | `t2m_min` | 9 | -1.16 | 1.18 | 0.883 | `corr < 0.9` |
| `middle_east` | Riyadh King Khalid International | `OERK` | `t2m_max` | 9 | -0.24 | 0.38 | 0.942 | ✓ OK |
| `middle_east` | Riyadh King Khalid International | `OERK` | `t2m_min` | 9 | -0.19 | 0.90 | 0.883 | `corr < 0.9` |
| `middle_east` | Tel Aviv Ben Gurion | `LLBG` | `t2m_max` | 9 | -0.60 | 0.60 | 0.979 | ✓ OK |
| `middle_east` | Tel Aviv Ben Gurion | `LLBG` | `t2m_min` | 9 | -0.33 | 1.18 | 0.370 | `corr < 0.9` |
| `north_america` | Anchorage Ted Stevens | `PANC` | `t2m_max` | 13 | -2.39 | 2.55 | 0.881 | `corr < 0.9` |
| `north_america` | Anchorage Ted Stevens | `PANC` | `t2m_min` | 13 | -3.02 | 3.02 | 0.877 | `|bias| >= 3 C; corr < 0.9` |
| `north_america` | Calgary International | `CYYC` | `t2m_max` | 13 | +1.26 | 1.49 | 0.949 | ✓ OK |
| `north_america` | Calgary International | `CYYC` | `t2m_min` | 13 | +2.42 | 2.65 | 0.888 | `corr < 0.9` |
| `north_america` | Cancún International | `MMUN` | `t2m_max` | 13 | +1.02 | 1.02 | 0.922 | ✓ OK |
| `north_america` | Cancún International | `MMUN` | `t2m_min` | 13 | -1.21 | 1.55 | 0.877 | `corr < 0.9` |
| `north_america` | Chicago O'Hare International | `KORD` | `t2m_max` | 13 | +0.28 | 0.39 | 0.998 | ✓ OK |
| `north_america` | Chicago O'Hare International | `KORD` | `t2m_min` | 13 | +0.66 | 0.97 | 0.975 | ✓ OK |
| `north_america` | Denver International | `KDEN` | `t2m_max` | 13 | -0.78 | 0.89 | 0.982 | ✓ OK |
| `north_america` | Denver International | `KDEN` | `t2m_min` | 13 | -0.75 | 1.31 | 0.950 | ✓ OK |
| `north_america` | Guadalajara International | `MMGL` | `t2m_max` | 13 | -1.05 | 1.05 | 0.989 | ✓ OK |
| `north_america` | Guadalajara International | `MMGL` | `t2m_min` | 13 | -3.19 | 3.19 | 0.892 | `|bias| >= 3 C; corr < 0.9` |
| `north_america` | Halifax Stanfield International | `CYHZ` | `t2m_max` | 13 | -0.30 | 0.65 | 0.978 | ✓ OK |
| `north_america` | Halifax Stanfield International | `CYHZ` | `t2m_min` | 13 | +1.32 | 1.43 | 0.946 | ✓ OK |
| `north_america` | Houston George Bush Intercontinental | `KIAH` | `t2m_max` | 13 | +1.01 | 1.01 | 0.989 | ✓ OK |
| `north_america` | Houston George Bush Intercontinental | `KIAH` | `t2m_min` | 13 | +0.05 | 0.61 | 0.988 | ✓ OK |
| `north_america` | Los Angeles International | `KLAX` | `t2m_max` | 13 | +0.28 | 0.44 | 0.990 | ✓ OK |
| `north_america` | Los Angeles International | `KLAX` | `t2m_min` | 13 | +0.01 | 0.43 | 0.965 | ✓ OK |
| `north_america` | Mexico City Benito Juárez | `MMMX` | `t2m_max` | 13 | -0.20 | 0.89 | 0.962 | ✓ OK |
| `north_america` | Mexico City Benito Juárez | `MMMX` | `t2m_min` | 13 | -0.34 | 1.01 | 0.756 | `corr < 0.9` |
| `north_america` | Miami International | `KMIA` | `t2m_max` | 13 | +0.59 | 0.82 | 0.947 | ✓ OK |
| `north_america` | Miami International | `KMIA` | `t2m_min` | 13 | -0.91 | 0.94 | 0.958 | ✓ OK |
| `north_america` | Monterrey International | `MMMY` | `t2m_max` | 13 | -0.86 | 1.08 | 0.943 | ✓ OK |
| `north_america` | Monterrey International | `MMMY` | `t2m_min` | 13 | -0.74 | 1.43 | 0.932 | ✓ OK |
| `north_america` | New York JFK International | `KJFK` | `t2m_max` | 13 | +0.99 | 1.07 | 0.975 | ✓ OK |
| `north_america` | New York JFK International | `KJFK` | `t2m_min` | 13 | +0.37 | 0.57 | 0.968 | ✓ OK |
| `north_america` | Phoenix Sky Harbor | `KPHX` | `t2m_max` | 13 | +0.94 | 0.95 | 0.960 | ✓ OK |
| `north_america` | Phoenix Sky Harbor | `KPHX` | `t2m_min` | 13 | +2.42 | 2.42 | 0.708 | `corr < 0.9` |
| `north_america` | Seattle-Tacoma International | `KSEA` | `t2m_max` | 13 | +0.65 | 1.28 | 0.886 | `corr < 0.9` |
| `north_america` | Seattle-Tacoma International | `KSEA` | `t2m_min` | 13 | -0.28 | 0.79 | 0.954 | ✓ OK |
| `north_america` | Toronto Pearson International | `CYYZ` | `t2m_max` | 13 | +0.62 | 0.96 | 0.978 | ✓ OK |
| `north_america` | Toronto Pearson International | `CYYZ` | `t2m_min` | 13 | +1.27 | 1.53 | 0.912 | ✓ OK |
| `north_america` | Vancouver International | `CYVR` | `t2m_max` | 13 | -0.39 | 0.92 | 0.815 | `corr < 0.9` |
| `north_america` | Vancouver International | `CYVR` | `t2m_min` | 13 | -1.05 | 1.19 | 0.953 | ✓ OK |
| `north_america` | Yellowknife Airport | `CYZF` | `t2m_max` | 13 | +0.28 | 1.11 | 0.947 | ✓ OK |
| `north_america` | Yellowknife Airport | `CYZF` | `t2m_min` | 13 | -0.71 | 1.42 | 0.943 | ✓ OK |
| `oceania` | Adelaide Airport | `YPAD` | `t2m_max` | 14 | +2.71 | 2.71 | 0.967 | ✓ OK |
| `oceania` | Adelaide Airport | `YPAD` | `t2m_min` | 14 | -1.69 | 2.24 | 0.826 | `corr < 0.9` |
| `oceania` | Alice Springs Airport | `YBAS` | `t2m_max` | 14 | -0.74 | 0.83 | 0.978 | ✓ OK |
| `oceania` | Alice Springs Airport | `YBAS` | `t2m_min` | 14 | -1.54 | 1.71 | 0.934 | ✓ OK |
| `oceania` | Auckland Airport | `NZAA` | `t2m_max` | 14 | +0.59 | 0.81 | 0.891 | `corr < 0.9` |
| `oceania` | Auckland Airport | `NZAA` | `t2m_min` | 14 | -0.62 | 1.01 | 0.612 | `corr < 0.9` |
| `oceania` | Brisbane Airport | `YBBN` | `t2m_max` | 14 | -0.13 | 0.47 | 0.957 | ✓ OK |
| `oceania` | Brisbane Airport | `YBBN` | `t2m_min` | 14 | +0.81 | 1.18 | 0.471 | `corr < 0.9` |
| `oceania` | Cairns Airport | `YBCS` | `t2m_max` | 14 | +2.01 | 2.01 | -0.038 | `corr < 0.9` |
| `oceania` | Cairns Airport | `YBCS` | `t2m_min` | 14 | -0.97 | 1.01 | 0.545 | `corr < 0.9` |
| `oceania` | Christchurch International | `NZCH` | `t2m_max` | 14 | +0.14 | 1.26 | 0.950 | ✓ OK |
| `oceania` | Christchurch International | `NZCH` | `t2m_min` | 14 | -0.71 | 1.71 | 0.558 | `corr < 0.9` |
| `oceania` | Darwin International | `YPDN` | `t2m_max` | 14 | -0.08 | 0.74 | 0.758 | `corr < 0.9` |
| `oceania` | Darwin International | `YPDN` | `t2m_min` | 14 | +0.84 | 1.29 | 0.617 | `corr < 0.9` |
| `oceania` | Hobart Airport | `YMHB` | `t2m_max` | 14 | -1.00 | 1.76 | 0.871 | `corr < 0.9` |
| `oceania` | Hobart Airport | `YMHB` | `t2m_min` | 14 | -0.04 | 0.74 | 0.971 | ✓ OK |
| `oceania` | Honolulu Daniel K. Inouye International | `PHNL` | `t2m_max` | 14 | +0.86 | 0.86 | 0.950 | ✓ OK |
| `oceania` | Honolulu Daniel K. Inouye International | `PHNL` | `t2m_min` | 14 | -0.93 | 1.06 | 0.902 | ✓ OK |
| `oceania` | Melbourne Tullamarine | `YMML` | `t2m_max` | 14 | +0.71 | 0.94 | 0.976 | ✓ OK |
| `oceania` | Melbourne Tullamarine | `YMML` | `t2m_min` | 14 | +0.44 | 0.87 | 0.970 | ✓ OK |
| `oceania` | Nadi International | `NFFN` | `t2m_max` | 14 | +0.20 | 0.69 | 0.512 | `corr < 0.9` |
| `oceania` | Nadi International | `NFFN` | `t2m_min` | 14 | -0.37 | 0.67 | 0.695 | `corr < 0.9` |
| `oceania` | Perth Airport | `YPPH` | `t2m_max` | 14 | +0.68 | 0.86 | 0.985 | ✓ OK |
| `oceania` | Perth Airport | `YPPH` | `t2m_min` | 14 | -0.76 | 1.36 | 0.934 | ✓ OK |
| `oceania` | Sydney Kingsford Smith | `YSSY` | `t2m_max` | 14 | +0.16 | 0.75 | 0.949 | ✓ OK |
| `oceania` | Sydney Kingsford Smith | `YSSY` | `t2m_min` | 14 | +0.49 | 1.01 | 0.852 | `corr < 0.9` |
| `oceania` | Tahiti Faa'a International | `NTAA` | `t2m_max` | 14 | +4.66 | 4.66 | 0.670 | `|bias| >= 3 C; corr < 0.9` |
| `oceania` | Tahiti Faa'a International | `NTAA` | `t2m_min` | 14 | -0.12 | 0.85 | 0.856 | `corr < 0.9` |
| `oceania` | Wellington International | `NZWN` | `t2m_max` | 14 | +1.66 | 1.75 | 0.820 | `corr < 0.9` |
| `oceania` | Wellington International | `NZWN` | `t2m_min` | 14 | +0.17 | 0.69 | 0.890 | `corr < 0.9` |
| `south_america` | Asunción Silvio Pettirossi | `SGAS` | `t2m_max` | 13 | +1.05 | 1.11 | 0.940 | ✓ OK |
| `south_america` | Asunción Silvio Pettirossi | `SGAS` | `t2m_min` | 13 | +0.35 | 0.87 | 0.732 | `corr < 0.9` |
| `south_america` | Bariloche Aeropuerto | `SAZS` | `t2m_max` | 13 | +0.18 | 0.59 | 0.993 | ✓ OK |
| `south_america` | Bariloche Aeropuerto | `SAZS` | `t2m_min` | 13 | -0.57 | 1.49 | 0.132 | `corr < 0.9` |
| `south_america` | Bogotá El Dorado | `SKBO` | `t2m_max` | 13 | +2.05 | 2.05 | 0.760 | `corr < 0.9` |
| `south_america` | Bogotá El Dorado | `SKBO` | `t2m_min` | 13 | -2.99 | 2.99 | 0.713 | `corr < 0.9` |
| `south_america` | Brasília Pres. Juscelino Kubitschek | `SBBR` | `t2m_max` | 13 | +1.08 | 1.24 | 0.874 | `corr < 0.9` |
| `south_america` | Brasília Pres. Juscelino Kubitschek | `SBBR` | `t2m_min` | 13 | +0.55 | 0.63 | 0.698 | `corr < 0.9` |
| `south_america` | Buenos Aires Aeroparque | `SABE` | `t2m_max` | 13 | +1.42 | 1.60 | 0.882 | `corr < 0.9` |
| `south_america` | Buenos Aires Aeroparque | `SABE` | `t2m_min` | 13 | +1.44 | 1.49 | 0.963 | ✓ OK |
| `south_america` | Cusco Alejandro Velasco Astete | `SPZO` | `t2m_max` | 13 | +0.42 | 0.75 | 0.884 | `corr < 0.9` |
| `south_america` | Cusco Alejandro Velasco Astete | `SPZO` | `t2m_min` | 13 | -2.75 | 2.75 | 0.603 | `corr < 0.9` |
| `south_america` | Córdoba Aeropuerto | `SACO` | `t2m_max` | 13 | +0.28 | 0.80 | 0.936 | ✓ OK |
| `south_america` | Córdoba Aeropuerto | `SACO` | `t2m_min` | 13 | -1.68 | 1.68 | 0.915 | ✓ OK |
| `south_america` | La Paz El Alto | `SLLP` | `t2m_max` | 13 | +0.21 | 1.28 | 0.718 | `corr < 0.9` |
| `south_america` | La Paz El Alto | `SLLP` | `t2m_min` | 13 | -0.48 | 1.00 | 0.414 | `corr < 0.9` |
| `south_america` | Lima Jorge Chávez | `SPJC` | `t2m_max` | 13 | -1.24 | 1.25 | 0.388 | `corr < 0.9` |
| `south_america` | Lima Jorge Chávez | `SPJC` | `t2m_min` | 13 | +0.20 | 0.32 | 0.555 | `corr < 0.9` |
| `south_america` | Manaus Eduardo Gomes | `SBEG` | `t2m_max` | 13 | -0.18 | 0.80 | 0.958 | ✓ OK |
| `south_america` | Manaus Eduardo Gomes | `SBEG` | `t2m_min` | 13 | -0.17 | 0.41 | 0.815 | `corr < 0.9` |
| `south_america` | Montevideo Carrasco | `SUMU` | `t2m_max` | 13 | +0.25 | 0.45 | 0.990 | ✓ OK |
| `south_america` | Montevideo Carrasco | `SUMU` | `t2m_min` | 13 | -0.46 | 1.35 | 0.746 | `corr < 0.9` |
| `south_america` | Punta Arenas Carlos Ibáñez | `SCCI` | `t2m_max` | 13 | +0.71 | 1.23 | 0.854 | `corr < 0.9` |
| `south_america` | Punta Arenas Carlos Ibáñez | `SCCI` | `t2m_min` | 13 | -0.92 | 1.01 | 0.885 | `corr < 0.9` |
| `south_america` | Quito Mariscal Sucre | `SEQM` | `t2m_max` | 13 | +4.75 | 4.75 | 0.285 | `|bias| >= 3 C; corr < 0.9` |
| `south_america` | Quito Mariscal Sucre | `SEQM` | `t2m_min` | 13 | -1.72 | 2.58 | 0.355 | `corr < 0.9` |
| `south_america` | Rio de Janeiro Galeão | `SBGL` | `t2m_max` | 13 | +0.16 | 0.78 | 0.971 | ✓ OK |
| `south_america` | Rio de Janeiro Galeão | `SBGL` | `t2m_min` | 13 | +0.12 | 0.58 | 0.953 | ✓ OK |
| `south_america` | Santa Cruz Viru Viru | `SLVR` | `t2m_max` | 13 | +0.33 | 0.90 | 0.882 | `corr < 0.9` |
| `south_america` | Santa Cruz Viru Viru | `SLVR` | `t2m_min` | 13 | -0.33 | 0.64 | 0.947 | ✓ OK |
| `south_america` | Santiago Pudahuel | `SCEL` | `t2m_max` | 13 | +0.28 | 0.52 | 0.973 | ✓ OK |
| `south_america` | Santiago Pudahuel | `SCEL` | `t2m_min` | 13 | +0.69 | 1.17 | 0.668 | `corr < 0.9` |
| `south_america` | São Paulo Congonhas | `SBSP` | `t2m_max` | 13 | +0.29 | 0.85 | 0.980 | ✓ OK |
| `south_america` | São Paulo Congonhas | `SBSP` | `t2m_min` | 13 | +0.57 | 0.61 | 0.943 | ✓ OK |

## 4. Methodological & Physical Commentary

- **Observation protocol:** METAR observations are reported hourly/half-hourly at aerodromes. Daily aggregation extracts local calendar maximum and minimum temperatures.
- **Reanalysis grid baseline:** ERA5 provides 0.25° grid estimates representing area-mean surface values rather than airport microclimate points.
- **Known discrepancy factors:**
  1. **Airport heat island / runway thermal absorption:** Aerodromes frequently exhibit positive daytime temperature offsets relative to regional grid averages.
  2. **Topographic complexity:** Sub-grid elevation differences between aerodrome runways and smoothed ERA5 orography produce hydrostatic temperature offsets.
  3. **Coastal marine layers:** Coastal airports often measure sharp sea breeze fronts attenuated in reanalysis models.

---
*Report generated by `prisma.report.metar_discrepancies`.*
