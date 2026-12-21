<#
.SYNOPSIS
  Builds the Assure18 Windows installer (releases\Assure18-<version>-x64.msi) with WiX v4 or v5.

.DESCRIPTION
  1. Downloads the Python embeddable package pinned in installer\windows\pins.json (unless -PythonZip is given)
     and refuses it unless its SHA-256 matches the pinned one.
  2. Runs tools\build_msi.py, which stages the files (chosen as tools\build_release.py chooses them, so the
     official IS18 templates are never included), checks them, generates the WiX component list and runs wix build.
  3. Optionally signs the MSI.

  Needs the WiX Toolset command line, v4 or v5:   dotnet tool install --global wix --version 5.0.2
  Python on the build machine is optional: without Python 3.11 or later, the downloaded embeddable Python runs
  the build script.

.EXAMPLE
  .\installer\windows\build.ps1
.EXAMPLE
  .\installer\windows\build.ps1 -PythonZip C:\Downloads\python-3.14.11-embed-amd64.zip -DryRun
.EXAMPLE
  .\installer\windows\build.ps1 -SignThumbprint 0123456789ABCDEF0123456789ABCDEF01234567 -TimestampUrl http://timestamp.example.com
#>
[CmdletBinding()]
param(
    [string]$PythonZip,
    [string]$Out,
    [switch]$DryRun,
    [string]$SignThumbprint,
    [string]$TimestampUrl
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$Pins = Get-Content -Raw -Path (Join-Path $PSScriptRoot 'pins.json') | ConvertFrom-Json
$Work = Join-Path $Root 'build\windows'
New-Item -ItemType Directory -Force -Path $Work | Out-Null

# 1. The Python embeddable package, checked against the pinned SHA-256.
if (-not $PythonZip) {
    $PythonZip = Join-Path $Work (Split-Path -Leaf $Pins.python.url)
    if (-not (Test-Path $PythonZip)) {
        Write-Host "Downloading $($Pins.python.url)"
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri $Pins.python.url -OutFile $PythonZip -UseBasicParsing
    }
}
$PythonZip = (Resolve-Path $PythonZip).Path
$actual = (Get-FileHash -Algorithm SHA256 -Path $PythonZip).Hash.ToLowerInvariant()
$pinned = ([string]$Pins.python.sha256).Trim().ToLowerInvariant()
if ($pinned -notmatch '^[0-9a-f]{64}$') {
    throw ("installer\windows\pins.json has no SHA-256 for Python yet.`n" +
           "$(Split-Path -Leaf $PythonZip) has SHA-256 $actual`n" +
           "Check it against the one published on $($Pins.python.release_page), put it in pins.json and run this again.")
}
if ($actual -ne $pinned) {
    Remove-Item -Force $PythonZip -ErrorAction SilentlyContinue
    throw "$(Split-Path -Leaf $PythonZip) has SHA-256 $actual, but pins.json expects $pinned. The file was deleted; don't use it."
}
Write-Host "Python package checked: SHA-256 $actual"

# 2. A Python to run the build script: the build machine's own (3.11 or later), or the package just checked.
$python = $null
foreach ($candidate in @(@('py', '-3'), @('python'))) {
    $command = Get-Command $candidate[0] -ErrorAction SilentlyContinue
    if ($command) {
        $arguments = @($candidate | Select-Object -Skip 1) + @('-c', 'import sys, hashlib; sys.exit(0 if sys.version_info >= (3, 11) and hasattr(hashlib, "scrypt") else 1)')
        & $command.Source @arguments 2>$null
        if ($LASTEXITCODE -eq 0) { $python = @($command.Source) + @($candidate | Select-Object -Skip 1); break }
    }
}
if (-not $python) {
    $buildPython = Join-Path $Work 'build-python'
    if (Test-Path $buildPython) { Remove-Item -Recurse -Force $buildPython }
    Expand-Archive -Path $PythonZip -DestinationPath $buildPython
    $python = @(Join-Path $buildPython 'python.exe')
    Write-Host "Using the downloaded Python to run the build script"
}

if (-not $DryRun) {
    $wix = Get-Command wix -ErrorAction SilentlyContinue
    if (-not $wix) { throw "The WiX Toolset isn't installed. Install it with: $($Pins.wix.install)" }
    Write-Host "WiX $(& $wix.Source --version)"
}

# 3. Stage, check and build.
$exe = $python[0]
$arguments = @($python | Select-Object -Skip 1) + @('-I', '-B', '-X', 'utf8', (Join-Path $Root 'tools\build_msi.py'),
    '--python-zip', $PythonZip, '--toolset', 'wix', '--stage', (Join-Path $Work 'msi-stage'))
if ($DryRun) { $arguments += '--dry-run' }
if ($Out) { $arguments += @('--out', $Out) }
& $exe @arguments
if ($LASTEXITCODE -ne 0) { throw "tools\build_msi.py failed" }
if ($DryRun) { return }

if (-not $Out) {
    $version = (Select-String -Path (Join-Path $Root 'app\server.py') -Pattern '^VERSION = "([^"]+)"').Matches[0].Groups[1].Value
    $Out = Join-Path $Root "releases\Assure18-$version-x64.msi"
}

# 4. Optional: sign with your organisation's code-signing certificate (from the certificate store).
if ($SignThumbprint) {
    if (-not $TimestampUrl) { throw "-TimestampUrl is needed with -SignThumbprint (your certificate authority's RFC 3161 timestamp server)." }
    $signtool = Get-Command signtool -ErrorAction SilentlyContinue
    if (-not $signtool) { throw "signtool.exe isn't on the PATH. It comes with the Windows SDK." }
    & $signtool.Source sign /sha1 $SignThumbprint /fd SHA256 /tr $TimestampUrl /td SHA256 /d "Assure18" $Out
    if ($LASTEXITCODE -ne 0) { throw "Signing failed" }
}

Write-Host ""
Write-Host "Built $Out"
Write-Host "SHA-256 $((Get-FileHash -Algorithm SHA256 -Path $Out).Hash.ToLowerInvariant())"
