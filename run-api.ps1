param(
    [int]$Port = 8000,
    [switch]$NoReload
)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$env:PYTHONPATH = "$root\backend;$root"

$uvicornArgs = @("-m", "uvicorn", "app.main:app", "--port", "$Port")
if (-not $NoReload) {
    $uvicornArgs += "--reload"
}

& "$root\.venv\Scripts\python.exe" @uvicornArgs
