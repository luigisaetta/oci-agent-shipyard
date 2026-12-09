#!/usr/bin/env bash
#
# Copy an example agent specification into a new agent folder (Spec 032).
#
# Prerequisites: Bash 3.2+ and Python (the Conda environment oci-agent-shipyard
# or OCI_AGENT_PYTHON).
# Inputs: --target DIR [--example ask-llm] [--name NAME] [--provider oci|openai].
# Side effects: creates DIR when absent and writes only DIR/agent-spec.md. Runs
# no OCI, Docker, or network command. Reports whether the provider's key is
# set, never its value.
# Exit codes: 0 copied, 1 tool failure, 30 target not empty, 64 invalid input.
# The logic lives in new_from_example.py, shared with new_from_example.ps1.

set -euo pipefail

script_directory="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
. "$script_directory/lib/tool_env.sh"

# Print command-line usage; the options are those of new_from_example.py.
usage() {
  printf 'Usage: %s --target DIR [--example NAME] [--name NAME] [--provider oci|openai]\n' "$0"
}

case "${1:-}" in
  --help|-h) usage; exit 0 ;;
esac
resolve_python || exit 1
exec "$OCI_AGENT_PYTHON" "$script_directory/new_from_example.py" "$@"
