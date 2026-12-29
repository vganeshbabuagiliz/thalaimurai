#requires -Version 7.2
<#
.SYNOPSIS
Create or update Key Vault secrets from a private literal dotenv file.
.DESCRIPTION
Validates the whole input before contacting Azure. Blank entries are skipped;
unchanged values do not create versions; omitted entries are never deleted.
Values are never evaluated, printed, or passed as command-line arguments.
The script uses the existing Azure CLI login and never changes its subscription.
.EXAMPLE
pwsh -File tools/sync-keyvault-secrets.ps1 -VaultName kv-thalaimurai-prod -CheckOnly
.EXAMPLE
pwsh -File tools/sync-keyvault-secrets.ps1 -VaultName kv-thalaimurai-prod
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidatePattern('^[A-Za-z][A-Za-z0-9-]{1,22}[A-Za-z0-9]$')]
    [string] $VaultName,

    [ValidatePattern('^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$')]
    [string] $SubscriptionId = '56972039-a3c4-47b2-9550-789b045d0753',

    [string] $EnvFile = (Join-Path (Split-Path $PSScriptRoot -Parent) '.env.kv'),

    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9-]{0,79}$')]
    [string] $Prefix = 'thalaimurai',

    [switch] $CheckOnly
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false

class KeyVaultSyncException : System.Exception {
    KeyVaultSyncException([string] $message) : base($message) {}
}

function Stop-Sync([string] $Message) {
    throw [KeyVaultSyncException]::new($Message)
}

function Get-SecretName([string] $Key) {
    $suffixes = @{
        DATABASE_URL = 'database-url'
        SESSION_SECRET = 'session-secret'
        AZURE_STORAGE_CONNECTION_STRING = 'storage-connection-string'
        SARVAM_API_KEY = 'sarvam-api-key'
        OIDC_CLIENT_SECRET = 'oidc-client-secret'
    }
    if ($Key -cmatch '^[A-Z][A-Z0-9_]*$') {
        $suffix = if ($suffixes.ContainsKey($Key)) { $suffixes[$Key] } else { $Key.ToLowerInvariant().Replace('_', '-') }
        return "$Prefix-$suffix"
    }
    if ($Key -cmatch '^[a-z0-9][a-z0-9-]*$') { return $Key }
    Stop-Sync 'Invalid input key. Use UPPER_SNAKE_CASE or a lowercase Key Vault secret name.'
}

