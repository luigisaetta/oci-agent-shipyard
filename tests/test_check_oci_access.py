"""
Author: L. Saetta
Date last modified: 2026-12-09
License: MIT
Description: Offline tests for the read-only OCI access check (Spec 031), in
    Bash and, when pwsh is available, PowerShell. A fake oci answers each list
    request; no OCI call is made.
"""

# pylint: disable=duplicate-code

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BASH = shutil.which("bash")
PWSH = shutil.which("pwsh")
TENANCY = {"OCI_REGION": "eu-frankfurt-1", "OCI_COMPARTMENT_NAME": "agents-dev"}
COMPARTMENT_ID = "ocid1.compartment.oc1..fakeagents"
# FAKE_DENY names the request that answers NotAuthorizedOrNotFound, FAKE_BREAK
# the one that fails with another error, FAKE_COMPARTMENTS how many compartments
# have the name. Every call is logged to FAKE_OCI_LOG.
FAKE_OCI = f"""#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$FAKE_OCI_LOG"
request=unknown
case "$*" in
  *"iam compartment list"*) request=compartment ;;
  *"repository list"*) request=repos ;;
  *"list-hosted-applications"*) request=applications ;;
  *"work-request list"*) request=work-requests ;;
esac
if [[ "${{FAKE_DENY:-}}" == "$request" ]]; then
  # OCIR answers DENIED, Generative AI NotAuthorizedOrNotFound (Spec 031, F5).
  code=NotAuthorizedOrNotFound
  [[ "$request" == repos ]] && code=DENIED
  printf 'ServiceError:\\n{{\\n    "code": "%s",\\n    "status": 404,\\n}}\\n' "$code" >&2
  exit 1
fi
if [[ "${{FAKE_BREAK:-}}" == "$request" ]]; then
  printf 'RequestException: connection timed out\\n' >&2
  exit 1
fi
if [[ "$request" == compartment ]]; then
  printf '['
  for ((i = 0; i < ${{FAKE_COMPARTMENTS:-1}}; i++)); do
    printf '"{COMPARTMENT_ID}%s",' "$i"
  done
  printf ']\\n'
fi
exit 0
"""


def _shells() -> list[str]:
    shells = []
    if BASH:
        shells.append("bash")
    if PWSH:
        shells.append("pwsh")
    return shells


@pytest.fixture(name="environment")
def environment_fixture(tmp_path: Path) -> dict[str, str]:
    """Return an environment with the fake oci and a tenancy file."""
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    fake = fake_bin / "oci"
    fake.write_text(FAKE_OCI, encoding="utf-8")
    fake.chmod(0o755)
    tenancy = tmp_path / "tenancy.env"
    tenancy.write_text(
        "".join(f"{key}={value}\n" for key, value in TENANCY.items()), encoding="utf-8"
    )
    environment = {
        key: value
        for key, value in os.environ.items()
        if key not in TENANCY and not key.startswith("FAKE_")
    }
    environment["PATH"] = (
        f"{fake_bin}{os.pathsep}{Path(sys.executable).parent}"
        f"{os.pathsep}{environment.get('PATH', '')}"
    )
    environment["OCI_AGENT_PYTHON"] = sys.executable
    environment["OCI_AGENT_ENV_FILE"] = str(tenancy)
    environment["FAKE_OCI_LOG"] = str(tmp_path / "oci.log")
    return environment


def run(shell: str, environment: dict[str, str]) -> subprocess.CompletedProcess[str]:
    """Run the Bash or PowerShell check with the prepared environment."""
    if shell == "bash":
        command = [str(BASH), str(ROOT / "scripts" / "check_oci_access.sh")]
    else:
        command = [
            str(PWSH),
            "-NoProfile",
            "-File",
            str(ROOT / "scripts" / "check_oci_access.ps1"),
        ]
    return subprocess.run(
        command, env=environment, capture_output=True, text=True, check=False
    )


def _calls(environment: dict[str, str]) -> list[str]:
    log = Path(environment["FAKE_OCI_LOG"])
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


