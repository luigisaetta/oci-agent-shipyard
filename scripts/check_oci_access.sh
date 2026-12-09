#!/usr/bin/env bash
#
# Check, with read-only list requests, that the operator can reach the
# resources that a release uses in the tool's compartment (Spec 031).
#
# Prerequisites: Bash 3.2+, OCI CLI authentication, and the non-secret
# OCI_REGION and OCI_COMPARTMENT_NAME settings (tool .env or environment).
# Inputs: no arguments.
# Side effects: none. Only list requests; never creates, updates, or deletes a
# resource. It prints the non-secret region and compartment name, never a secret. The runtime permissions of Hosted
# Applications cannot be checked from the operator's side and are not checked.
# Usage: scripts/check_oci_access.sh
# Exit codes: 0 every probe answered; 1 unable to check (and nothing missing);
# 21 a permission is missing or the compartment was not found; 64 invalid input.

set -uo pipefail

readonly EXIT_UNABLE=1
readonly EXIT_MISSING_PERMISSION=21
readonly EXIT_INVALID_INPUT=64
readonly IAM_PAGE='docs/iam-policies.md#setup-for-the-administrator'
script_directory="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
. "$script_directory/lib/tool_env.sh"

missing=()
unable=()

usage() {
  printf 'Usage: %s\n' "$0"
  printf '%s\n' 'Check the operator permissions in the compartment with read-only requests.'
}

# Print the last non-empty line of a command output.
last_line() {
  printf '%s\n' "$1" | awk 'NF { line = $0 } END { print line }'
}

# True when an OCI CLI error means that the request is not authorized.
is_not_authorized() {
  printf '%s\n' "$1" | grep -Eq \
    'NotAuthorizedOrNotFound|NotAuthenticated|"status": (401|404)'
}

# Run one list request and report it. Arguments: label, statement, command...
probe() {
  local label="$1" statement="$2" output
  shift 2
  if output="$("$@" 2>&1)"; then
    printf '  ok              %s\n' "$label"
  elif is_not_authorized "$output"; then
    missing+=("$label")
    printf '  missing         %s: ask for "%s"\n' "$label" "$statement"
  else
    unable+=("$label")
    printf '  unable to check %s: %s\n' "$label" "$(last_line "$output")"
  fi
}

# Join the arguments with ", ".
join_labels() {
  local joined="" label
  for label in "$@"; do
    joined="${joined:+$joined, }$label"
  done
  printf '%s' "$joined"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --help|-h) usage; exit 0 ;;
    *) usage >&2; exit "$EXIT_INVALID_INPUT" ;;
  esac
done

resolve_python
load_tenancy_settings OCI_REGION OCI_COMPARTMENT_NAME || exit "$EXIT_INVALID_INPUT"
for setting_name in OCI_REGION OCI_COMPARTMENT_NAME; do
  if [[ -z "${!setting_name:-}" ]]; then
    printf 'Missing required setting: %s\n' "$setting_name" >&2
    exit "$EXIT_INVALID_INPUT"
  fi
done
if ! command -v oci >/dev/null 2>&1; then
  printf '%s\n' 'OCI CLI is not available in PATH. Activate the project Conda environment first.' >&2
  exit "$EXIT_UNABLE"
fi

compartment="$OCI_COMPARTMENT_NAME"
printf 'OCI access check (read-only), compartment "%s" in %s\n' "$compartment" "$OCI_REGION"

active_compartment_query='data[?"lifecycle-state"==`ACTIVE`].id'
if ! compartment_output="$(oci --region "$OCI_REGION" iam compartment list \
  --name "$compartment" --compartment-id-in-subtree true --all \
  --query "$active_compartment_query" --raw-output 2>&1)"; then
  if is_not_authorized "$compartment_output"; then
    printf '  missing         Compartment: ask for "%s"\n' \
      'allow group <operator-group> to inspect compartments in tenancy'
    printf 'Missing operator permissions: Compartment. Send %s to your tenancy administrator.\n' "$IAM_PAGE"
    exit "$EXIT_MISSING_PERMISSION"
  fi
  printf '  unable to check Compartment: %s\n' "$(last_line "$compartment_output")"
  printf 'Unable to check: Compartment.\n'
  exit "$EXIT_UNABLE"
fi
compartment_ids="$(printf '%s\n' "$compartment_output" | grep -o 'ocid1\.compartment\.[A-Za-z0-9._-]*')"
compartment_count="$(printf '%s\n' "$compartment_ids" | awk 'NF' | wc -l | tr -d ' ')"
if [[ "$compartment_count" != '1' ]]; then
  printf '  missing         Compartment: expected one active compartment named "%s", found %s\n' \
    "$compartment" "$compartment_count"
  printf 'Compartment not found: check OCI_COMPARTMENT_NAME in .env, or ask your administrator for "%s".\n' \
    'allow group <operator-group> to inspect compartments in tenancy'
  exit "$EXIT_MISSING_PERMISSION"
fi
compartment_id="$(printf '%s\n' "$compartment_ids" | awk 'NF' | head -n 1)"
printf '  ok              Compartment\n'

probe 'OCIR repositories' \
  "allow group <operator-group> to manage repos in compartment $compartment" \
  oci --region "$OCI_REGION" artifacts container repository list \
  --compartment-id "$compartment_id" --limit 1
probe 'Hosted Applications' \
  "allow group <operator-group> to manage generative-ai-hosted-application in compartment $compartment" \
  oci --region "$OCI_REGION" generative-ai hosted-application-collection \
  list-hosted-applications --compartment-id "$compartment_id" --limit 1
probe 'Work requests' \
  "allow group <operator-group> to read generative-ai-work-request in compartment $compartment" \
  oci --region "$OCI_REGION" generative-ai work-request list \
  --compartment-id "$compartment_id" --limit 1

printf '%s\n' 'Not checked: the runtime dynamic group and the LLM permissions of Hosted Applications (see docs/iam-policies.md).'
if [[ ${#missing[@]} -gt 0 ]]; then
  printf 'Missing operator permissions: %s. Send %s to your tenancy administrator.\n' \
    "$(join_labels "${missing[@]}")" "$IAM_PAGE"
  exit "$EXIT_MISSING_PERMISSION"
fi
if [[ ${#unable[@]} -gt 0 ]]; then
  printf 'Unable to check: %s.\n' "$(join_labels "${unable[@]}")"
  exit "$EXIT_UNABLE"
fi
printf '%s\n' 'All operator permissions answered.'
