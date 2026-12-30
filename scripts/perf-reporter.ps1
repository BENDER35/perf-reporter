# Windows PowerShell launcher
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = Join-Path $ScriptDir ".."
$Py = if ($env:PYTHON) { $env:PYTHON } else { "python" }
& $Py (Join-Path $RootDir "src\perf_reporter.py") @args
exit $LASTEXITCODE
