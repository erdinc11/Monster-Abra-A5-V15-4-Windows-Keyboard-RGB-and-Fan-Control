# Abra fan helper for Windows (port of abra-control-fan).
# Talks to the Tongfang/Uniwill EC through the ACPI WMI interface
# AcpiTest_MULong.GetSetULong (same EC mailbox protocol as \_SB.AMW0.WMBC):
#   read : Data = (0x100 << 32) | address        -> Return low byte = value
#   write: Data = (value << 16) | address
# Input : one JSON line on stdin  {"op":"status"|"mode"|"level", ...}
# Output: one JSON line on stdout {"ok":true,...} / {"ok":false,"error":"..."}
#
# -Serve keeps the process alive and answers one JSON line per request
# (used by the app so the 2-second temperature refresh is fast and no
# PowerShell window is started repeatedly). Without -Serve it handles a
# single request exactly like the Linux abra-control-fan helper.
param([switch]$Serve)
$ErrorActionPreference = 'Stop'

$FAN_MODE_ADDR = 1873        # 0x751
$CPU_TEMP_ADDR = 0x43E
$MODES = @{ auto = 0x00; turbo = 0x10; boost = 0x40 }
$COMM_FAILURE = [uint64]4290887166  # 0xFEFEFEFE
$script:EcObj = $null

function Get-EcObject {
    if ($script:EcObj) { return $script:EcObj }
    $obj = Get-CimInstance -Namespace root/wmi -ClassName AcpiTest_MULong -ErrorAction Stop |
        Select-Object -First 1
    if (-not $obj) { throw "AcpiTest_MULong WMI sinifi bulunamadi (desteklenmeyen EC)" }
    $script:EcObj = $obj
    return $obj
}

function EcCall($obj, [uint64]$data) {
    $r = Invoke-CimMethod -InputObject $obj -MethodName GetSetULong -Arguments @{ Data = $data } -ErrorAction Stop
    $ret = [uint64]$r.Return
    if (($ret -band [uint64]4294967295) -eq $COMM_FAILURE) { throw "EC iletisim hatasi (0xFEFEFEFE)" }
    return $ret
}

function EcRead($obj, [int]$address) {
    $data = [uint64](([uint64]0x100 -shl 32) -bor [uint64]$address)
    return [int]((EcCall $obj $data) -band 0xFF)
}

function EcWrite($obj, [int]$address, [int]$value) {
    $data = [uint64](([uint64]$value -shl 16) -bor [uint64]$address)
    [void](EcCall $obj $data)
}

function Set-FanMode($obj, [string]$mode) {
    if (-not $MODES.ContainsKey($mode)) { throw "Gecersiz fan modu" }
    $value = [int]$MODES[$mode]
    $script:WriteAndRead = {
        param([int]$target)
        $actual = $null
        for ($i = 0; $i -lt 3; $i++) {
            EcWrite $obj $FAN_MODE_ADDR $target
            Start-Sleep -Milliseconds 100
            $actual = EcRead $obj $FAN_MODE_ADDR
            if ($actual -eq $target) { return $actual }
        }
        return $actual
    }
    $actual = & $script:WriteAndRead $value
    if ($actual -ne $value -and $mode -eq 'boost') {
        $intermediate = & $script:WriteAndRead ([int]$MODES['turbo'])
        if ($intermediate -eq [int]$MODES['turbo']) { $actual = & $script:WriteAndRead $value }
    }
    if ($actual -ne $value -and $mode -eq 'auto') {
        $intermediate = & $script:WriteAndRead ([int]$MODES['turbo'])
        if ($intermediate -ne [int]$MODES['turbo']) {
            throw ("Fan modu sifirlanamadi: 0x{0:X}" -f $intermediate)
        }
        $actual = & $script:WriteAndRead $value
    }
    if ($actual -ne $value) { throw ("Fan modu dogrulanamadi: 0x{0:X}" -f $actual) }
    return $actual
}

function Set-FixedLevel($obj, [int]$level) {
    if ($level -lt 1 -or $level -gt 3) { throw "Bu bilgisayarda sabit fan seviyesi L1-L3 arasinda olmali" }
    $value = 0x80 + $level
    EcWrite $obj $FAN_MODE_ADDR $value
    $actual = EcRead $obj $FAN_MODE_ADDR
    if ($actual -ne $value) { throw ("Sabit fan seviyesi dogrulanamadi: 0x{0:X}" -f $actual) }
    return $actual
}

function Invoke-FanRequest([string]$line) {
    try {
        if (-not $line) { throw "Arguman kabul edilmiyor" }
        $req = $line | ConvertFrom-Json
        $obj = Get-EcObject
        $op = $req.op
        if ($op -eq 'status') {
            $cpu = EcRead $obj $CPU_TEMP_ADDR
            if ($cpu -le 0 -or $cpu -ge 110) { $cpu = $null }
            $mode = EcRead $obj $FAN_MODE_ADDR
            $fixed = $null
            if ($mode -ge 0x81 -and $mode -le 0x83) { $fixed = $mode - 0x80 }
            $resp = @{
                ok          = $true
                mode        = $mode
                fixed_level = $fixed
                cpu_fan_raw = (EcRead $obj 0x1804)
                gpu_fan_raw = (EcRead $obj 0x1809)
                cpu_temp    = $cpu
            }
        }
        elseif ($op -eq 'mode') {
            $resp = @{ ok = $true; mode = (Set-FanMode $obj ([string]$req.mode)) }
        }
        elseif ($op -eq 'level') {
            $resp = @{ ok = $true; mode = (Set-FixedLevel $obj ([int]$req.level)) }
        }
        else {
            throw "Izin verilmeyen fan islemi"
        }
        return ($resp | ConvertTo-Json -Compress)
    }
    catch {
        return (@{ ok = $false; error = $_.Exception.Message } | ConvertTo-Json -Compress)
    }
}

if ($Serve) {
    while ($true) {
        $line = [Console]::In.ReadLine()
        if ($null -eq $line) { break }
        if (-not $line.Trim()) { continue }
        Write-Output (Invoke-FanRequest $line)
        [Console]::Out.Flush()
    }
    exit 0
}

$line = [Console]::In.ReadLine()
$json = Invoke-FanRequest $line
Write-Output $json
try {
    if (($json | ConvertFrom-Json).ok) { exit 0 } else { exit 1 }
} catch { exit 1 }
