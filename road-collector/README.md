# BeamGuessr Road Collector v1.5

A standalone Python desktop utility for collecting geographically diverse, fixed road coordinates for BeamGuessr. It runs independently of BeamNG.drive and BeamNG.Earth.

## Installation and first run (Windows)

1. Install [Python 3.11 or newer](https://www.python.org/downloads/windows/) with the Python launcher and Tcl/Tk support.
2. Open this folder in a writable location. Double-click `Start_Collector.bat`. The launcher creates a local virtual environment and installs `overturemaps==2.1.1` and `shapely>=2,<3` if needed.
3. Choose Overture, Auto release, all regions, 5,000 m search radius, five points per anchor, and 12 anchors per run.
4. Select an input anchor CSV and a writable output CSV and click Start / resume. Check the log for successful downloads before starting a large collection.
5. Set Anchors / run to `0` to process all pending anchors, or enter a batch size such as `100` or `1000`.

For OpenStreetMap without Overture dependencies, use `Start_OSM_Only.bat`. On other platforms with tkinter and the dependencies installed, run `python3 collector.py` directly. No separate Earth checkout is required.

## Configuration

| Setting | Explanation |
| --- | --- |
| Source | Overture (recommended for bulk work) or OpenStreetMap via public Overpass. |
| Release | Auto resolves the current available Overture release and pins it for a nonempty run. |
| Region | All regions or a selected continent. |
| Search radius | Maximum distance from the anchor, up to 100 km. |
| Points per anchor | Target number of distinct eligible points, up to 20. |
| Anchors / run | Number of pending anchors to attempt; zero means all remaining. |
| Input anchors CSV | Compatible anchor list from the builder or your own data. |
| Output roads CSV | Destination for the cumulative catalog. |
| Query workers | 1, 2, 4, 8 or 16; default 4. Overture at up to 5 km only. |
| Geometry backend | Auto, CPU or CUDA. |

## Anchor input

The bundled `anchors.csv` is a header-only starter. Supply a generated or existing anchor list. Historical 10,000-anchor files are not redistributed here because named-coordinate provenance is incomplete. Region codes are `na`, `eu`, `sa`, `af`, `as`, `oc`.

Append custom anchors to the CSV without altering its header or existing rows:

```csv
region,name,lat,lon,source
na,Chico California,39.7285,-121.8375,custom
eu,Innsbruck Austria,47.2692,11.4041,custom
```

Generated survey names identify search centers rather than named towns. Some anchors are remote or roadless. Region labels follow the anchor; a road close to a geographic boundary may actually fall in another country or region.

## How road sampling works

At radii of 5 km or less, the collector queries nearby road geometry and chooses eligible points close to the anchor. At larger radii, it queries several deterministic dispersed windows of at most 5 km radius inside the requested search circle. It samples, rather than exhaustively downloading the entire 100 km circle. Each window yields at most one point; additional windows and the anchor itself can be attempted, up to `max(4, 2 * points) + 1` windows per anchor.

Eligible road classes are trunk, primary, secondary, tertiary, unclassified and residential. Known bridges, tunnels, construction, nonzero levels and certain access restrictions are excluded. Coordinates are sampled directly along eligible segment geometry. Points are separated by at least 250 m globally and use distinct feature IDs within each anchor. These checks do not guarantee an in-game road surface or drivability.

Five points per anchor across 10,000 anchors gives a theoretical maximum of 50,000 coordinates. A full run can require tens of thousands of requests. Use small batches initially; respect provider limits and avoid parallel runs sharing one output folder.

## Resume and expand a catalog

Stop the previous collector and back up its entire output folder. Choose the same output CSV in the new collector. Keep the same source and release. Radius, points per anchor and appended anchors can change without discarding existing completed anchors; changes apply only to pending anchors. Auto retains a pinned release for a nonempty run. If the old Overture release is no longer hosted, start in a fresh folder with Auto and retain the previous CSV for later merging and validation.

The collector journals completed anchors, refreshes the full CSV and `progress.json` at startup, on stop/finish, and after both 10,000 completed anchors and 15 minutes have elapsed, and replays the journal after interruption. Failed requests remain pending; anchors with no eligible roads are marked complete. Stop waits for active requests and discards any incomplete anchor. Do not delete checkpoint files while collecting.

## Import into BeamGuessr

The cumulative output is your selected CSV (default `beamguessr_roads.csv`). It includes source, release, feature ID, road class, heading, source segment endpoints and retrieval timestamps. From a compatible **BeamGuessr mod source checkout root**, not this tools repository, run:

```powershell
py tools/import_roads.py --csv "C:/path/to/beamguessr_roads.csv" --deduplicate --output beamguessr-custom.zip
```

This replaces the bundled catalog with the validated input. Use the full cumulative export, not only the latest batch. Duplicate coordinates and source IDs are removed with `--deduplicate`. The importer requires at least 500 points across all six regions. Install the generated ZIP in the BeamNG user folder's `mods` directory after removing older BeamGuessr versions.

## Troubleshooting

- Release or index unavailable: use Auto in a new output folder if the prior pinned release has expired. Preserve the old data.
- Failed requests: try a small batch, check connectivity and provider availability; retry pending anchors later.
- Dependency installation fails: verify Python 3.11+, the Python launcher and tkinter, or use the OSM-only launcher.
- Low yield: increase the search radius or expand the anchor catalog. No road guarantee exists for remote search centers.

## Tests and data attribution

```sh
python3 -m unittest discover -v
```

The utility has offline coverage for filtering, sampled searches, migration and checkpoint recovery. The collector's geographic data is subject to its upstream licenses. See [DATA_LICENSE.md](../DATA_LICENSE.md).

## Optional NVIDIA CUDA geometry (v1.4)
Run Start_Collector.bat once, then Install_CUDA.bat to install and test CuPy for CUDA 12. A compatible NVIDIA driver is required. Select Auto, CPU or CUDA in the Geometry backend field. Auto uses CUDA for at least 4096 segments per anchor; CUDA attempts all batches. Failures fall back to CPU and are logged. Network queries, global deduplication and disk writes remain CPU based. GPU speedup is not guaranteed; benchmark with separate output folders. Existing checkpoints remain compatible. The vectorized algorithm was tested with NumPy, not on physical CUDA hardware. GPU and CPU floating-point rounding can differ slightly.

## Version 1.5: custom CSV paths
Select Input anchors CSV and Output roads CSV in the GUI. Paths are remembered in collector_paths.json. Custom output names use a sibling <filename>.progress directory; beamguessr_roads.csv retains the legacy progress files in its parent directory. Existing exports without matching progress are refused. Use a fresh filename for an independent collection.

## Performance caveats

Remote queries dominate many runs. CUDA accelerates geometry only, not network retrieval or global deduplication. Public Overpass remains sequential; respect provider usage policies. Do not run concurrent instances against one output. Full million-point collection and physical CUDA performance are unverified. The final log may display the legacy default CSV path even when a custom output is selected; use the actual selected output.
