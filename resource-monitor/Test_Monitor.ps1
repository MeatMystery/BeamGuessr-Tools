# Offline parser and synthetic counter checks. Run with Windows PowerShell 5.1.
$ErrorActionPreference='Stop'
$workerAst=$null
foreach ($file in @('Measure-BeamGuessr.ps1','Monitor-GUI.ps1','Test_Monitor.ps1')) {
    $tokens=$null; $errors=$null
    $ast=[System.Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot $file),[ref]$tokens,[ref]$errors)
    if (@($errors).Count -gt 0) { throw (($errors | ForEach-Object Message) -join [Environment]::NewLine) }
    if ($file -eq 'Measure-BeamGuessr.ps1') { $workerAst=$ast }
    Write-Host "PASS: $file parses"
}
# Extract only pure counter helpers; do not start the sampler.
foreach ($name in @('Disk-Latency','Counter-Value')) {
    $node=$workerAst.Find({param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq $name},$true)
    if ($null -eq $node) { throw "Missing helper: $name" }
    . ([scriptblock]::Create($node.Extent.Text))
}
$old=[pscustomobject]@{AvgDisksecPerRead=100000;AvgDisksecPerRead_Base=100;Frequency_PerfTime=1000000}
$new=[pscustomobject]@{AvgDisksecPerRead=120000;AvgDisksecPerRead_Base=104;Frequency_PerfTime=1000000}
if ((Disk-Latency $old $new 'AvgDisksecPerRead') -ne 5) { throw 'Expected 5 ms' }
if ($null -ne (Disk-Latency $null $new 'AvgDisksecPerRead')) { throw 'First sample must be blank' }
if ($null -ne (Disk-Latency $new $new 'AvgDisksecPerRead')) { throw 'No operations must be blank' }
if ($null -ne (Disk-Latency $new $old 'AvgDisksecPerRead')) { throw 'Reset counter must be blank' }
if ((Counter-Value ([pscustomobject]@{Bytes=2097152}) 'Bytes' 1MB) -ne 2) { throw 'Byte conversion failed' }
if ($null -ne (Counter-Value ([pscustomobject]@{}) 'Missing')) { throw 'Missing counter must be blank' }
Write-Host 'PASS: synthetic counter checks'
Write-Host 'Next: launch Start_Monitor.bat and record for 30 seconds to verify Windows providers and automatic ZIP.'
