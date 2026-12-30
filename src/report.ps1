param([Parameter(Mandatory)][ValidateSet('verify','3','4','5','6','7','reach')][string]$Phase)
$ErrorActionPreference='Stop'
$entry=@{'verify'='reporting.py';'3'='commercial.py';'4'='promotions.py';'5'='campaigns.py';'6'='assortment.py';'7'='dashboard.py';'reach'='verify_reach.py'}
$prior=$env:PGPASSWORD
$old=$env:Path
try {
    $secure=Get-Content -LiteralPath "$env:LOCALAPPDATA\RetailLens\retaillens_app.dpapi" -Raw | ConvertTo-SecureString
    $env:PGPASSWORD=[Net.NetworkCredential]::new('', $secure).Password
    $env:Path="$HOME\anaconda3\envs\retaillens\Library\bin;$old"
    & "$HOME\anaconda3\envs\retaillens\python.exe" -E -s -u (Join-Path $PSScriptRoot $entry[$Phase])
    if ($LASTEXITCODE) {throw 'Reporting check failed'}
} finally {
    $env:PGPASSWORD=$prior
    $env:Path=$old
    if ($secure) {$secure.Dispose()}
}
