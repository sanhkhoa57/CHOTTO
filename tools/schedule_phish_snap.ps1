<#
.SYNOPSIS
  Đăng ký (hoặc gỡ) tác vụ chụp trang lừa đảo NGAY khi tên miền vừa lên feed (cho model ngữ nghĩa Tầng 4).

.DESCRIPTION
  Chạy `tools/collect_pages.py snap-phish` mỗi 30 phút, lệch 10 phút sau tác vụ CHOTTO-ZeroDay-Collect,
  đọc tên miền mới trong 1 giờ gần nhất từ .zero-day\zero_day.sqlite3. Trang lừa đảo thường chỉ sống vài giờ.
  Chạy cho user hiện tại, không cần Administrator. Không đụng tới tác vụ zero-day.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tools\schedule_phish_snap.ps1 -Store "P:\TDTT PRj\chotto_pages\pages.sqlite3"
  powershell -ExecutionPolicy Bypass -File tools\schedule_phish_snap.ps1 -Status
  powershell -ExecutionPolicy Bypass -File tools\schedule_phish_snap.ps1 -Remove
#>
[CmdletBinding()]
param(
    [switch]$Remove,
    [switch]$Status,
    [string]$Store = '',
    [int]$IntervalMinutes = 30,
    [double]$SinceHours = 1.0,
    [string]$TaskName = 'CHOTTO-PhishSnap'
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$script = Join-Path $repo 'tools\collect_pages.py'
$db = Join-Path $repo '.zero-day\zero_day.sqlite3'
if (-not $Store) { $Store = Join-Path $repo 'data\pages.sqlite3' }
$log = Join-Path (Split-Path -Parent $Store) 'snap_phish_task.log'

if ($Remove) {
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "Đã gỡ tác vụ $TaskName (dữ liệu được giữ nguyên)."
    } else { Write-Host "Không có tác vụ $TaskName." }
    return
}
if ($Status) {
    $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if (-not $task) { Write-Host "Chưa đăng ký tác vụ $TaskName."; return }
    $info = Get-ScheduledTaskInfo -TaskName $TaskName
    Write-Host "Trạng thái: $($task.State); lần chạy cuối: $($info.LastRunTime); kết quả: $($info.LastTaskResult); lần kế: $($info.NextRunTime)"
    if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log -Tail 8 -Encoding UTF8 }
    return
}

$python = $null
foreach ($name in 'pythonw.exe', 'python.exe') {
    $cmd = Get-Command $name -ErrorAction SilentlyContinue | Where-Object { $_.Source -notlike '*\WindowsApps\*' } | Select-Object -First 1
    if ($cmd) { $python = $cmd.Source; break }
}
if (-not $python) { throw 'Không tìm thấy Python (pythonw.exe/python.exe) trong PATH.' }
if (-not (Test-Path -LiteralPath $db)) { throw "Chưa có ${db}: hãy đăng ký tools\schedule_zero_day.ps1 trước." }

$arguments = '"{0}" --store "{1}" --log "{2}" snap-phish --db "{3}" --since-hours {4} --timeout 8' -f $script, $Store, $log, $db, $SinceHours
$action = New-ScheduledTaskAction -Execute $python -Argument $arguments -WorkingDirectory $repo
$start = (Get-Date).AddMinutes(10)
$trigger = New-ScheduledTaskTrigger -Once -At $start -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 25)
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Write-Host "Đã đăng ký ${TaskName}: mỗi $IntervalMinutes phút từ $start. Log: $log"