function Read-SecretEntries {
    try {
        $lines = [System.IO.File]::ReadAllLines([System.IO.Path]::GetFullPath($EnvFile), [System.Text.UTF8Encoding]::new($false, $true))
    } catch {
        Stop-Sync 'Cannot read the UTF-8 input file. Create .env.kv before running the sync.'
    }
    $keys = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
    $names = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
    $entries = [System.Collections.Generic.List[object]]::new()
    for ($index = 0; $index -lt $lines.Length; $index++) {
        $line = $lines[$index].TrimStart([char]0xFEFF)
        if ($line -match '^\s*(#.*)?$') { continue }
        if ($line -notmatch '^\s*(?:export\s+)?(?<key>[^=\s]+)\s*=(?<value>.*)$') {
            Stop-Sync "Invalid dotenv syntax at line $($index + 1). Expected KEY=value."
        }
        $key = $Matches['key']
        $raw = $Matches['value']
        $name = Get-SecretName $key
        if ($name.Length -gt 127) { Stop-Sync "Secret name exceeds 127 characters at line $($index + 1)." }
        if (-not $keys.Add($key) -or -not $names.Add($name)) {
            Stop-Sync "Duplicate key or mapped secret name at line $($index + 1)."
        }
        $value = $raw.Trim()
        if ($value.StartsWith('"') -or $value.StartsWith("'")) {
            $quote = $value[0]
            $closing = -1
            $backslashes = 0
            for ($position = 1; $position -lt $value.Length; $position++) {
                if ($value[$position] -eq $quote -and $backslashes % 2 -eq 0) {
                    $closing = $position
                    break
                }
                $backslashes = if ($value[$position] -eq '\') { $backslashes + 1 } else { 0 }
            }
            if ($closing -le 0) { Stop-Sync "Unclosed quoted value at line $($index + 1)." }
            $tail = $value.Substring($closing + 1).Trim()
            if ($tail -and -not $tail.StartsWith('#')) { Stop-Sync "Unexpected text after a quoted value at line $($index + 1)." }
            # Quotes are delimiters only: no interpolation or escape processing.
            $value = $value.Substring(1, $closing - 1)
        } else {
            # An unquoted # is literal unless preceded by whitespace.
            $value = ([regex]::Replace($raw, '\s+#.*$', '')).Trim()
        }
        if ($value.Contains([char]0)) { Stop-Sync "NUL bytes are not supported at line $($index + 1)." }
        if ([System.Text.Encoding]::UTF8.GetByteCount($value) -gt 25 * 1024) {
            Stop-Sync "Secret value exceeds 25 KiB at line $($index + 1)."
        }
        $entries.Add([pscustomobject]@{ Name = $name; Value = $value; Blank = [string]::IsNullOrWhiteSpace($value) })
    }
    return $entries.ToArray()
}

function Invoke-AzCaptured([string[]] $AzArguments) {
    # stdout/stderr may include values or provider responses: keep both internal.
    try {
        $output = & $script:AzPath @AzArguments 2>&1 | ForEach-Object { $_.ToString() }
        $exitCode = $LASTEXITCODE
        return [pscustomobject]@{ ExitCode = $exitCode; Text = ($output -join "`n") }
    } catch {
        Stop-Sync 'Azure CLI could not run. Check that az is installed and signed in.'
    }
}

function Write-Secret([string] $Name, [string] $Value) {
    $directory = Join-Path ([System.IO.Path]::GetTempPath()) ("thalaimurai-kv-" + [guid]::NewGuid().ToString('N'))
    $file = Join-Path $directory 'secret.txt'
    try {
        $null = [System.IO.Directory]::CreateDirectory($directory)
        if ($IsWindows) {
            $acl = [System.Security.AccessControl.DirectorySecurity]::new()
            $acl.SetAccessRuleProtection($true, $false)
            $sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
            $rule = [System.Security.AccessControl.FileSystemAccessRule]::new($sid,
                [System.Security.AccessControl.FileSystemRights]::FullControl,
                [System.Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit',
                [System.Security.AccessControl.PropagationFlags]::None,
                [System.Security.AccessControl.AccessControlType]::Allow)
            $acl.AddAccessRule($rule)
            [System.IO.FileSystemAclExtensions]::SetAccessControl([System.IO.DirectoryInfo]::new($directory), $acl)
        } else {
            [System.IO.File]::SetUnixFileMode($directory, [System.IO.UnixFileMode]'UserRead, UserWrite, UserExecute')
        }
        [System.IO.File]::WriteAllText($file, $Value, [System.Text.UTF8Encoding]::new($false))
        if (-not $IsWindows) {
            [System.IO.File]::SetUnixFileMode($file, [System.IO.UnixFileMode]'UserRead, UserWrite')
        }
        $result = Invoke-AzCaptured @('keyvault', 'secret', 'set', '--vault-name', $VaultName,
            '--name', $Name, '--file', $file, '--encoding', 'utf-8', '--subscription', $SubscriptionId,
            '--only-show-errors', '--output', 'none')
        if ($result.ExitCode -ne 0) {
            Stop-Sync "Secret write failed for $Name. Check Key Vault secret-write permissions and network access; details and values were suppressed."
        }
    } finally {
        # Delete only the exact files/directory created by this invocation.
        if ([System.IO.File]::Exists($file)) { [System.IO.File]::Delete($file) }
        if ([System.IO.Directory]::Exists($directory)) { [System.IO.Directory]::Delete($directory) }
    }
}

try {
    $entries = @(Read-SecretEntries)
    $populated = @($entries | Where-Object { -not $_.Blank })
    $blankCount = $entries.Length - $populated.Length
    if ($CheckOnly) {
        foreach ($entry in $populated) { Write-Output "Validated $($entry.Name)" }
        Write-Output "Validation passed: $($populated.Length) populated; $blankCount blank skipped. No Azure calls made."
        exit 0
    }
    if (-not $populated.Length) {
        Write-Output "Nothing to sync: $blankCount blank entries skipped. Existing vault secrets were left unchanged."
        exit 0
    }
    $command = Get-Command az -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $command) { Stop-Sync 'Azure CLI is not installed or not available on PATH.' }
    $script:AzPath = $command.Source
    $vault = Invoke-AzCaptured @('keyvault', 'show', '--name', $VaultName, '--subscription', $SubscriptionId,
        '--only-show-errors', '--output', 'json')
    if ($vault.ExitCode -ne 0) {
        Stop-Sync 'Cannot access the selected vault in this subscription. Check Azure CLI login, vault Reader access and the vault name.'
    }
    try { $metadata = $vault.Text | ConvertFrom-Json -ErrorAction Stop } catch { Stop-Sync 'Azure CLI returned an invalid vault response.' }
    if (-not $metadata.id.StartsWith("/subscriptions/$SubscriptionId/", [System.StringComparison]::OrdinalIgnoreCase)) {
        Stop-Sync 'The vault does not belong to the requested subscription.'
    }
    # Complete all read preflight checks before creating any new versions.
    $changes = [System.Collections.Generic.List[object]]::new()
    $unchangedCount = 0
    foreach ($entry in $populated) {
        $result = Invoke-AzCaptured @('keyvault', 'secret', 'show', '--vault-name', $VaultName,
            '--name', $entry.Name, '--subscription', $SubscriptionId, '--only-show-errors', '--output', 'json')
        if ($result.ExitCode -eq 0) {
            try { $current = $result.Text | ConvertFrom-Json -ErrorAction Stop } catch { Stop-Sync 'Azure CLI returned an invalid secret response.' }
            if ($current.value -ceq $entry.Value) {
                Write-Output "Unchanged $($entry.Name)"
                $unchangedCount++
                continue
            }
            $action = 'Updated'
        } elseif ($result.Text -match '\(SecretNotFound\)') {
            $action = 'Created'
        } else {
            Stop-Sync "Secret read failed for $($entry.Name). Check Key Vault secret-read permissions and network access; no writes were started."
        }
        $changes.Add([pscustomobject]@{ Name = $entry.Name; Value = $entry.Value; Action = $action })
    }
    foreach ($change in $changes) {
        Write-Secret $change.Name $change.Value
        Write-Output "$($change.Action) $($change.Name)"
    }
    Write-Output "Sync complete: $($changes.Count) created/updated; $unchangedCount unchanged; $blankCount blank skipped. No secrets deleted."
} catch {
    $message = if ($_.Exception -is [KeyVaultSyncException]) { $_.Exception.Message } else { 'Secret sync stopped due to a local or CLI error. Values and provider details were suppressed.' }
    [Console]::Error.WriteLine($message)
    exit 1
}
