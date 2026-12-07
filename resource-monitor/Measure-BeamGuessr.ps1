# Optional, local-only Windows performance sampler. Run manually outside the game.
[CmdletBinding()]
param(
    [ValidateRange(2,60)][int]$IntervalSeconds = 5,
    [string]$OutputDirectory = (Join-Path (Join-Path $PSScriptRoot 'output') ('session-' + [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss') + '-' + [Guid]::NewGuid().ToString('N').Substring(0,6))),
    [string[]]$AdditionalProcessNames = @(),
    [switch]$IncludeNetwork,
    [ValidateRange(0,86400)][int]$DurationSeconds = 0,
    [string]$StopFile = "",
    [string]$StatusFile = ""
)
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
$procFile = Join-Path $OutputDirectory 'processes.csv'
$sysFile = Join-Path $OutputDirectory 'system.csv'
$netFile = Join-Path $OutputDirectory 'network-interfaces.csv'
if (@(Get-ChildItem -LiteralPath $OutputDirectory -Filter '*.csv' -File).Count -gt 0) { throw 'Choose a new output directory; refusing to append to an older session.' }
function Write-Rows($rows, $path) {
    if (@($rows).Count -gt 0) { $rows | Export-Csv -LiteralPath $path -NoTypeInformation -Append -Encoding UTF8 }
}
$timer = [Diagnostics.Stopwatch]::StartNew()
$logical = [Environment]::ProcessorCount
$previous = @{}
$previousNetwork = @{}
$adapterIds = @{}
$sampleCount = 0
$previousDisk = @{}
$diskFile = Join-Path $OutputDirectory 'disks.csv'
$coreFile = Join-Path $OutputDirectory 'cpu-logical.csv'
$warningsSeen = @{}
function Warn-Once([string]$name) {
    if (-not $warningsSeen.ContainsKey($name)) { $warningsSeen[$name]=$true; Write-Warning "$name unavailable; readings left blank." }
}
function Counter-Value($obj,[string]$name,[double]$divisor=1) {
    if ($null -eq $obj -or $null -eq $obj.PSObject.Properties[$name] -or $null -eq $obj.$name) { return $null }
    return [Math]::Round(([double]$obj.$name)/$divisor,3)
}
function Disk-Latency($old,$new,[string]$field) {
    if ($null -eq $old -or $null -eq $new) { return $null }
    $base = $field + '_Base'
    foreach ($key in @($field,$base,'Frequency_PerfTime')) {
        if ($null -eq $old.$key -or $null -eq $new.$key) { return $null }
    }
    $dn = [decimal]$new.$field - [decimal]$old.$field
    $db = [decimal]$new.$base - [decimal]$old.$base
    $freq = [double]$new.Frequency_PerfTime
    if ($dn -lt 0 -or $db -le 0 -or $freq -le 0 -or $new.Frequency_PerfTime -ne $old.Frequency_PerfTime) { return $null }
    return [Math]::Round(1000 * [double]$dn / $freq / [double]$db,3)
}
Write-Host "Sampling every $IntervalSeconds seconds. Press Ctrl+C to stop. Files: $OutputDirectory"
while (($DurationSeconds -eq 0 -or $timer.Elapsed.TotalSeconds -lt $DurationSeconds) -and (-not $StopFile -or -not (Test-Path -LiteralPath $StopFile))) {
    $next = @{}
    $procPerf = @{}
    try { Get-CimInstance -ClassName Win32_PerfFormattedData_PerfProc_Process | ForEach-Object { if ($_.IDProcess -gt 0) { $procPerf[[int]$_.IDProcess]=$_ } } } catch { Warn-Once 'Process performance counters' }
    $t = [DateTimeOffset]::UtcNow
    $epoch = $t.ToUnixTimeMilliseconds() / 1000.0
    $elapsed = $timer.Elapsed.TotalSeconds
    $rows = @(Get-Process | Where-Object { $_.ProcessName -match '^(BeamNG|earthd|earthfast|beamng.?earth)' -or $_.ProcessName -in $AdditionalProcessNames } | ForEach-Object {
        try {
            $p = $_
            $start = $p.StartTime.ToUniversalTime().Ticks
            $key = "$($p.Id):$start"
            $cpu = $p.TotalProcessorTime.TotalSeconds
            $pct = $null
            if ($previous.ContainsKey($key)) {
                $old = $previous[$key]
                if ($elapsed -gt $old.elapsed -and $cpu -ge $old.cpu) { $pct = [Math]::Round(100 * ($cpu-$old.cpu)/($elapsed-$old.elapsed)/$logical, 2) }
            }
            $next[$key] = @{cpu=$cpu;elapsed=$elapsed}
            [pscustomobject]@{utc=$t.ToString('o');unix_seconds=$epoch;process=$p.ProcessName;pid=$p.Id;working_set_MiB=[Math]::Round($p.WorkingSet64/1MB,2);private_MiB=[Math]::Round($p.PrivateMemorySize64/1MB,2);cpu_seconds=[Math]::Round($cpu,3);cpu_percent_machine=$pct;page_faults_per_s=(Counter-Value $procPerf[$p.Id] 'PageFaultsPersec');io_read_MiB_per_s=(Counter-Value $procPerf[$p.Id] 'IOReadBytesPersec' 1MB);io_write_MiB_per_s=(Counter-Value $procPerf[$p.Id] 'IOWriteBytesPersec' 1MB)}
        } catch { # Process can exit during enumeration; do not report missing values as zero.
        }
    })
    $previous = $next
    Write-Rows $rows $procFile
    $free = $null; $total = $null
    try { $os = Get-CimInstance Win32_OperatingSystem; $free = [Math]::Round($os.FreePhysicalMemory/1024,2); $total = [Math]::Round($os.TotalVisibleMemorySize/1024,2) } catch { }
    $systemTime=[DateTimeOffset]::UtcNow
    $memory=$null; $paging=$null; $cpuTotal=$null; $coreRows=@(); $diskRows=@()
    try { $memory=Get-CimInstance -ClassName Win32_PerfFormattedData_PerfOS_Memory | Select-Object -First 1 } catch { Warn-Once 'Memory performance counters' }
    try { $paging=Get-CimInstance -ClassName Win32_PerfFormattedData_PerfOS_PagingFile | Where-Object Name -eq '_Total' | Select-Object -First 1 } catch { Warn-Once 'Paging file counters' }
    try {
        $cpuTime=[DateTimeOffset]::UtcNow
        $cpuItems=@(Get-CimInstance -ClassName Win32_PerfFormattedData_PerfOS_Processor)
        $cpuTotal=$cpuItems | Where-Object Name -eq '_Total' | Select-Object -First 1
        $coreRows=@($cpuItems | Where-Object Name -ne '_Total' | ForEach-Object {
            [pscustomobject]@{utc=$cpuTime.ToString('o');unix_seconds=$cpuTime.ToUnixTimeMilliseconds()/1000.0;logical_cpu=[string]$_.Name;cpu_percent=(Counter-Value $_ 'PercentProcessorTime');privileged_percent=(Counter-Value $_ 'PercentPrivilegedTime');interrupt_percent=(Counter-Value $_ 'PercentInterruptTime')}
        })
        Write-Rows $coreRows $coreFile
    } catch { Warn-Once 'Logical CPU counters' }
    try {
        $diskTime=[DateTimeOffset]::UtcNow
        $raw=@(Get-CimInstance -ClassName Win32_PerfRawData_PerfDisk_PhysicalDisk)
        $formatted=@{}; $nextDisk=@{}
        try { Get-CimInstance -ClassName Win32_PerfFormattedData_PerfDisk_PhysicalDisk | ForEach-Object { $formatted[[string]$_.Name]=$_ } } catch { Warn-Once 'Disk throughput counters' }
        $diskRows=@($raw | ForEach-Object {
            $d=$_; $name=[string]$d.Name; $old=$previousDisk[$name]; $fmt=$formatted[$name]; $nextDisk[$name]=$d
            [pscustomobject]@{utc=$diskTime.ToString('o');unix_seconds=$diskTime.ToUnixTimeMilliseconds()/1000.0;disk=$name;read_latency_ms=(Disk-Latency $old $d 'AvgDisksecPerRead');write_latency_ms=(Disk-Latency $old $d 'AvgDisksecPerWrite');transfer_latency_ms=(Disk-Latency $old $d 'AvgDisksecPerTransfer');read_MiB_per_s=(Counter-Value $fmt 'DiskReadBytesPersec' 1MB);write_MiB_per_s=(Counter-Value $fmt 'DiskWriteBytesPersec' 1MB);reads_per_s=(Counter-Value $fmt 'DiskReadsPersec');writes_per_s=(Counter-Value $fmt 'DiskWritesPersec');current_queue=(Counter-Value $d 'CurrentDiskQueueLength')}
        })
        $previousDisk=$nextDisk
        Write-Rows $diskRows $diskFile
    } catch { Warn-Once 'Physical disk counters'; $previousDisk=@{} }
    $systemRow = [pscustomobject]@{utc=$systemTime.ToString('o');unix_seconds=$systemTime.ToUnixTimeMilliseconds()/1000.0;matched_processes=$rows.Count;free_physical_MiB=$free;total_physical_MiB=$total;available_MiB=(Counter-Value $memory 'AvailableBytes' 1MB);committed_MiB=(Counter-Value $memory 'CommittedBytes' 1MB);commit_limit_MiB=(Counter-Value $memory 'CommitLimit' 1MB);commit_percent=(Counter-Value $memory 'PercentCommittedBytesInUse');pages_input_per_s=(Counter-Value $memory 'PagesInputPersec');pages_output_per_s=(Counter-Value $memory 'PagesOutputPersec');page_reads_per_s=(Counter-Value $memory 'PageReadsPersec');page_writes_per_s=(Counter-Value $memory 'PageWritesPersec');page_faults_per_s=(Counter-Value $memory 'PageFaultsPersec');pagefile_usage_percent=(Counter-Value $paging 'PercentUsage');sample_index=($sampleCount+1);cpu_percent=(Counter-Value $cpuTotal 'PercentProcessorTime') }
    Write-Rows @($systemRow) $sysFile
    $netRows = @()
    $networkWarning = '' 
    if ($IncludeNetwork) {
        try {
            $netTime = [DateTimeOffset]::UtcNow; $netElapsed = $timer.Elapsed.TotalSeconds; $netNext = @{}
            # Whole adapter traffic only. No endpoint, packet contents, or per-process attribution.
            $netRows = @(Get-NetAdapterStatistics -ErrorAction Stop | ForEach-Object {
                $n = $_; if ($null -eq $n.ReceivedBytes -or $null -eq $n.SentBytes) { return }; $key = [string]$n.Name; $rx = [double]$n.ReceivedBytes; $tx = [double]$n.SentBytes
                $rxRate = $null; $txRate = $null
                if ($previousNetwork.ContainsKey($key)) {
                    $old = $previousNetwork[$key]; $dt = $netElapsed-$old.elapsed
                    if ($dt -gt 0 -and $rx -ge $old.rx -and $tx -ge $old.tx) { $rxRate=[Math]::Round(($rx-$old.rx)/$dt/1MB,3); $txRate=[Math]::Round(($tx-$old.tx)/$dt/1MB,3) }
                }
                $netNext[$key]=@{rx=$rx;tx=$tx;elapsed=$netElapsed}
                if (-not $adapterIds.ContainsKey($key)) { $adapterIds[$key]=$adapterIds.Count+1 }
                [pscustomobject]@{utc=$netTime.ToString('o');unix_seconds=$netTime.ToUnixTimeMilliseconds()/1000.0;interface_id=$adapterIds[$key];received_bytes=$rx;sent_bytes=$tx;received_MiB_per_s=$rxRate;sent_MiB_per_s=$txRate}
            })
            $previousNetwork=$netNext
            Write-Rows $netRows $netFile
        } catch { $networkWarning = 'Network adapter statistics unavailable.'; Warn-Once 'Network adapter statistics'; $previousNetwork=@{}; $netRows=@() }
    }
    $sampleCount++
    if ($StatusFile) {
        $status = [pscustomobject]@{sample_count=$sampleCount;elapsed_seconds=$timer.Elapsed.TotalSeconds;system=$systemRow;processes=@($rows);network=@($netRows);network_warning=$networkWarning;cores=@($coreRows);disks=@($diskRows)}
        $tmp = "$StatusFile.tmp"
        try {
            $status | ConvertTo-Json -Depth 5 -Compress | Set-Content -LiteralPath $tmp -Encoding UTF8
            if ([IO.File]::Exists($StatusFile)) {
                $backup="$StatusFile.bak"
                if ([IO.File]::Exists($backup)) { [IO.File]::Delete($backup) }
                [IO.File]::Replace($tmp,$StatusFile,$backup)
                [IO.File]::Delete($backup)
            }
            else { [IO.File]::Move($tmp,$StatusFile) }
        } catch { Warn-Once 'Live status snapshot (CSV logging continues)' }
    }
    # A stop request interrupts the sleep, not an in-progress sample or CSV write.
    $until = $timer.Elapsed.TotalSeconds + $IntervalSeconds
    while ($timer.Elapsed.TotalSeconds -lt $until) {
        if ($StopFile -and (Test-Path -LiteralPath $StopFile)) { break }
        if ($DurationSeconds -gt 0 -and $timer.Elapsed.TotalSeconds -ge $DurationSeconds) { break }
        Start-Sleep -Milliseconds 200
    }
}
