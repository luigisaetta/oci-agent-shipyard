<#
.SYNOPSIS
Copies an example agent specification into a new agent folder (Spec 032).

.DESCRIPTION
Twin of scripts/new_from_example.sh; both run scripts/new_from_example.py, so
the behavior, output, and exit codes are the same. Creates the target folder
when absent and writes only agent-spec.md. Runs no OCI, Docker, or network
command. Reports whether the provider's key is set, never its value.
Prerequisites: PowerShell 7.4+ and Python (the Conda environment
oci-agent-shipyard or OCI_AGENT_PYTHON).
Usage: new_from_example.ps1 -Target DIR [-Example NAME] [-Name NAME] [-Provider oci|openai].
Exit codes: 0 copied, 1 tool failure, 30 target not empty, 64 invalid input.
#>
[CmdletBinding()]
param(
    [string]$Target,
    [string]$Example = 'ask-llm',
    [string]$Name = '',
    [string]$Provider = 'oci',
    [switch]$Help
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$usage = "Usage: $PSCommandPath -Target DIR [-Example NAME] [-Name NAME] [-Provider oci|openai]"
if ($Help) { Write-Output $usage; exit 0 }
if ($PSVersionTable.PSVersion -lt [version]'7.4') {
    [Console]::Error.WriteLine("PowerShell 7.4 or later is required; current version is $($PSVersionTable.PSVersion).")
    exit 64
}
if (-not $Target) { [Console]::Error.WriteLine($usage); exit 64 }

Import-Module (Join-Path $PSScriptRoot 'lib/ToolEnvironment.psm1') -Force
if (-not (Resolve-AgentPython)) {
    [Console]::Error.WriteLine('Python with PyYAML is required. Activate the Conda environment oci-agent-shipyard or set OCI_AGENT_PYTHON.')
    exit 1
}

$arguments = @(
    (Join-Path $PSScriptRoot 'new_from_example.py'), '--target', $Target,
    '--example', $Example, '--provider', $Provider
)
if ($Name) { $arguments += @('--name', $Name) }
& $env:OCI_AGENT_PYTHON @arguments
exit $LASTEXITCODE
