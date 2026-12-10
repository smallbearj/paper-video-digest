# 毎日のタスクを登録する(Windowsタスクスケジューラ)。1回だけ実行: powershell -ExecutionPolicy Bypass -File pipeline\install_task.ps1 [-Time 05:30]
param([string]$Time = "05:30")
$root = Split-Path -Parent $PSScriptRoot
$py = (Get-Command python).Source
$act = New-ScheduledTaskAction -Execute $py -Argument "`"$root\pipeline\daily.py`"" -WorkingDirectory $root
$trg = @((New-ScheduledTaskTrigger -Daily -At $Time), (New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME))
$set = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 8) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 10) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "PaperVideoDigest" -Action $act -Trigger $trg -Settings $set -Description "人事経済学の論文解説動画を毎日生成してメール送信" -Force | Out-Null
powercfg /setacvalueindex SCHEME_CURRENT SUB_SLEEP RTCWAKE 1 | Out-Null; powercfg /setactive SCHEME_CURRENT | Out-Null
Write-Host "登録しました: PaperVideoDigest 毎日 $Time (PCがオン/スリープ復帰可能で、ログオン中に実行。逃した場合は起動後すぐ実行)"

# 毎日の継続調査(動画づくりのノウハウ集を更新)。動画生成の前に実行する
$act2 = New-ScheduledTaskAction -Execute $py -Argument "`"$root\pipeline\learn.py`"" -WorkingDirectory $root
$trg2 = @((New-ScheduledTaskTrigger -Daily -At "03:00"), (New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME))
$set2 = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 3) -RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 15) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "PaperVideoLearn" -Action $act2 -Trigger $trg2 -Settings $set2 -Description "解説動画づくりの毎日の調査(ノウハウ集の更新)" -Force | Out-Null
Write-Host "登録しました: PaperVideoLearn 毎日 03:00"
