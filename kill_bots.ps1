$processes = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*run.py*" }
foreach ($p in $processes) {
    Stop-Process -Id $p.ProcessId -Force
}
