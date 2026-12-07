# BeamGuessr Resource Monitor v1.1

Experimental Windows developer utility for correlating BeamNG.drive and BeamNG.Earth resource usage with BeamGuessr's loading profiler. Part of the [BeamGuessr-Tools](https://github.com/MeatMystery/BeamGuessr-Tools) collection. Not required to play the mod.

## Quick start (Windows)

1. Extract the utility to a writable folder. Keep both PowerShell scripts and the BAT together.
2. Double-click `Start_Monitor.bat`. Windows PowerShell 5.1 and WinForms are included with Windows 11. The launcher uses a process-only RemoteSigned policy; it does not modify persistent policies. If Windows blocks a trusted downloaded archive, review it, then use Properties > Unblock before extracting. Managed policies may still prohibit execution.
3. Select the output folder, sampling interval and optional additional process names. The default interval is 5 seconds. Leave network and automatic report export enabled for normal benchmarks.
4. Click **Start recording** before launching the game, then play the benchmark.
5. Copy the in-game BeamGuessr Debug loading profiler report. Click **Stop recording** and wait for the final sample to finish.
6. Click **Open output folder** and send the automatically generated session ZIP together with the in-game profiler text. You can also use **Save report ZIP** to choose another filename/location.

## Output and configuration

The default is `output/` beside `Start_Monitor.bat`, not Documents or an arbitrary working directory. Browse to any writable local or external data folder. A custom output path and other settings are saved in a local `config.json` on Start or when **Save configuration** is clicked; **Default output** restores the tool-relative default. The default is stored as a relative path so moving the utility preserves this behavior. Every recording creates a unique session directory and, by default, a sibling ZIP after a successful stop:

```
resource-monitor/
  Start_Monitor.bat
  Monitor-GUI.ps1
  Measure-BeamGuessr.ps1
  config.json                   # generated locally
  output/
    session-YYYYMMDD-HHMMSS-xxxxxx/
      processes.csv
      system.csv
      cpu-logical.csv
      disks.csv
      network-interfaces.csv    # if enabled and available
      live-status.json          # local only
      worker-errors.log         # local only
      worker-output.log         # local only
    session-YYYYMMDD-HHMMSS-xxxxxx.zip
```

Custom directories receive the same session subdirectories and ZIPs. Existing sessions are never reused. Do not delete a session while recording. Keep generated reports outside the repository for normal development; the default folder and config are ignored by Git. If the worker fails or automatic export fails, the partial CSV files remain available; use Save report ZIP once the worker has exited. Export only includes the five named CSV files. It excludes raw worker logs, settings, stop markers and live snapshots. Review reports before sharing; disk labels can reveal drive letters and process names/PIDs describe the local system. No automatic uploads.

## Measurements

| File | Measurements |
|---|---|
| `processes.csv` | Per-PID working set and private committed memory (MiB), cumulative CPU seconds, CPU as a percentage of all logical processors, page faults/s and process I/O read/write MiB/s. |
| `system.csv` | Physical memory, available memory, commit charge/limit/percentage, pages input/output per second, page reads/writes per second, page faults/s, pagefile usage and total CPU utilization. |
| `cpu-logical.csv` | Utilization, privileged time and interrupt time per logical processor (not necessarily a physical core). |
| `disks.csv` | Physical disk read/write/transfer latency (ms), throughput, operation rates and current queue length. Includes `_Total`; do not add this row to individual disk rows. |
| `network-interfaces.csv` | Optional whole-adapter byte counts and rates in MiB/s; anonymous session-local adapter IDs. |

Original v1.0 CSV columns are retained; new fields are appended. All data uses UTC and Unix seconds, with separate timestamps for the CPU, disk and network queries. Counter queries take time; the configured interval is a pause between sampling passes, not an exact fixed-rate clock. The memory/CPU/disk queries use Windows CIM performance classes. Disk latency uses the delta of the raw average timer and its operation-count base, divided by the performance-counter frequency; the first sample and intervals with no completed operations are blank. See [Microsoft counter formulas](https://learn.microsoft.com/en-us/windows/win32/perfctrs/calculating-counter-values).

Missing, inaccessible, or undefined readings are blank, not zero. The GUI shows `--`. The process CPU and adapter transfer rates need two observations. Working sets may include overlapping shared pages; private committed memory is not the same as resident RAM. Page faults include soft faults; page reads/input are system-wide indicators of hard-fault activity, not proof of pagefile-only reads. Process I/O counters can include non-disk I/O. Commit percentage is relative to the system commit limit, not physical RAM. Network counters include unrelated applications and may overlap between virtual and physical adapters; do not sum them or treat them as per-app throughput. GPU/VRAM and per-application network attribution are not implemented.

## Live display and stopping

The GUI shows system RAM and commit pressure, paging reads and pagefile usage, aggregate disk latency/throughput, total CPU and busiest logical CPU, plus per-process memory/CPU/fault rates and network rates. A worker performs sampling separately from the UI. Live status snapshots use a temporary file and explicit backup on replacement; the GUI warns if readings become stale while recording. CSVs remain the authoritative data. Stop is cooperative, with an optional force stop after 15 seconds (the last sample may be incomplete). Closing the GUI requests a graceful stop.

Extra process names may be entered comma-separated, with or without `.exe`. The default matcher includes names beginning with BeamNG, earthd, earthfast or beamngearth. Check Task Manager > Details if a worker is absent. No administrator access is requested. Some counters may be unavailable under restricted policies.

## CLI

```powershell
.\Measure-BeamGuessr.ps1 -IntervalSeconds 5 -IncludeNetwork
```

Optional parameters: `-OutputDirectory` (a new session directory, not the parent), `-AdditionalProcessNames @('name1','name2')`, `-DurationSeconds 1800`, `-StopFile`, `-StatusFile`. CLI uses the same CSV schema; automatic ZIP and saved GUI configuration apply only to GUI recordings. Stop with Ctrl+C when running without a stop file.

## Validation and limitations

This build was reviewed and packaged on Linux, where the Windows PowerShell runtime, CIM providers and WinForms are unavailable. Run `Test_Monitor.bat` on Windows for parser and synthetic latency checks, then make a short recording to verify the live display, output files, automatic ZIP and counter availability. GPU/VRAM, per-process network attribution and hard faults specifically attributable to an individual process are not captured. Increase the interval if the additional monitoring affects benchmarks. No game modifications are needed.

Licensed under GNU AGPLv3; see LICENSE. Report utility-specific bugs through [BeamGuessr-Tools Issues](https://github.com/MeatMystery/BeamGuessr-Tools/issues).
