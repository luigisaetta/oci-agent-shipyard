# Spec 031: read-only OCI access check in the setup check

Status: implemented; offline checks passed; live check as a tenancy
administrator; operator test reported passed (2026-12-09).
Date: 2026-12-09.
Implements the operator part of TODO item 10 ("IAM pre-flight check"), with
read-only probes instead of reading policy text. The IAM statements come from
[IAM policies](../docs/iam-policies.md#setup-for-the-administrator).

## Problem

`scripts/check_setup.sh` checks the tool's `.env`, the container engine, the
OCI CLI and its region, and the installed skills. It does not check the
operator's permissions in the compartment. An operator without the policies
finds out only at the first release, after the build and often after the
push, with an error such as `NotAuthorizedOrNotFound` that does not say which
statement is missing.

## Scope

1. A new read-only script, `scripts/check_oci_access.sh`, with its
   PowerShell twin `scripts/check_oci_access.ps1`. It resolves the
   compartment of the tool's `.env` and runs one list request per operator
   permission of the IAM page.
2. A new line of the setup check, **OCI access**, in both
   `check_setup.sh` and `check_setup.ps1`.
3. The documentation of the setup check and of the new script.

## Non-goals

* Reading or parsing policies. The operator is often not allowed to read
  them, and deciding from policy text is error-prone (statement syntax,
  dynamic-group rules, compartment inheritance): TODO item 10.
* The runtime permissions: the runtime dynamic group and its policies, and
  the Generative AI permissions of agents that call an LLM. They belong to
  the Hosted Application, not to the operator, and an operator's request
  cannot test them. The script names them as not checked. A missing runtime
  permission is still reported by the deploy (Spec 019).
* The permission to create or update. A list request proves only that the
  operator can list the resource type; creating needs `manage`, which no
  read-only request can test.
* Hosted deployments: listing them needs an existing application.
* Managed storage (Spec 026): its operator permission is not verified yet.
* Showing the findings in the deploy plan (the other part of TODO item 10):
  a later specification.
* Calling an LLM: it is not read-only and has a cost.

## Platform facts

| # | Fact | Evidence |
| --- | --- | --- |
| F1 | `oci iam compartment list --name … --compartment-id-in-subtree true --all` finds a compartment by name, as `ensure_ocir_repository.sh` and the deploy already do. | Existing scripts; OCI CLI 3.95.0 help. |
| F2 | `oci artifacts container repository list --compartment-id …` lists the OCIR repositories. | `ensure_ocir_repository.sh`; OCI CLI 3.95.0 help. |
| F3 | `oci generative-ai hosted-application-collection list-hosted-applications --compartment-id …` lists the Hosted Applications. | `deploy_hosted_application.sh`; OCI CLI 3.95.0 help. |
| F4 | `oci generative-ai work-request list --compartment-id …` lists the Generative AI work requests ("Lists the work requests in a compartment"). | OCI CLI 3.95.0 help, 2026-12-09. |
| F5 | A list request for a compartment that the caller cannot access answers HTTP 404: `NotAuthorizedOrNotFound` for the Hosted Applications and the work requests, `DENIED` ("not authorized or not found") for the OCIR repositories. An unauthenticated request answers `NotAuthenticated` (HTTP 401). | Live, 2026-12-09, eu-frankfurt-1, OCI CLI 3.95.0, a non-existent compartment OCID; Spec 019. |

Assumption to verify live with an operator (TODO item 5 and the
non-administrator test): each list request of F2–F4 answers
`NotAuthorizedOrNotFound` when its statement is missing, rather than an
empty list. The live check of 2026-12-09 ran as a tenancy administrator, so
it could not show a missing permission.

## Intended behavior

1. **Inputs.** None. The script reads `OCI_REGION` and `OCI_COMPARTMENT_NAME`
   from the tool's `.env` (or the environment), like the other scripts.
2. **Probes,** in order, each with the IAM statement it needs:

   | Probe | Request | Statement |
   | --- | --- | --- |
   | Compartment | F1, exactly one ACTIVE compartment | `allow group <operator-group> to inspect compartments in tenancy` |
   | OCIR repositories | F2, `--limit 1` | `allow group <operator-group> to manage repos in compartment <compartment-name>` |
   | Hosted Applications | F3, `--limit 1` | `allow group <operator-group> to manage generative-ai-hosted-application in compartment <compartment-name>` |
   | Work requests | F4, `--limit 1` | `allow group <operator-group> to read generative-ai-work-request in compartment <compartment-name>` |

   When the compartment is not found, or more than one has that name, the
   other probes are skipped.
3. **Outcome of each probe.**
   * `ok`: the request succeeded.
   * `missing`: the error is `NotAuthorizedOrNotFound`, `NotAuthenticated`,
     or HTTP 401 or 404, which also covers the `DENIED` of OCIR. The line names the statement, with the
     compartment name filled in.
   * `unable to check`: any other error, with its last line.
4. **Report.** One line per probe, then the runtime permissions that are not
   checked, then a summary as the last line:
   * `All operator permissions answered.`
   * `Missing operator permissions: <probes>. Send docs/iam-policies.md#setup-for-the-administrator to your tenancy administrator.`
   * `Unable to check: <probes>.`
5. **No changes.** The script never creates, updates or deletes anything.
   It prints the region and the compartment name, which are not secret, and
   never a secret of `.env`.
6. **Setup check.** The new line **OCI access** runs the script after
   **OCI CLI and region**. Exit 0 is `PASS`; any other exit is `FAIL`, with
   the summary line as its detail. The deploy is unchanged: it never depends
   on this check.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Every probe answered `ok`. |
| 1 | At least one probe is `unable to check`, and none is `missing`; or the OCI CLI is missing. |
| 21 | At least one probe is `missing`, or the compartment was not found. |
| 64 | Invalid input: an argument, or a missing setting. |

## Documentation

* Getting started (macOS and Linux, Windows): step 7 counts five checks,
  and step 8 explains the `OCI access` line.
* [IAM policies](../docs/iam-policies.md): the operator can run the script
  after the administrator's setup.
* [Prerequisites](../docs/prerequisites.md): the setup check now covers the
  operator permissions, not the runtime ones.
* `CHANGELOG.md`: one entry under Unreleased.

## Tests (offline)

`tests/test_check_oci_access.py`, with a fake `oci`:

1. All probes succeed: exit 0, four `ok` lines, the not-checked note and the
   summary.
2. One probe answers `NotAuthorizedOrNotFound`: exit 21, a `missing` line
   with its statement and the compartment name, and the summary names it.
3. Another error: exit 1, `unable to check`.
4. No compartment with that name: exit 21, the other probes are skipped.
5. A missing setting: exit 64.
6. The PowerShell twin gives the same report and exit codes, when `pwsh` is
   available.
7. `check_setup` reports the **OCI access** line, `PASS` and `FAIL`.

The parity test keeps the two scripts' options aligned.

## Acceptance criteria

1. The script runs only list requests; no request creates, updates or
   deletes a resource.
2. Every `missing` line names the exact statement of the IAM page.
3. The Bash and PowerShell scripts give the same lines and exit codes.
4. The setup check counts five checks and shows the new line.
5. The documentation states what the check does not cover.
6. Live, with an operator that lacks one statement, the probe of that
   statement reports `missing` (reported passed by the operator,
   2026-12-09).

## Verification record

### 2026-12-09, macOS, local

* `tests/test_check_oci_access.py`: 16 cases, Bash 3.2 and PowerShell 7.6,
  with a fake `oci`: every probe ok; Hosted Applications denied; OCIR denied
  with `DENIED`; another error; zero and two compartments; compartment list
  denied; a missing setting. `tests/test_check_setup.py` and
  `tests/test_script_parity.py` pass with the new line and twin.
* Black and Pylint: no changes, 10.00/10 on the changed tests.

### 2026-12-09, live, eu-frankfurt-1, OCI CLI 3.95.0

* `scripts/check_oci_access.sh` and `scripts/check_oci_access.ps1` against
  the tool's compartment, as a user with tenancy administrator rights:
  four `ok` lines, exit 0, identical output in the two shells.
* The three list requests against a non-existent compartment OCID: exit 1,
  HTTP 404, with the codes of F5. Both are recognized as a missing
  permission.

### 2026-12-09, live, operator-reported

* The operator ran the check with a profile of a user that is not a tenancy
  administrator, with the documented statements and with one statement
  removed, and reported the test passed (acceptance criterion 6). The
  details of the run were not recorded here.
