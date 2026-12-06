# BeamGuessr Tools

Experimental developer utilities for building geographic datasets for [BeamGuessr](https://github.com/MeatMystery/BeamGuessr). These are rough internal tools, not supported end-user applications or a requirement for playing the mod. Interfaces, formats and performance may change. Back up your work.

## Utilities

| Utility | Purpose | Version |
|---|---|---|
| [Anchor Builder](anchor-builder/README.md) | Select geographic search centers from a local GeoNames dump | GUI edition |
| [Road Collector](road-collector/README.md) | Sample road coordinates from Overture or OpenStreetMap | 1.5 |

## Workflow

1. Install [Python 3.11+](https://www.python.org/downloads/windows/) with the Windows launcher and Tcl/Tk.
2. Download [GeoNames allCountries.zip](https://download.geonames.org/export/dump/allCountries.zip) into a local data folder outside the repository. See the [official download directory and format documentation](https://download.geonames.org/export/dump/). The archive is an example supported input, not included here.
3. Launch `anchor-builder/Start_Anchor_Builder.bat`, select the archive or its containing folder, configure the target and save a new anchor CSV outside the repository.
4. Launch `road-collector/Start_Collector.bat`. Select the generated CSV and a separate output CSV. Start with 12 anchors, 5 km radius, five points per anchor and four workers. Review results before selecting all anchors (0).
5. Preserve the cumulative road CSV and its matching checkpoint files. Validate and import the catalog into a compatible BeamGuessr source checkout before publishing. See the integration notes below.

240,000 anchors at five points each provide a theoretical maximum of 1.2 million points, not a guaranteed yield. Road availability, filtering and deduplication reduce output. Anchor category proportions do not guarantee the same proportions in road output.

## Integration with the mod

The existing BeamGuessr importer (`tools/import_roads.py` in source version 0.2.26) requires the mod source tree, map boundaries and Lua road-table markers. It is not a standalone collector component. Before removing the main repository's tools directory, preserve the importer and any other build scripts in a compatible build checkout. From that checkout's root:

```powershell
py tools/import_roads.py --csv "D:/BeamGuessrData/roads.csv" --deduplicate --output beamguessr-custom.zip
```

The importer requires at least 500 valid points spanning all six regions. Large catalogs have not been tested for game load time or memory usage. Do not assume a million-point export is ready to ship.

## Support and contributing

Use this repository's Issues tab for tool bugs and development suggestions. Include utility version, OS, Python version, settings, source release, reproduction steps and a small sanitized log. Do not attach full source dumps, private paths, credentials or huge catalogs. Game bugs belong in the [main BeamGuessr issue tracker](https://github.com/MeatMystery/BeamGuessr/issues).

## Licensing

Software: [GNU AGPL v3](LICENSE), carried over from the main project. Geographic datasets have separate terms; see [DATA_LICENSE.md](DATA_LICENSE.md). Dependencies retain their own licenses. No affiliation with upstream map providers is implied.
