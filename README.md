# BeamGuessr Tools

Experimental development utilities for [BeamGuessr](https://github.com/MeatMystery/BeamGuessr), covering geographic dataset generation, automated benchmark configuration and performance diagnostics.

These are internal development tools, not supported end-user applications. None are required to play BeamGuessr. Interfaces, file formats and performance may change as development progresses. Keep backups of input data, generated catalogs and benchmark results.

## Utilities

| Utility | Purpose | Version | Launcher |
| --- | --- | --- | --- |
| [Anchor Builder](anchor-builder/) | Generate geographic search anchors from a local GeoNames dataset. | GUI edition | `Start_Anchor_Builder.bat` |
| [Road Collector](road-collector/) | Collect and sample road coordinates from Overture Maps or OpenStreetMap. | 1.5 | `Start_Collector.bat` |
| [Benchmark Config Builder](benchmark-config-builder/) | Create, validate and export portable benchmark suites, custom test cases and geographic seed strategies. | 1.0 | `Start_Builder.bat` |
| [Resource Monitor](resource-monitor/) | Record system and process resource usage during BeamGuessr performance tests. | 1.1 | `Start_Monitor.bat` |

Each utility has its own README with setup instructions, configuration reference, output formats and limitations.

## Getting started

Download or clone this repository and retain each utility's directory structure. The primary development environment is Windows.

- Install [Python 3.11 or newer](https://www.python.org/downloads/) with the Windows Python launcher and Tcl/Tk for the Python-based utilities. The Benchmark Config Builder supports Python 3.10 or newer and requires no additional pip packages.
- The Resource Monitor uses Windows PowerShell 5.1 and WinForms, available on Windows 11. It does not require Python.
- For road collection, see the collector's README for dependencies, provider requirements and network access.
- Use the individual launch scripts from their respective folders. No central installation or shared configuration file is required.

## Geographic dataset generation

The Anchor Builder and Road Collector are used together to construct road-location catalogs for the playable mod.

1. Obtain [GeoNames allCountries.zip](https://download.geonames.org/export/dump/allCountries.zip) and store it in a local data directory. The archive is an example supported input and is not distributed with this repository. Refer to the [GeoNames download directory and format documentation](https://download.geonames.org/export/dump/).
2. Launch `anchor-builder/Start_Anchor_Builder.bat`. Select the GeoNames archive or its containing directory, configure the desired anchor distribution and export an anchor CSV.
3. Launch `road-collector/Start_Collector.bat`. Select the anchor CSV, a separate road-coordinate output CSV and the preferred collection settings.
4. Begin with a small validation run (12 anchors, 5 km radius, five points per anchor and four workers). Inspect the output before expanding to the entire anchor list (anchor limit `0`).
5. Retain the cumulative road CSV and corresponding checkpoint files. Validate, deduplicate and import the resulting catalog into a compatible BeamGuessr source checkout before distribution.

A target of 240,000 anchors with five road points per anchor has a theoretical ceiling of 1.2 million points. Actual output will be smaller where roads are unavailable, points are filtered or duplicates are removed. Geographic anchor distributions do not necessarily translate directly into the same road-location distributions.

### Integration with BeamGuessr

The catalog importer is specific to the playable mod's source structure. The importer in BeamGuessr source version 0.2.26 (`tools/import_roads.py`) depends on the map boundaries and Lua road-table markers in that checkout. Preserve the importer and relevant build scripts in a compatible source checkout rather than treating them as independent collection tools.

Example from the root of a compatible checkout:

```powershell
py tools/import_roads.py --csv "D:/BeamGuessrData/roads.csv" --deduplicate --output beamguessr-custom.zip
```

That importer requires at least 500 valid points across all six regions. Large catalogs require separate testing for memory consumption, startup time and runtime performance before release. Check the importer included with the source version you intend to build.

## Performance benchmarking

The Benchmark Config Builder and Resource Monitor complement the standalone BeamGuessr Benchmark and Debug apps. The builder defines an experiment, the game executes it, and the monitor collects external resource measurements.

### Benchmark Config Builder

[Documentation and configuration schema](benchmark-config-builder/README.md)

The builder supports editable JSON and `BGS1:` benchmark configuration codes, custom test cases, shared defaults, timing presets, repeat counts, rotated execution order and four location strategies:

- **Fixed:** reuse a single game seed across all runs.
- **Paired:** generate a shared geographic sample for each repeat pass, allowing direct comparisons between configurations.
- **Random:** generate a separate sample for every game.
- **Listed:** supply an explicit sequence of game seeds.

The GUI validates configurations, previews the execution plan and estimates configured waiting and activity time (excluding loading). Example experiments cover cache-mode comparisons, cache-radius comparisons, random-location performance and stationary versus AI-driven tests. Geographic sampling and benchmark execution take place in the game, not the builder.

The configuration format targets BeamGuessr **0.2.52** (schema 1). Later game versions must retain support for that schema to import these files. The current suite limit is 15 games.

### Resource Monitor

[Documentation and measurement reference](resource-monitor/README.md)

The Resource Monitor records BeamNG and Earth process memory, CPU utilization, process I/O and page faults, alongside system RAM, commit pressure, paging, pagefile usage, logical CPU utilization, physical disk activity and optional network-interface throughput.

Measurements are recorded in timestamped CSV files. The GUI provides live readings, a configurable sampling interval and automatic ZIP export when recording stops. CSV files use UTC timestamps for comparison with the in-game profiler.

The monitor does not measure GPU/VRAM usage or attribute network traffic to individual applications. Disk and paging counters are system-wide, and some counters may be unavailable depending on Windows configuration. Missing values are not zero readings.

### Recommended benchmark workflow

1. Open `benchmark-config-builder/Start_Builder.bat`, choose an example or create a custom experiment, then export its JSON and/or BGS1 code.
2. Open `resource-monitor/Start_Monitor.bat`, select an output folder and start recording before launching the game. A five-second sampling interval is a useful starting point. Verify that the sample counter advances.
3. Launch BeamGuessr and open the configuration lobby. Add the BeamGuessr Benchmark and BeamGuessr Debug UI apps if they are not already present.
4. In the Benchmark app, select Comparison suite and import the BGS1 configuration. Verify the resolved settings before starting. For fixed mode without an embedded seed, import the game seed through the gameplay lobby first.
5. Leave the monitor recording for the entire experiment. After the last game, retain the final results and stop recording.
6. Collect the in-game suite reports and the Resource Monitor session ZIP. Preserve the exact benchmark configuration, game and Earth versions, vehicle, hardware configuration and any relevant cache conditions alongside the results.

For a controlled initial test, compare Off, Medium (data) and High (world) pre-caching using the same geographic seed. Use paired suites to compare configurations across multiple locations and random suites for broader exploratory testing.

Use identical test durations, vehicle settings, hardware conditions and sampling intervals when comparing configurations. Short timing presets are useful for checking functionality but may provide insufficient pre-cache warmup. Suites share the same Earth session and can accumulate cached data and memory usage; rotating case order helps reduce systematic order bias but does not produce independent cold-cache tests.

## Files and output

```text
BeamGuessr-Tools/
  anchor-builder/
  road-collector/
  benchmark-config-builder/
    examples/
    output/             # generated configurations
    config.json          # local settings
  resource-monitor/
    output/             # generated sessions and report ZIPs
    config.json          # local settings
  DATA_LICENSE.md
  LICENSE
  README.md
```

The directory structure above omits individual source files and launch scripts for brevity. The Benchmark Config Builder and Resource Monitor default to an `output/` directory adjacent to their launch scripts and allow a persistent custom output path. Their generated settings and default output directories are excluded from Git. The geographic utilities provide separate input and output selectors; keep large datasets and checkpoints in a dedicated local data directory.

When automatic saving is enabled in the game, benchmark suite reports are written separately under `settings/beamguessr/benchmarks/` in the BeamNG user folder. These are not written by the Config Builder or Resource Monitor.

Do not commit source geographic archives, large generated datasets, checkpoint files, local configuration, raw diagnostic logs or benchmark output unless intentionally publishing a reviewed artifact. Custom output locations inside the repository may require additional ignore rules. Review reports for local paths, drive labels, process information and embedded location seeds before sharing.

## Development status and troubleshooting

These utilities are maintained primarily for BeamGuessr development. They are experimental and have different dependencies and testing coverage. Review the individual READMEs before running them. The Benchmark Config Builder includes `Test_Builder.bat`; the Resource Monitor includes `Test_Monitor.bat`. Native Windows runtime and counter availability should be verified with short test runs before conducting long unattended experiments.

For tool-specific bugs and development suggestions, use [BeamGuessr-Tools Issues](https://github.com/MeatMystery/BeamGuessr-Tools/issues). Include the utility version, operating system, applicable runtime version, settings, reproduction steps and a small sanitized log. Issues with gameplay or the in-game Benchmark and Debug apps belong in the [main BeamGuessr issue tracker](https://github.com/MeatMystery/BeamGuessr/issues).

## Licensing and data sources

Software is licensed under the [GNU Affero General Public License v3.0](LICENSE). Geographic data sources and derived datasets have separate licensing and attribution requirements; see [DATA_LICENSE.md](DATA_LICENSE.md) and the individual utility documentation. Third-party dependencies retain their respective licenses. This project is not affiliated with the upstream map or data providers.
