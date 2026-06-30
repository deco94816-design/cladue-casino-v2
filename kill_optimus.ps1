$procs = Get-WmiObject Win32_Process | Where-Object { $_.CommandLine -match 'optimus' -or $_.CommandLine -match 'run\.py' }
foreach ($p in $procs) {
    Write-Host "Killing PID: $($p.ProcessId) - $($p.CommandLine)"
    Stop-Process -Id $p.ProcessId -Force
}
