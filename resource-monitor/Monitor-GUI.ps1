# BeamGuessr Resource Monitor - Windows PowerShell 5.1 / WinForms.
# Local only. The separate worker preserves the command-line sampler's CSV schema.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
$script:worker = $null
$script:session = $null
$script:stopRequested = $false
$script:stopAt = $null
$script:closing = $false
$script:lastSample = 0
$script:started = $null
$script:sampler = Join-Path $PSScriptRoot 'Measure-BeamGuessr.ps1'
$script:configPath = Join-Path $PSScriptRoot 'config.json'
$script:defaultOutput = Join-Path $PSScriptRoot 'output'
$script:lastSnapshotAt=$null
$script:archive=$null

$form = New-Object Windows.Forms.Form
$form.Text = 'BeamGuessr Resource Monitor 1.1'
$form.StartPosition = 'CenterScreen'
$form.ClientSize = New-Object Drawing.Size(940,780)
$form.MinimumSize = New-Object Drawing.Size(940,810)
$form.Font = New-Object Drawing.Font('Segoe UI',10)
$form.AutoScaleMode = 'Dpi'
$form.BackColor = [Drawing.Color]::FromArgb(245,247,250)
function Add-Label($text,$x,$y,$w,$h) {
    $c = New-Object Windows.Forms.Label
    $c.Text=$text; $c.SetBounds($x,$y,$w,$h); $form.Controls.Add($c); return $c
}
function Add-Button($text,$x,$y,$w,$h) {
    $c = New-Object Windows.Forms.Button
    $c.Text=$text; $c.SetBounds($x,$y,$w,$h); $form.Controls.Add($c); return $c
}
function Add-TextBox($x,$y,$w,$h) {
    $c = New-Object Windows.Forms.TextBox
    $c.SetBounds($x,$y,$w,$h); $form.Controls.Add($c); return $c
}
$title = Add-Label 'BeamGuessr Resource Monitor' 20 14 850 36
$title.Font = New-Object Drawing.Font('Segoe UI',19,[Drawing.FontStyle]::Bold)
$null = Add-Label 'Record BeamNG and Earth resource usage while playing. All data stays on your computer.' 20 54 850 28
$null = Add-Label 'Output folder:' 20 93 150 24
$folder = Add-TextBox 175 89 590 30
$folder.Text = $script:defaultOutput
$folder.Anchor = 'Top, Left, Right'
$browse = Add-Button 'Browse...' 774 87 105 32
$browse.Anchor = 'Top, Right'
$null = Add-Label 'Sample interval:' 20 130 150 24
$interval = New-Object Windows.Forms.NumericUpDown
$interval.Minimum=2; $interval.Maximum=60; $interval.Value=5; $interval.SetBounds(175,127,68,28); $form.Controls.Add($interval)
$null = Add-Label 'seconds' 249 130 80 24
$network = New-Object Windows.Forms.CheckBox
$network.Text = 'Record network adapters (all apps)'; $network.Checked=$true; $network.SetBounds(345,127,500,28); $form.Controls.Add($network)
$null = Add-Label 'Extra process names:' 20 167 155 26
$extra = Add-TextBox 175 164 704 28
$extra.Anchor='Top, Left, Right'
$null = Add-Label 'Optional: comma-separated executable names. BeamNG and Earth are matched automatically.' 175 195 744 26
$autoZip = New-Object Windows.Forms.CheckBox
$autoZip.Text='Export report ZIP automatically on stop'; $autoZip.Checked=$true; $autoZip.SetBounds(20,220,365,25); $form.Controls.Add($autoZip)
$saveConfig = Add-Button 'Save configuration' 415 217 155 30
$openOutput = Add-Button 'Open output folder' 580 217 155 30
$resetOutput = Add-Button 'Default output' 745 217 175 30
$start = Add-Button 'Start recording' 20 257 170 40
$start.BackColor = [Drawing.Color]::FromArgb(225,120,45)
$start.FlatStyle = 'Flat'
$start.Font = New-Object Drawing.Font('Segoe UI',11,[Drawing.FontStyle]::Bold)
$stop = Add-Button 'Stop recording' 200 257 145 40
$open = Add-Button 'Open session folder' 355 257 170 40
$zipButton = Add-Button 'Save report ZIP...' 535 257 160 40
$stop.Enabled=$false; $open.Enabled=$false; $zipButton.Enabled=$false
$status = Add-Label 'Ready - start recording before launching BeamGuessr.' 20 308 900 27
$status.Font = New-Object Drawing.Font('Segoe UI',11,[Drawing.FontStyle]::Bold)
$status.Anchor='Top, Left, Right'
$systemLabel = Add-Label 'System RAM: --   |   Samples: 0   |   Elapsed: 00:00:00' 20 339 900 27
$systemLabel.Anchor='Top, Left, Right'
$list = New-Object Windows.Forms.ListView
$list.View='Details'; $list.FullRowSelect=$true; $list.GridLines=$true; $list.HideSelection=$false
$list.SetBounds(20,435,900,220); $list.Anchor='Top, Bottom, Left, Right'
foreach ($col in @(@('Process',205),@('PID',70),@('RAM MiB',125),@('Private MiB',125),@('CPU % machine',135),@('Faults/s',105))) { [void]$list.Columns.Add([string]$col[0],[int]$col[1]) }
$form.Controls.Add($list)
$memoryLabel = Add-Label 'Commit: -- | Page reads/s: -- | Pages in/s: -- | Pagefile: --' 20 369 900 27
$diskLabel = Add-Label 'Disk latency: -- | Disk throughput: -- | CPU: -- | Busiest logical CPU: --' 20 398 900 28
$memoryLabel.Anchor='Top, Left, Right'; $diskLabel.Anchor='Top, Left, Right'
$netLabel = Add-Label 'Network: awaiting samples (whole-interface traffic only).' 20 665 900 49
$netLabel.Anchor='Bottom, Left, Right'
$netLabel.AutoEllipsis=$true
$hint = Add-Label 'After the game, stop recording and save a report ZIP. Send it with the BeamGuessr loading profiler report.' 20 725 900 40
$hint.Anchor='Bottom, Left, Right'

