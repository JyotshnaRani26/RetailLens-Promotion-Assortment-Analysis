param([switch]$Setup,[switch]$Save,[switch]$Run)
$ErrorActionPreference='Stop'
$cred=Join-Path $env:LOCALAPPDATA 'RetailLens\retaillens_loader.dpapi'
$bin='C:\Program Files\PostgreSQL\19\bin\psql.exe'
$python=Join-Path $HOME 'anaconda3\envs\retaillens\python.exe'
$prior=$env:PGPASSWORD
$oldPath=$env:Path
try {
    if ($Setup) {
        & $bin -X -W -h 127.0.0.1 -p 5432 -U postgres -d retaillens -f (Join-Path $PSScriptRoot '..\sql\loader.sql')
        if ($LASTEXITCODE) { throw 'Setup failed. Do not repeat if the role exists.' }
    }
    if ($Setup -or $Save) {
        $secret=Read-Host 'Repeat new loader password for Windows storage' -AsSecureString
    } else {
        $secret=Get-Content -LiteralPath $cred -Raw | ConvertTo-SecureString
    }
    $env:PGPASSWORD=[Net.NetworkCredential]::new('', $secret).Password
    $env:Path="$(Join-Path $HOME 'anaconda3\envs\retaillens\Library\bin');$oldPath"
    & $bin -X -w -h 127.0.0.1 -p 5432 -U retaillens_loader -d retaillens -c 'select current_user'
    if ($LASTEXITCODE) {throw 'Login failed. Use -Save to retry storage.'}
    if ($Setup -or $Save) {
        $acl=Get-Acl -LiteralPath (Join-Path $env:LOCALAPPDATA 'RetailLens\retaillens_app.dpapi')
        if (!$acl.AreAccessRulesProtected) {throw 'Check application credential ACL'}
        [IO.File]::WriteAllText($cred,(ConvertFrom-SecureString $secret))
        Set-Acl -LiteralPath $cred -AclObject $acl
        Write-Output 'Loader verified and saved'
    }
    if ($Run) {
        & $python -E -s (Join-Path $PSScriptRoot 'pipeline.py')
        if ($LASTEXITCODE) {throw 'Pipeline failed'}
    }
} finally {
    $env:PGPASSWORD=$prior
    $env:Path=$oldPath
    if ($secret) {$secret.Dispose()}
}

