<#
.SYNOPSIS
Checks, with read-only list requests, the operator permissions in the tool's compartment.
.DESCRIPTION
Mirrors scripts/check_oci_access.sh (Spec 031): no inputs; the same report lines; exit
0 every probe answered, 1 unable to check (and nothing missing), 21 a permission is
missing or the compartment was not found, 64 invalid input. Requires PowerShell 7.4+.
Only list requests: it never creates, updates, or deletes a resource. It prints the
non-secret region and compartment name, never a secret. The runtime permissions of Hosted Applications are not checked.
#>
[CmdletBinding()]
param(
  [switch]$Help
)
if ($Help) { Write-Output "Usage: $PSCommandPath"; exit 0 }
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
if ($PSVersionTable.PSVersion -lt [version]'7.4') { [Console]::Error.WriteLine("PowerShell 7.4 or later is required; current version is $($PSVersionTable.PSVersion). Open PowerShell 7 (pwsh), then run this command again."); exit 64 }
function Fail([int]$Code, [string]$Message) { [Console]::Error.WriteLine($Message); exit $Code }
$iamPage = 'docs/iam-policies.md#setup-for-the-administrator'

Import-Module (Join-Path $PSScriptRoot 'lib/ToolEnvironment.psm1') -Force
if (-not (Resolve-AgentPython)) { Fail 1 'Python with PyYAML is required. Activate the Conda environment oci-agent-shipyard or set OCI_AGENT_PYTHON.' }
$settingsResult = Import-TenancySettings -Keys @('OCI_REGION', 'OCI_COMPARTMENT_NAME')
if ($settingsResult -ne 0) { Fail 64 'Unable to load OCI tenancy settings.' }
foreach ($name in @('OCI_REGION', 'OCI_COMPARTMENT_NAME')) {
  if (-not [Environment]::GetEnvironmentVariable($name)) { Fail 64 "Missing required setting: $name" }
}
if (-not (Get-Command oci -ErrorAction SilentlyContinue)) { Fail 1 'OCI CLI is not available in PATH. Activate the project Conda environment first.' }

function Get-LastLine($Output) {
  $lines = @($Output | ForEach-Object { "$_" } | Where-Object { $_.Trim() })
  if ($lines.Count -eq 0) { return '' }
  return $lines[-1]
}
function Test-NotAuthorized($Output) {
  return (($Output | Out-String) -match 'NotAuthorizedOrNotFound|NotAuthenticated|"status": (401|404)')
}
function Invoke-Oci([string[]]$Arguments) {
  $output = & oci @Arguments 2>&1
  return @{ Code = $LASTEXITCODE; Output = $output }
}

$region = $env:OCI_REGION
$compartment = $env:OCI_COMPARTMENT_NAME
$missing = [System.Collections.Generic.List[string]]::new()
$unable = [System.Collections.Generic.List[string]]::new()
$inspectStatement = 'allow group <operator-group> to inspect compartments in tenancy'

function Invoke-Probe([string]$Label, [string]$Statement, [string[]]$Arguments) {
  $result = Invoke-Oci $Arguments
  if ($result.Code -eq 0) { Write-Output "  ok              $Label" }
  elseif (Test-NotAuthorized $result.Output) {
    $missing.Add($Label)
    Write-Output "  missing         ${Label}: ask for `"$Statement`""
  } else {
    $unable.Add($Label)
    Write-Output "  unable to check ${Label}: $(Get-LastLine $result.Output)"
  }
}

Write-Output "OCI access check (read-only), compartment `"$compartment`" in $region"

$query = 'data[?"lifecycle-state"==`ACTIVE`].id'
$result = Invoke-Oci @('--region', $region, 'iam', 'compartment', 'list', '--name', $compartment, '--compartment-id-in-subtree', 'true', '--all', '--query', $query, '--raw-output')
if ($result.Code -ne 0) {
  if (Test-NotAuthorized $result.Output) {
    Write-Output "  missing         Compartment: ask for `"$inspectStatement`""
    Write-Output "Missing operator permissions: Compartment. Send $iamPage to your tenancy administrator."
    exit 21
  }
  Write-Output "  unable to check Compartment: $(Get-LastLine $result.Output)"
  Write-Output 'Unable to check: Compartment.'
  exit 1
}
$compartmentIds = @([regex]::Matches(($result.Output | Out-String), 'ocid1\.compartment\.[A-Za-z0-9._-]*') | ForEach-Object { $_.Value })
if ($compartmentIds.Count -ne 1) {
  Write-Output "  missing         Compartment: expected one active compartment named `"$compartment`", found $($compartmentIds.Count)"
  Write-Output "Compartment not found: check OCI_COMPARTMENT_NAME in .env, or ask your administrator for `"$inspectStatement`"."
  exit 21
}
$compartmentId = $compartmentIds[0]
Write-Output '  ok              Compartment'

Invoke-Probe 'OCIR repositories' "allow group <operator-group> to manage repos in compartment $compartment" @('--region', $region, 'artifacts', 'container', 'repository', 'list', '--compartment-id', $compartmentId, '--limit', '1')
Invoke-Probe 'Hosted Applications' "allow group <operator-group> to manage generative-ai-hosted-application in compartment $compartment" @('--region', $region, 'generative-ai', 'hosted-application-collection', 'list-hosted-applications', '--compartment-id', $compartmentId, '--limit', '1')
Invoke-Probe 'Work requests' "allow group <operator-group> to read generative-ai-work-request in compartment $compartment" @('--region', $region, 'generative-ai', 'work-request', 'list', '--compartment-id', $compartmentId, '--limit', '1')

Write-Output 'Not checked: the runtime dynamic group and the LLM permissions of Hosted Applications (see docs/iam-policies.md).'
if ($missing.Count -gt 0) {
  Write-Output "Missing operator permissions: $($missing -join ', '). Send $iamPage to your tenancy administrator."
  exit 21
}
if ($unable.Count -gt 0) {
  Write-Output "Unable to check: $($unable -join ', ')."
  exit 1
}
Write-Output 'All operator permissions answered.'
exit 0