function Quote-Literal([string]$value) { return "'" + $value.Replace("'","''") + "'" }
function Format-Number($value,[string]$format='N1') { if ($null -eq $value -or ($value -is [string] -and $value.Length -eq 0)) { return '--' }; return ([double]$value).ToString($format) }
function Resolve-Output([string]$path) {
    if ([string]::IsNullOrWhiteSpace($path)) { throw 'Choose an output folder.' }
    if (-not [IO.Path]::IsPathRooted($path)) { $path=Join-Path $PSScriptRoot $path }
    return [IO.Path]::GetFullPath($path)
}
function Save-Config {
    $resolved=Resolve-Output ($folder.Text.Trim())
    $stored=if ($resolved -eq $script:defaultOutput) { 'output' } else { $resolved }
    $cfg=[ordered]@{output_folder=$stored;interval_seconds=[int]$interval.Value;include_network=[bool]$network.Checked;additional_process_names=$extra.Text;auto_export=[bool]$autoZip.Checked}
    $cfg | ConvertTo-Json | Set-Content -LiteralPath $script:configPath -Encoding UTF8
}
function Load-Config {
    if (-not (Test-Path -LiteralPath $script:configPath)) { return }
    try {
        $cfg=Get-Content -LiteralPath $script:configPath -Raw | ConvertFrom-Json
        if ($cfg.output_folder) { $folder.Text=Resolve-Output ([string]$cfg.output_folder) }
        if ($null -ne $cfg.interval_seconds) { $interval.Value=[Math]::Max(2,[Math]::Min(60,[int]$cfg.interval_seconds)) }
        if ($cfg.include_network -is [bool]) { $network.Checked=$cfg.include_network }
        if ($cfg.auto_export -is [bool]) { $autoZip.Checked=$cfg.auto_export }
        $extra.Text=[string]$cfg.additional_process_names
    } catch { $status.Text='Could not read config.json; using defaults.' }
}
function Export-Report([string]$destination) {
    $files=@(Get-ChildItem -LiteralPath $script:session -File -Filter '*.csv' | Where-Object { $_.Name -in @('processes.csv','system.csv','network-interfaces.csv','disks.csv','cpu-logical.csv') } | ForEach-Object { $_.FullName })
    if ($files.Count -eq 0) { throw 'No CSV samples were recorded.' }
    Compress-Archive -LiteralPath $files -DestinationPath $destination -Force
    $script:archive=$destination
}
$saveConfig.Add_Click({ try { Save-Config; $status.Text='Configuration saved.' } catch { [void][Windows.Forms.MessageBox]::Show($form,$_.Exception.Message,'Could not save configuration','OK','Warning') } })
$resetOutput.Add_Click({ $folder.Text=$script:defaultOutput })
$openOutput.Add_Click({ try { if ([string]::IsNullOrWhiteSpace($folder.Text)) { throw 'Choose an output folder.' }; $root=(Resolve-Output ($folder.Text.Trim())); [void](New-Item -ItemType Directory -Path $root -Force); Invoke-Item -LiteralPath $root } catch { [void][Windows.Forms.MessageBox]::Show($form,$_.Exception.Message,'Output folder','OK','Warning') } })
Load-Config
function Set-Running([bool]$running) {
    $start.Enabled=-not $running; $stop.Enabled=$running
    foreach ($c in @($folder,$browse,$interval,$network,$extra,$autoZip,$saveConfig,$resetOutput)) { $c.Enabled=-not $running }
    $open.Enabled=($null -ne $script:session)
    $zipButton.Enabled=(-not $running -and $null -ne $script:session -and (Test-Path -LiteralPath (Join-Path $script:session 'system.csv')))
}
function Request-Stop {
    if ($null -eq $script:worker -or $script:worker.HasExited) { return }
    if (-not $script:stopRequested) {
        New-Item -ItemType File -Path (Join-Path $script:session 'stop.request') -Force | Out-Null
        $script:stopRequested=$true; $script:stopAt=[DateTime]::UtcNow
        $status.Text='Stopping after the current sample finishes...'
        $stop.Enabled=$false
    }
}
$browse.Add_Click({
    $dialog = New-Object Windows.Forms.FolderBrowserDialog
    $dialog.Description='Choose where diagnostic sessions will be saved.'
    if (Test-Path -LiteralPath $folder.Text -PathType Container) { $dialog.SelectedPath=$folder.Text }
    if ($dialog.ShowDialog($form) -eq 'OK') { $folder.Text=$dialog.SelectedPath }
    $dialog.Dispose()
})
$start.Add_Click({
    try {
        if (-not (Test-Path -LiteralPath $script:sampler -PathType Leaf)) { throw 'Measure-BeamGuessr.ps1 is missing. Extract the entire ZIP first.' }
        if ([string]::IsNullOrWhiteSpace($folder.Text)) { throw 'Choose an output folder.' }
        $root=(Resolve-Output ($folder.Text.Trim()))
        $folder.Text=$root
        try { Save-Config } catch { [void][Windows.Forms.MessageBox]::Show($form,'Recording can continue, but config.json could not be saved.','Configuration','OK','Warning') }
        $script:archive=$null; $script:lastSnapshotAt=[DateTime]::UtcNow
        $script:session=Join-Path $root ('session-' + [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss') + '-' + [Guid]::NewGuid().ToString('N').Substring(0,6))
        New-Item -ItemType Directory -Path $script:session -Force | Out-Null
        $command='& '+(Quote-Literal $script:sampler)+' -IntervalSeconds '+[int]$interval.Value+' -OutputDirectory '+(Quote-Literal $script:session)+' -StopFile '+(Quote-Literal (Join-Path $script:session 'stop.request'))+' -StatusFile '+(Quote-Literal (Join-Path $script:session 'live-status.json'))
        if ($network.Checked) { $command+=' -IncludeNetwork' }
        $names=@($extra.Text.Split(',') | ForEach-Object { $_.Trim() -replace '\.exe$','' } | Where-Object { $_ })
        if ($names.Count -gt 0) { $command+=' -AdditionalProcessNames @('+(($names | ForEach-Object { Quote-Literal $_ }) -join ',')+')' }
        $command='try { '+$command+'; exit 0 } catch { [Console]::Error.WriteLine($_.ToString()); exit 1 }'
        $encoded=[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($command))
        $script:worker=Start-Process -FilePath (Join-Path $PSHOME 'powershell.exe') -ArgumentList @('-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','RemoteSigned','-EncodedCommand',$encoded) -WindowStyle Hidden -RedirectStandardOutput (Join-Path $script:session 'worker-output.log') -RedirectStandardError (Join-Path $script:session 'worker-errors.log') -PassThru
        $script:stopRequested=$false; $script:stopAt=$null; $script:lastSample=0; $script:started=[DateTime]::UtcNow
        $stop.Text='Stop recording'; $list.Items.Clear(); $systemLabel.Text='Waiting for first sample...'; $netLabel.Text='Network: waiting for samples.'
        $memoryLabel.Text='Commit and paging: awaiting samples.'; $diskLabel.Text='Disk and CPU: awaiting samples.'
        $status.Text='Recording - waiting for first sample...'; Set-Running $true
    } catch {
        $status.Text='Unable to start recording.'; Set-Running $false
        [void][Windows.Forms.MessageBox]::Show($form,$_.Exception.Message,'Start failed','OK','Error')
    }
})
$stop.Add_Click({
    try {
        if ($script:stopRequested) {
            if ([Windows.Forms.MessageBox]::Show($form,'The worker has not stopped. Force it to exit? The last sample could be incomplete.','Force stop','YesNo','Warning') -eq 'Yes') { if (-not $script:worker.HasExited) { $script:worker.Kill() } }
        } else { Request-Stop }
    } catch { [void][Windows.Forms.MessageBox]::Show($form,$_.Exception.Message,'Stop failed','OK','Error') }
})
$open.Add_Click({ if ($script:session -and (Test-Path -LiteralPath $script:session)) { Invoke-Item -LiteralPath $script:session } })
$zipButton.Add_Click({
    try {
        $dialog=New-Object Windows.Forms.SaveFileDialog
        $dialog.Filter='ZIP archive (*.zip)|*.zip'; $dialog.DefaultExt='zip'; $dialog.AddExtension=$true; $dialog.OverwritePrompt=$true
        $dialog.InitialDirectory=Split-Path -Parent $script:session; $dialog.FileName=(Split-Path -Leaf $script:session)+'.zip'
        if ($dialog.ShowDialog($form) -eq 'OK') {
            Export-Report $dialog.FileName
            $status.Text='Report ZIP saved. Ready to share with the profiler report.'
        }
        $dialog.Dispose()
    } catch { [void][Windows.Forms.MessageBox]::Show($form,$_.Exception.Message,'Export failed','OK','Error') }
})
$timer=New-Object Windows.Forms.Timer
$timer.Interval=1000
$timer.Add_Tick({
    if ($null -eq $script:worker) { return }
    if ($script:worker.HasExited) {
        $code=$script:worker.ExitCode; $script:worker.Dispose(); $script:worker=$null
        $stop.Text='Stop recording'; Set-Running $false
        if ($code -eq 0) {
            $status.Text='Recording stopped. Save report ZIP or open the session folder.'
            if ($autoZip.Checked -and (Test-Path -LiteralPath (Join-Path $script:session 'system.csv'))) {
                try { Export-Report ($script:session+'.zip'); $status.Text='Recording stopped. Report ZIP saved in output folder.' }
                catch { $status.Text='Recording saved; automatic ZIP failed. Use Save report ZIP.' }
            }
        }
        else { $status.Text="Worker exited (code $code). Check worker-errors.log in the session folder." }
        if ($script:closing) { $form.Close() }
        return
    }
    if ($script:stopRequested -and ([DateTime]::UtcNow-$script:stopAt).TotalSeconds -gt 15) { $stop.Text='Force stop...'; $stop.Enabled=$true }
    $path=Join-Path $script:session 'live-status.json'
    $s=$null
    if (Test-Path -LiteralPath $path) { try { $s=Get-Content -LiteralPath $path -Raw | ConvertFrom-Json } catch { } }
    if ($null -eq $s -or [int]$s.sample_count -eq $script:lastSample) {
        if (-not $script:stopRequested -and $script:lastSnapshotAt -and ([DateTime]::UtcNow-$script:lastSnapshotAt).TotalSeconds -gt [Math]::Max(20,3*[int]$interval.Value)) { $status.Text='Recording - live readings stale; check worker log if this persists.' }
        return
    }
    $script:lastSnapshotAt=[DateTime]::UtcNow
    $script:lastSample=[int]$s.sample_count
    $list.BeginUpdate()
    try {
        $list.Items.Clear()
        foreach ($p in @($s.processes)) {
            if ($null -eq $p) { continue }
            $item=New-Object Windows.Forms.ListViewItem([string]$p.process)
            foreach ($v in @([string]$p.pid,(Format-Number $p.working_set_MiB),(Format-Number $p.private_MiB),(Format-Number $p.cpu_percent_machine),(Format-Number $p.page_faults_per_s))) { [void]$item.SubItems.Add($v) }
            [void]$list.Items.Add($item)
        }
    } finally { $list.EndUpdate() }
    $elapsed=[TimeSpan]::FromSeconds([double]$s.elapsed_seconds)
    $free=if ($null -eq $s.system.free_physical_MiB) {'--'} else { Format-Number ($s.system.free_physical_MiB/1024) }
    $total=if ($null -eq $s.system.total_physical_MiB) {'--'} else { Format-Number ($s.system.total_physical_MiB/1024) }
    $systemLabel.Text='System RAM free: '+$free+' / '+$total+' GiB   |   Samples: '+$s.sample_count+'   |   Elapsed: '+$elapsed.ToString('hh\:mm\:ss')
    $memoryLabel.Text='Commit: '+(Format-Number $s.system.commit_percent)+'% | Page reads/s: '+(Format-Number $s.system.page_reads_per_s)+' | Pages in/s: '+(Format-Number $s.system.pages_input_per_s)+' | Pagefile: '+(Format-Number $s.system.pagefile_usage_percent)+'%'
    $disk=@($s.disks | Where-Object { $_.disk -eq '_Total' } | Select-Object -First 1)[0]
    $busy=@($s.cores | Where-Object { $null -ne $_.cpu_percent } | Sort-Object cpu_percent -Descending | Select-Object -First 1)[0]
    $diskLabel.Text='Disk R/W: '+(Format-Number $disk.read_latency_ms)+' / '+(Format-Number $disk.write_latency_ms)+' ms | '+(Format-Number $disk.read_MiB_per_s)+' / '+(Format-Number $disk.write_MiB_per_s)+' MiB/s | CPU: '+(Format-Number $s.system.cpu_percent)+'% | Busiest logical CPU: '+(Format-Number $busy.cpu_percent)+'%'
    if (-not $script:stopRequested) {
        if ($s.system.matched_processes -eq 0) { $status.Text='Recording - waiting for BeamNG / Earth processes.' }
        else { $status.Text='Recording - '+$s.system.matched_processes+' matching process(es).' }
    }
    if (-not $network.Checked) { $netLabel.Text='Network monitoring disabled.' }
    elseif ($s.network_warning) { $netLabel.Text=[string]$s.network_warning }
    else {
        $rates=@($s.network | Where-Object { $null -ne $_ } | ForEach-Object { '#'+$_.interface_id+': RX '+(Format-Number $_.received_MiB_per_s 'N3')+' / TX '+(Format-Number $_.sent_MiB_per_s 'N3') })
        if ($rates.Count -gt 0) { $netLabel.Text='Network (MiB/s, all apps, per adapter): '+($rates -join '   | ') }
        else { $netLabel.Text='Network: no adapter readings available.' }
    }
})
$form.Add_FormClosing({ param($sender,$eventArgs)
    if ($null -ne $script:worker -and -not $script:worker.HasExited) {
        $eventArgs.Cancel=$true
        if ([Windows.Forms.MessageBox]::Show($form,'Stop recording and close after the current sample?','Recording active','YesNo','Question') -eq 'Yes') {
            try { $script:closing=$true; Request-Stop } catch { $script:closing=$false; [void][Windows.Forms.MessageBox]::Show($form,$_.Exception.Message,'Stop failed','OK','Error') }
        }
    }
})
$timer.Start()
[void]$form.ShowDialog()
$timer.Stop(); $timer.Dispose(); $form.Dispose()
