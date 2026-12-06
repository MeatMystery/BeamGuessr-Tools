# Anchor Builder

Rough offline developer utility. Requires Python 3.10+ with Tkinter (3.11+ recommended for both tools). No extra packages required.

## Input

Download [allCountries.zip](https://download.geonames.org/export/dump/allCountries.zip) from [GeoNames](https://www.geonames.org/). See the [dump documentation](https://download.geonames.org/export/dump/) and [feature codes](https://www.geonames.org/export/codes.html). The archive is not bundled. The builder accepts a ZIP containing `allCountries.txt`, an extracted text file, or a folder searched recursively for those exact filenames (TXT preferred). Other datasets must first be converted to the same GeoNames UTF-8 tab-separated 19-column layout; arbitrary CSV or Overture Parquet is not accepted as raw input.

Columns in order: geonameid, name, asciiname, alternatenames, latitude, longitude, feature class, feature code, country code, cc2, admin1, admin2, admin3, admin4, population, elevation, dem, timezone, modification date. No header. Classification uses feature class/code and population; country code determines region. Invalid or unsupported records are skipped.

## GUI

Run `Start_Anchor_Builder.bat`. Select input, output CSV and original anchors CSV. Set target count (240000), random seed (137), category percentages (city 30, town 25, POI 15, nature 10, rural 20) and regional weights (North America 22, Europe 22, South America 14, Africa 14, Asia 14, Oceania 14). Each percentage group must total 100. Build anchors starts a background scan; Cancel is cooperative. Save configuration writes local `config.json`. The log reports every 500,000 records and final counts. The progress bar is indeterminate.

Cities are populated places with population at least 10,000 or national capitals; towns generally have at least 500 residents or are administrative centers. Selected feature codes identify POIs, natural features and rural sites. Unknown-population settlements may count as rural. Existing named anchors count toward the POI quota, and existing land samples toward rural. Regional weights apply to new selections; shortages can redistribute within a category. Category shortages are reported rather than filled from unrelated categories. Sampling is seeded and coordinate duplicates are removed at four decimal places. This is not a road-access or minimum-distance guarantee.

## Existing anchors

The historical anchor file is not distributed in this repository package because the named-coordinate provenance is incomplete. Supply your own compatible CSV in the original-anchor selector, or use `anchors-original.csv` (a header-only starter). To preserve your existing 10,000 anchors, select your local historical CSV. The collector-compatible format is:

```csv
region,name,lat,lon,source
na,Chico California,39.7285,-121.8375,custom
eu,Innsbruck Austria,47.2692,11.4041,custom
```

## CLI

```powershell
py build_anchors.py "D:/GeoNames" --output "D:/BeamGuessrData/anchors.csv" --total 240000 --seed 137
```

CLI uses the adjacent original-anchor file and default category/region weights. Use the GUI for custom weights and original-anchor paths. Exit code 2 indicates a shortfall. Keep output distinct from all inputs. Large scans take time and memory; cancellation does not resume the scan. Full worldwide processing has not been benchmarked.

See [data licensing](../DATA_LICENSE.md).
