param([switch]$Save)
$ErrorActionPreference = 'Stop'
$path = Join-Path $env:LOCALAPPDATA 'RetailLens\retaillens_app.dpapi'
$python = Join-Path $HOME 'anaconda3\envs\retaillens\python.exe'
$lib = Join-Path $HOME 'anaconda3\envs\retaillens\Library\bin'
$oldPath = $env:Path
$prior = $env:PGPASSWORD
try {
    if ($Save) {
        $secret = Read-Host 'Password for retaillens_app (not postgres)' -AsSecureString
    } else {
        $secret = Get-Content -LiteralPath $path -Raw | ConvertTo-SecureString
    }
    $env:Path = "$lib;$oldPath"
    $env:PGPASSWORD = [System.Net.NetworkCredential]::new('', $secret).Password
    & $python (Join-Path $PSScriptRoot 'db_check.py')
    if ($LASTEXITCODE -ne 0) { throw 'Check failed. Credential not saved.' }
    if ($Save) {
        [IO.File]::WriteAllText($path, (ConvertFrom-SecureString $secret))
        # The loader inherits this file's ACL. Protect it on a fresh setup as well.
        $owner=[System.Security.Principal.WindowsIdentity]::GetCurrent().User
        $acl=New-Object System.Security.AccessControl.FileSecurity
        $acl.SetAccessRuleProtection($true,$false)
        $acl.AddAccessRule([System.Security.AccessControl.FileSystemAccessRule]::new($owner,'FullControl','Allow'))
        Set-Acl -LiteralPath $path -AclObject $acl
        Write-Output 'Verified and saved for this Windows account.'
    }
} finally {
    $env:PGPASSWORD = $prior
    $env:Path = $oldPath
    if ($secret) { $secret.Dispose() }
}
