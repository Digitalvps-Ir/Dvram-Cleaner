param(
 [Parameter(Mandatory=$true)][string]$RunDirectory,
 [Parameter(Mandatory=$true)][string]$ExpectedSSID,
 [Parameter(Mandatory=$true)][ValidatePattern('^([0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}$')][string]$ExpectedBSSID,
 [Parameter(Mandatory=$true)][System.Net.IPAddress]$ClientIPv4,
 [Parameter(Mandatory=$true)][System.Net.IPAddress]$RouterIPv4,
 [string]$InterfaceAlias='Wi-Fi'
)
$ErrorActionPreference = 'Stop'
if ($ClientIPv4.AddressFamily -ne [System.Net.Sockets.AddressFamily]::InterNetwork -or $RouterIPv4.AddressFamily -ne [System.Net.Sockets.AddressFamily]::InterNetwork) { throw 'IPv4 only' }
$runRoot = [IO.Path]::GetFullPath($RunDirectory)
$allowedRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot 'pktmon-runs')) + [IO.Path]::DirectorySeparatorChar
if (-not $runRoot.StartsWith($allowedRoot, [StringComparison]::OrdinalIgnoreCase) -or -not (Test-Path -LiteralPath $runRoot -PathType Container)) { throw 'Unexpected output directory' }
$pktmon = Join-Path $env:SystemRoot 'System32/pktmon.exe'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
$admin = $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
$filterName = 'DVX28_' + [Guid]::NewGuid().ToString('N').Substring(0,12)
$etl = Join-Path $runRoot 'x28-icmp.etl'
$started = $false
$filterAdded = $false
$outcome = [ordered]@{ administrator=$admin; started_utc=[DateTime]::UtcNow.ToString('o'); capture_started=$false; capture_stopped=$false; filter_removed=$false; limit_seconds=180; max_file_mib=512; packet_bytes=96 }
function Invoke-PktMon([string[]]$Arguments) {
    $output = (& $pktmon @Arguments 2>&1 | Out-String)
    $returnCode = $LASTEXITCODE
    Add-Content -LiteralPath (Join-Path $runRoot 'worker.log') -Value (($Arguments -join ' ') + "`r`n" + $output)
    if ($returnCode -ne 0) { throw "PktMon command failed ($returnCode): $($Arguments -join ' ')" }
    return $output
}
try {
    if (-not $admin) { throw 'Administrator token not obtained' }
    $status = Invoke-PktMon @('status')
    if ($status -notmatch '(?i)not running|stopped') { throw 'A capture may already exist; refusing to alter it' }
    $filters = Invoke-PktMon @('filter','list')
    if ($filters -notmatch '(?i)no[^\r\n]*filters' -and $filters -notmatch '(?is)^\s*Packet Filters:\s*None\s*$') { throw 'Existing or unrecognized filters; refusing to modify them' }
    $outcome['ready'] = $true
    $outcome | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $runRoot 'ready.json') -Encoding UTF8
    $waitUntil = [DateTime]::UtcNow.AddSeconds(240)
    while (-not (Test-Path -LiteralPath (Join-Path $runRoot 'start.trigger'))) {
        if ([DateTime]::UtcNow -gt $waitUntil) { throw 'Start trigger timed out; no capture started' }
        Start-Sleep -Milliseconds 250
    }
    $wlan = (& netsh wlan show interfaces | Out-String)
    if ($wlan -notmatch ('(?m)^\s*SSID\s*:\s*'+[regex]::Escape($ExpectedSSID)+'\s*$') -or $wlan -notmatch ('(?im)^\s*AP BSSID\s*:\s*'+[regex]::Escape($ExpectedBSSID)+'\s*$')) { throw 'Unexpected Wi-Fi association' }
    $ip = Get-NetIPAddress -InterfaceAlias $InterfaceAlias -AddressFamily IPv4
    if ($ClientIPv4.ToString() -notin $ip.IPAddress) { throw 'Unexpected client source address' }
    Invoke-PktMon @('filter','add',$filterName,'-i',$ClientIPv4.ToString(),$RouterIPv4.ToString(),'-t','ICMP') | Out-Null
    $filterAdded = $true
    Invoke-PktMon @('list') | Set-Content -LiteralPath (Join-Path $runRoot 'components.txt') -Encoding UTF8
    # This Windows build uses 16 MiB per-CPU ETW buffers (384 MiB total).
    # A circular file smaller than a buffer discarded most CPUs even with
    # EventsLost=0. The bounded 512 MiB ceiling preserves this short trace.
    Invoke-PktMon @('start','--capture','--comp','all','--pkt-size','96','--file-name',$etl,'--file-size','512','--log-mode','circular') | Out-Null
    $started = $true
    $outcome['capture_started'] = $true
    $outcome | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $runRoot 'capturing.json') -Encoding UTF8
    $stopAt = [DateTime]::UtcNow.AddSeconds(180)
    while ([DateTime]::UtcNow -lt $stopAt -and -not (Test-Path -LiteralPath (Join-Path $runRoot 'stop.trigger'))) { Start-Sleep -Milliseconds 250 }
} catch {
    $outcome['error'] = $_.Exception.Message
} finally {
    if ($started) {
        try { Invoke-PktMon @('stop') | Out-Null; $outcome['capture_stopped'] = $true } catch { $outcome['stop_error'] = $_.Exception.Message }
    }
    if ($filterAdded) {
        try {
            # This older PktMon removes all filters. Only remove if our single
            # filter is still the entire set; never remove another user's set.
            $currentFilters = Invoke-PktMon @('filter','list')
            $rows = @($currentFilters -split "`r?`n" | Where-Object { $_ -match '^\s*\d+\s+' })
            if ($currentFilters.Contains($filterName) -and $rows.Count -eq 1) {
                Invoke-PktMon @('filter','remove') | Out-Null
                $outcome['filter_removed'] = $true
            } else { $outcome['filter_cleanup_note'] = 'Filter set changed or was unrecognized; no blanket removal attempted' }
        } catch { $outcome['filter_error'] = $_.Exception.Message }
    }
    if ($outcome['capture_stopped']) {
        try { Invoke-PktMon @('etl2txt',$etl,'--out',(Join-Path $runRoot 'x28-icmp.txt')) | Out-Null } catch { $outcome['conversion_error'] = $_.Exception.Message }
    }
    $outcome['finished_utc'] = [DateTime]::UtcNow.ToString('o')
    $outcome | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $runRoot 'result.json') -Encoding UTF8
}
