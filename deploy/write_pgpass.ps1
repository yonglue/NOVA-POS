# Escribe el archivo .pgpass temporal sin romper contraseñas con &, %, etc.
# Lo llama deploy\post_install.bat con PG_PASS y PGPASS_FILE en el entorno.
param(
    [string]$Path = $env:PGPASS_FILE,
    [string]$Password = $env:PG_PASS
)

$ErrorActionPreference = "Stop"

if (-not $Path) { throw "PGPASS_FILE no está definido." }
if (-not $Password) { throw "PG_PASS no está definido." }

$escaped = $Password.Replace('\', '\\').Replace(':', '\:')
$content = "localhost:5432:*:postgres:$escaped`r`n"

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($Path, $content, $utf8NoBom)
