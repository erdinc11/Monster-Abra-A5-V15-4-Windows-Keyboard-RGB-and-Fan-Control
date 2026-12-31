# Abra Kontrol (Windows) kurulum - masaustu + baslat menusu kisayolu,
# tepsi destegi icin pystray/Pillow (varsa) kurar. Klavye ve fan
# denetimi yalnizca Windows'un kendi araclarini kullanir (ek surucu yok).
$ErrorActionPreference = 'Stop'
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) {
    # Windows python launcher
    $pyw = (Get-Command py -ErrorAction SilentlyContinue).Source
    if ($pyw) { $py = $pyw }
}
if (-not $py) { throw "Python bulunamadi. python.org adresinden Python 3 kurup tekrar deneyin." }

Write-Host "Python: $py"
# Arayuz (customtkinter) ve tepsi (pystray) bagimliliklari.
try {
    & $py -m pip install --user customtkinter pystray pillow | Out-Null
    Write-Host "Arayuz ve tepsi bagimliliklari kuruldu."
} catch {
    Write-Warning "Bagimliliklar kurulamadi. Elle: pip install customtkinter pystray pillow"
}

$ws = New-Object -ComObject WScript.Shell
$target = Join-Path $dir 'abra_control_win.py'
$pythonw = Join-Path (Split-Path $py) 'pythonw.exe'
if (-not (Test-Path $pythonw)) { $pythonw = $py }
foreach ($loc in @(
    [Environment]::GetFolderPath('Desktop'),
    [Environment]::GetFolderPath('Programs')
)) {
    $lnk = $ws.CreateShortcut((Join-Path $loc 'Abra Kontrol.lnk'))
    $lnk.TargetPath = $pythonw
    $lnk.Arguments = "`"$target`""
    $lnk.WorkingDirectory = $dir
    $lnk.IconLocation = "$pythonw,0"
    $lnk.Save()
    Write-Host "Kisayol: $(Join-Path $loc 'Abra Kontrol.lnk')"
}
Write-Host "Kurulum tamam. 'Abra Kontrol' kisayolundan acabilirsiniz."
