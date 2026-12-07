# BeamGuessr Benchmark Config Builder

**Version 1.0** | Development utility for [BeamGuessr](https://github.com/MeatMystery/BeamGuessr) and [BeamGuessr-Tools](https://github.com/MeatMystery/BeamGuessr-Tools).

Create, inspect, save and share complete benchmark experiment configurations outside BeamNG.drive. The tool generates editable JSON and compact `BGS1:` configuration codes that can be imported by the standalone BeamGuessr Benchmark app. It does not launch the game, generate terrain or collect performance data. Geographic game seeds are distinct from suite configuration codes.

## Installation and launch

1. Extract the entire `benchmark-config-builder/` directory into the BeamGuessr-Tools repository (alongside the other utility directories), or anywhere writable.
2. Install Python 3.10 or newer with Tkinter if it is not already available. The standard [Windows Python installer](https://www.python.org/downloads/windows/) includes Tcl/Tk when that option is selected. No pip packages are required.
3. On Windows, double-click `Start_Builder.bat`. On macOS/Linux, open a terminal in the directory and run `python3 builder.py`. Linux distributions may require their `python3-tk` package.
4. The main window opens with a three-case paired comparison and a fresh location RNG, or restores your last valid configuration.

The builder is offline. BeamNG, Earth and a road catalog are not required to author a suite. The game itself must be installed and configured to execute it. The builder targets schema 1 as implemented in BeamGuessr **0.2.52**; newer versions are compatible only if they continue supporting that schema.

## Quick start

1. Choose an example using the **Examples...** dropdown (e.g. `fixed-cache-comparison` for the original five benchmark locations or `paired-cache-comparison` for generated locations).
2. On **Suite & defaults**, set the location strategy, repeats, round count, timing preset and shared overrides. Use Generate new RNG to sample a different generated sequence next time. If using fixed or listed mode, paste the appropriate game seeds in the seed box.
3. On **Test cases & plan**, add, edit, duplicate, remove or reorder tests. Each test has an explicit cache mode and optional overrides. Review the plan: the seed group column indicates which games share a geographic sample.
4. On **Import / export**, choose an output folder and filename. **Save JSON + BGS1** writes both forms without overwriting existing files. **Copy BGS1** puts a compact code on your clipboard; **Copy JSON** provides editable text. Validation runs before every export.
5. Launch BeamGuessr and open its configuration lobby. Add the standalone Benchmark and Debug apps if needed. In Benchmark, enable Comparison suite, open Configuration import / export, paste the code, and click Import. Review the resolved settings and start the suite.
6. Start the Resource Monitor before the suite, verify its sample counter advances, and leave it running until the last results are retained. Save its report ZIP separately. Collect the suite reports from BeamNG's user folder.

## GUI reference

| Area | Controls |
|---|---|
| Suite & defaults | Location policy, region, location RNG, generated round count, repeat count, rotation, between-game gap, report auto-save, embedded seeds, timing preset, all shared setting overrides |
| Test cases & plan | Case table, full per-case editor, duplicate, remove, reorder, effective cache settings, execution order, seed groups, round totals and configured dwell estimate |
| Import / export | Paste BGS1 or JSON, copy either format, open saved configurations, import reusable `configuration` from suite summary JSON, select output folder, save both formats |
| Toolbar | New configuration, open file, save preset, output-folder shortcut, README, built-in examples |

A blank shared override inherits the built-in value or timing preset. A blank case override inherits the resolved shared value. Shared `mode` is retained for schema compatibility but every case always has its own explicit mode. Changing the timing preset does not erase explicit overrides; **Apply preset to all cases** clears timing overrides from both shared settings and individual cases. This does not change cache, activity or seed settings. Clear the game-seed list when switching to generated policies. For listed mode, the order of pasted seeds follows the *final execution plan*, not the unrotated case list.

The plan's dwell estimate sums configured lobby waits, per-round activity, between-round results waits, and inter-game delays. It excludes loading, setup and engine overhead. Actual activity can be shortened by game limits. For fixed mode without an embedded seed, round count and dwell are unknown until the game seed is imported. A short timing preset does not speed up terrain generation.

## Files and output

```text
BeamGuessr-Tools/
  benchmark-config-builder/
    Start_Builder.bat
    Test_Builder.bat
    builder.py
    benchmark_config.py
    test_builder.py
    README.md
    LICENSE
    .gitignore
    examples/
      fixed-cache-comparison.json
      paired-cache-comparison.json
      random-performance.json
      cache-radius-comparison.json
      paired-driving-comparison.json
    config.json                  # generated locally
    output/                      # generated locally
      benchmark-20261207-120000.json
      benchmark-20261207-120000.bgs1.txt
```

The default output is the tool-local `output/` directory, not Documents or Downloads. Browse to change it, or use Default to restore the local path. The path and last valid configuration are saved to `config.json` when you save a preset or exit successfully. Presets are normal JSON/BGS1 files: reopen any saved file to edit or rerun it. Output names must contain only ASCII letters, numbers, hyphens and underscores, up to 80 characters. Existing exports are not overwritten; choose a new filename. `config.json`, default output, and Python caches are ignored by Git. Custom output paths inside other repository directories need their own ignore rules.

The output files contain experiment definitions, not performance results. Game reports are written by the game in its own user folder; the Resource Monitor has a separate output folder. Embedded game seeds may reveal exact locations, so review files before publishing them. The builder does not upload or send anything.

## Choosing an experiment

| Example | Purpose | Planned loads |
|---|---|---:|
| `fixed-cache-comparison` | Off / Medium / High on the original benchmark seed, Standard | 15 |
| `paired-cache-comparison` | Off / Medium / High across two shared generated seeds, Standard | 30 |
| `random-performance` | Five independent Medium games, Quick | 15 |
| `cache-radius-comparison` | Medium at 1 / 2 / 3 km on original seed, Standard | 15 |
| `paired-driving-comparison` | Stationary versus random driving, two shared seeds, Quick | 12 |

Use Smoke for checking whether the workflow functions, not for conclusions about pre-caching. Start with a fixed or paired comparison to isolate a setting, then use random runs for wider coverage. Vary one factor at a time where practical. Use identical vehicles, game versions, Earth settings, sampling interval and hardware conditions. Record catalog version, exact seeds, run order, timestamps and resource data. Rotate order across repeats to reduce systematic order effects, but it does not erase cache or memory carryover. A suite is not an independent cold-cache experiment.

## Validation and troubleshooting

- **Invalid case/default:** check the allowed values and numeric ranges in the schema reference below. Labels must be ASCII and at most 60 characters. Blank overrides inherit; use a literal 0 only when allowed.
- **Too many games:** cases multiplied by repeats cannot exceed 15. Reduce the case count or repeat count.
- **Invalid game seed:** use a full BG1/BG2/BG3 code. BG3 checksum, coordinate bounds, round count and structure are checked externally. Actual game configuration and catalog region availability are still validated by BeamGuessr. Generated policies need no embedded seeds.
- **Game import rejected:** verify the mod version and use the compact BGS1 export (24,000-character game-import limit). Do not paste a report wrapper or an individual BG3 seed into the suite configuration box. The builder can extract a reusable `configuration` object from a summary file up to 10 MB.
- **Fixed suite won't start:** either embed one game seed or import it in the gameplay lobby first. Generated and listed modes can start from a ready lobby without a separate game seed.
- **Python not found / missing Tkinter:** install Python with Tcl/Tk; run `python -m tkinter` or `py -3 -m tkinter` to verify the GUI runtime.
- **Save fails:** select a writable folder and unique filename. Keep the directory extracted, not opened inside a ZIP archive.
- **Test failure or stall:** the in-game benchmark watchdog controls failure handling; the builder does not monitor a running game. Preserve reports and resource logs for investigation.

Run `Test_Builder.bat` on Windows or `python3 -m unittest -v test_builder` elsewhere for the offline regression tests. The Python validator and five example configurations plus a listed-seed example were checked against the v0.2.52 app's actual JavaScript importer in a mocked UI environment. GUI smoke-tested on Linux/Xvfb; Windows launch and live BeamNG import still require verification. The tool does not independently reproduce the catalog's actual coordinate sampling; it creates the suite specification and previews seed groups. The in-game engine generates locations and archives exact game seeds.

## License

GNU AGPL v3; see `LICENSE`. No additional geographic data or third-party dependencies are bundled.

---

# BGS1 configuration format reference

The following reference consolidates the BeamGuessr v0.2.52 benchmark configuration guide. It is useful when authoring configurations manually or asking an assistant to generate experiments.


Introduced in BeamGuessr 0.2.52; later versions must retain schema 1 support. Configuration codes describe how to test, whereas BG1/BG2/BG3 game seeds describe the game and its locations. A BGS1 code is `BGS1:` followed by compact JSON; there is no compression, checksum or encryption. Plain JSON is also accepted. You can create these configurations in the Benchmark app, a text editor, or with a script/assistant.

## Import and export

1. Launch Earth and open the BeamGuessr configuration lobby; add BeamGuessr Benchmark and Debug to the UI.
2. Select Comparison suite, then scroll to Configuration import / export. Paste the entire JSON object or BGS1 code and click Import. Import validates the schema and replaces the editable suite configuration; it does not start a run. Engine-side validation checks the actual catalog when Start suite is pressed.
3. Inspect the planned order, cases and shared settings. Set the Resource Monitor recording before starting. Click Start suite.
4. To save a configuration, use Export JSON for editable text or Export code for a single-line BGS1 string. Select all and copy it. Save it as a text/JSON file if desired. The suite manifest also contains a reusable `configuration` object with resolved per-case settings.

Fixed mode with no embedded game seed requires importing the desired game seed through the gameplay lobby first. Generated modes and embedded seeds require only the lobby. A separate game seed is not needed.

## Ready-to-use examples

- [Paired cache comparison](examples/paired-cache-comparison.json): Off, Medium, High; two passes on two shared generated seeds, five rounds per game (30 loads).
- [Random general performance](examples/random-performance.json): five independent generated games, three rounds per game (15 loads), Medium only, Quick timing.
- [Cache radius comparison](examples/cache-radius-comparison.json): compare 1, 2 and 3 km data caching using one embedded five-round game seed.

## Schema 1

Minimal example (one case, one generated game):

```json
{
  "schema": 1,
  "seedPolicy": "random",
  "locationRng": 12345,
  "region": "world",
  "rounds": 3,
  "timingPreset": "quick",
  "cases": [{"label": "Medium", "mode": "data"}]
}
```

Equivalent compact code:

```text
BGS1:{"schema":1,"seedPolicy":"random","locationRng":12345,"region":"world","rounds":3,"timingPreset":"quick","cases":[{"label":"Medium","mode":"data"}]}
```

JSON keys are case sensitive. Unknown fields or invalid values are rejected. Use integers for all numeric fields and literal JSON booleans for switches. `schema` and `cases` are required. All other top-level fields are optional.

| Top-level field | Values / default | Purpose |
|---|---|---|
| `schema` | 1 (required) | Configuration format version |
| `cases` | 1–15 objects (required) | Ordered test cases; total games including repeats cannot exceed 15 |
| `defaults` | object; see below | Shared benchmark settings |
| `timingPreset` | `smoke`, `quick`, `standard`, `extended`; default standard | Applies preset timings before explicit defaults |
| `repeats` | 1–5; default 1 | Number of complete passes through the case list |
| `rotate` | true/false; default true | Shift case order by one for each subsequent pass |
| `gap` | 0–600 s; default 15 | Between-game pause |
| `autoSave` | true/false; default true | Save JSON reports and summary |
| `seedPolicy` | `fixed`, `paired`, `random`, `listed`; default fixed | How each game's locations are selected |
| `locationRng` | 1–2147483646; default 1729 | Independent RNG for generated locations |
| `region` | `world`, `na`, `sa`, `eu`, `af`, `as`, `oc`, or a catalog `country:...` ID; default world | Generated road location pool |
| `rounds` | 1, 3, 5, 10; default 5 | Rounds per generated game; explicit seeds retain their own round count |
| `gameSeeds` | array of BG1/BG2/BG3 strings; default [] | Fixed: zero or one; listed: one per planned game; generated policies: empty |

### Shared defaults and individual cases

Every case must contain `label` (1–60 ASCII letters/digits/spaces/periods/underscores/hyphens) and `mode`. All other fields may be omitted to inherit the shared defaults. Values resolve in this order: built-in defaults → timing preset → `defaults` → individual case. The case mode is always explicit; the shared mode is used by the UI as the starting value for new cases.

| Field | Values | Built-in default |
|---|---|---|
| `mode` | `off`, `data` (Medium), `world` (High) | data |
| `radius` | 1, 2, 3, 5 km | 1 |
| `delay` | 0, 5, 15, 30 s | 0 |
| `drive` | 10–1500 s per playable round | 180 |
| `lobby` | 0–600 s after lobby readiness | 120 |
| `results` | 0–120 s between rounds | 15 |
| `timeout` | 60–3600 s loading watchdog | 900 |
| `driveMode` | `random` (AI random routes), `stationary` | random |
| `speed` | 5–120 km/h requested AI cap | 50 |
| `guessSeed` | 1–2147483646 | 1729 |

Example of a case override: `{"label":"High 2km delayed","mode":"world","radius":2,"delay":15}`. Two cases may use the same mode, e.g. to compare radius or delay. Prefer unique descriptive labels for reports.

| Preset | Lobby | Drive per round | Results | Watchdog |
|---|---:|---:|---:|---:|
| Smoke | 0 s | 10 s | 0 s | 900 s |
| Quick | 15 s | 30 s | 5 s | 900 s |
| Standard | 120 s | 180 s | 15 s | 900 s |
| Extended | 180 s | 300 s | 30 s | 1800 s |

Presets change dwell time, not the Earth readiness gate or simulation speed. Smoke is a functional test with very little pre-cache opportunity. Quick is useful for broad initial screening; Standard is better for tests of active pre-caching. A shorter imported game timer can cap the requested drive duration. The All preset buttons clear individual case timing overrides; normal preset buttons change shared values only.

## Location strategies and reproducibility

- `fixed`: Every case uses the same game seed. Optional `gameSeeds: ["BG3:..."]` makes the configuration self-contained; otherwise import the seed through the main lobby.
- `paired`: Generate a road seed for each pass; all cases in that pass use exactly the same coordinate sequence. A repeat generates a new sample. Good for comparing settings across multiple environments.
- `random`: Generate a new road sample for every game, suitable for measuring general performance. Different games may overlap by chance, especially with small regional pools; within a game, points are sampled without replacement until the regional pool is exhausted.
- `listed`: Supply an array of exactly `cases.length * repeats` BG1/BG2/BG3 codes in final execution order, including rotation. Each code determines that game's gameplay configuration and ordered coordinates. Cache and benchmark overrides still apply. Use `rotate:false` for the simplest mapping.

Generated policies use the catalog's deterministic order and a separate Park–Miller location RNG. They use Easy-like road-only gameplay defaults (25-minute timer, 57 km driving allowance, road-only, resets/freecam enabled). The benchmark's requested round time usually ends rounds earlier. Change the RNG to sample a different sequence; keep the same RNG, region, case count, repeats, round count and catalog version to reproduce a sequence. The separate guess RNG does not control location sampling or vehicle AI path. Neither a random sample nor a different RNG is guaranteed to be statistically representative of all road conditions. Catalog ordering changes can change generated locations; archived exact game seeds are the authoritative replay inputs.

All games share one Earth session, existing disk cache, memory conditions, and the selected vehicle. Rotation does not eliminate order effects. For isolated fresh-launch/cold-cache tests, run separate sessions with controlled caches. Use paired mode for comparisons, random mode for broader coverage, and explicit lists for targeted regression locations.

## Reports

With auto-save enabled, `settings/beamguessr/benchmarks/suite-<id>/summary.json` and `run-NN-MODE.json` are written beneath the BeamNG user folder. The manifest contains `configuration`, `casePlan`, per-game statistics and seed groups. Each run archive contains its exact input seed, completed seed when available, case settings, location RNG, timing and resource-correlation timestamps. Open individual archives through Debug. Coordinate data may reveal locations; review reports before sharing. The external Resource Monitor is a separate tool and must be started/stopped manually.