@pytest.mark.parametrize("shell", _shells())
def test_every_probe_answers(shell: str, environment: dict[str, str]) -> None:
    """Four ok lines, the not-checked note, the summary, and only list requests."""
    result = run(shell, environment)
    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert lines[0] == (
        'OCI access check (read-only), compartment "agents-dev" in eu-frankfurt-1'
    )
    assert result.stdout.count("  ok ") == 4
    assert "Not checked: the runtime dynamic group" in result.stdout
    assert lines[-1] == "All operator permissions answered."
    calls = _calls(environment)
    assert len(calls) == 4
    assert all(" list" in call for call in calls)
    assert all(f"--compartment-id {COMPARTMENT_ID}0" in call for call in calls[1:])


@pytest.mark.parametrize("shell", _shells())
def test_a_missing_permission_names_its_statement(
    shell: str, environment: dict[str, str]
) -> None:
    """The denied probe is missing; the other probes still run."""
    environment["FAKE_DENY"] = "applications"
    result = run(shell, environment)
    assert result.returncode == 21
    assert (
        '  missing         Hosted Applications: ask for "allow group <operator-group> '
        'to manage generative-ai-hosted-application in compartment agents-dev"'
    ) in result.stdout
    assert "  ok              Work requests" in result.stdout
    assert result.stdout.splitlines()[-1] == (
        "Missing operator permissions: Hosted Applications. Send "
        "docs/iam-policies.md#setup-for-the-administrator "
        "to your tenancy administrator."
    )


@pytest.mark.parametrize("shell", _shells())
def test_ocir_denied_is_a_missing_permission(
    shell: str, environment: dict[str, str]
) -> None:
    """OCIR answers DENIED with status 404: it is a missing permission too."""
    environment["FAKE_DENY"] = "repos"
    result = run(shell, environment)
    assert result.returncode == 21
    assert (
        '  missing         OCIR repositories: ask for "allow group <operator-group> '
        'to manage repos in compartment agents-dev"'
    ) in result.stdout


@pytest.mark.parametrize("shell", _shells())
def test_another_error_is_unable_to_check(
    shell: str, environment: dict[str, str]
) -> None:
    """An error that is not an authorization error is not reported as missing."""
    environment["FAKE_BREAK"] = "repos"
    result = run(shell, environment)
    assert result.returncode == 1
    assert (
        "  unable to check OCIR repositories: RequestException: connection timed out"
        in result.stdout
    )
    assert result.stdout.splitlines()[-1] == "Unable to check: OCIR repositories."


@pytest.mark.parametrize("shell", _shells())
@pytest.mark.parametrize("count", ["0", "2"])
def test_a_compartment_not_found_skips_the_probes(
    shell: str, environment: dict[str, str], count: str
) -> None:
    """Zero or two compartments with the name: exit 21, one request only."""
    environment["FAKE_COMPARTMENTS"] = count
    result = run(shell, environment)
    assert result.returncode == 21
    assert f'named "agents-dev", found {count}' in result.stdout
    assert result.stdout.splitlines()[-1].startswith("Compartment not found:")
    assert len(_calls(environment)) == 1


@pytest.mark.parametrize("shell", _shells())
def test_an_unauthorized_compartment_list_is_missing(
    shell: str, environment: dict[str, str]
) -> None:
    """Without inspect on compartments, the first probe names its statement."""
    environment["FAKE_DENY"] = "compartment"
    result = run(shell, environment)
    assert result.returncode == 21
    assert "inspect compartments in tenancy" in result.stdout
    assert len(_calls(environment)) == 1


@pytest.mark.parametrize("shell", _shells())
def test_a_missing_setting_exits_64(shell: str, environment: dict[str, str]) -> None:
    """Without the compartment name nothing is requested."""
    Path(environment["OCI_AGENT_ENV_FILE"]).write_text(
        "OCI_REGION=eu-frankfurt-1\n", encoding="utf-8"
    )
    result = run(shell, environment)
    assert result.returncode == 64
    assert "OCI_COMPARTMENT_NAME" in result.stderr
    assert not _calls(environment)
