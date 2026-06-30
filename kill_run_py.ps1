$procs = Get-WmiObject Win32_Process | Where-Object { $_.CommandLine -match 'run\.py' }
foreach ($p in $procs) {
    Write-Host "Killing PID: $($p.ProcessId)"
    Stop-Process -Id $p.ProcessId -Force
}
