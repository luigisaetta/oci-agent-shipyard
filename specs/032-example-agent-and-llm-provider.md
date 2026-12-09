# Spec 032: a ready-made example agent and a choice of LLM provider

Status: implemented; offline checks passed (2026-12-09). Acceptance
criteria 1 (Windows part) to 6 need real Codex sessions and releases.
Date: 2026-12-09.
Amends [Spec 011](011-skill-oci-agent-new.md) and
[Spec 017](017-oci-agent-new-llm-agents-supported.md): `oci-agent-new`
gains a second LLM provider. Adds an example specification and a script that
copies it into a new agent folder.

## Problem

A first-time user of the skills has two starting points today:

* `demos/hello_world`, an agent already written by hand: it exercises build,
  push, deploy and verify, but not `oci-agent-new`, and it calls no LLM.
* A free prompt to `oci-agent-new`: the result depends on the prompt, the
  skill asks many questions, and two users who start from the same idea get
  different agents. A workshop or a guide cannot predict the result.

There is no ready-made specification that gives a known, small agent with one
LLM call, which the user can read, change and pass to `oci-agent-new`.

The agents of `oci-agent-new` can call only OCI Generative AI (guidelines B2
and Q1). A user who has an OpenAI API key, and no OCI Generative AI key yet,
cannot try an LLM agent.

## Scope

1. **LLM provider in `oci-agent-new`.** The specification of an agent names
   its LLM provider: `oci` (default) or `openai`. Both are called through the
   Responses API of the `openai` Python library. The guidelines, the
   specification template and the skill describe both.
2. **Example specification** `examples/ask-llm/agent-spec.md`: a complete
   specification for `oci-agent-new`, with placeholders that the copy script
   fills in. Next to it, `examples/ask-llm/README.md`.
3. **Copy script** `scripts/new_from_example.sh` with its PowerShell twin
   `scripts/new_from_example.ps1`: copies the example specification into a
   new agent folder and fills in the agent name, the demo customer name and
   the provider.
4. **Tool settings**: `.env.example` documents `OPENAI_API_KEY` next to
   `GENAI_API_KEY`.
5. Documentation: the getting-started guides, the manifest reference and the
   README of the skills.

## Non-goals

* No change to build, push, deploy, verify, UI or teardown. The provider
  changes only the agent code and its runtime variables.
* No provider other than `oci` and `openai`, and no other client library.
* No `resource_principal` for `openai`: it applies only to OCI.
* No switch of provider at runtime. The provider is a choice of the
  specification; changing it means changing `agent-spec.md` and generating
  the code again.
* The copy script writes no code and runs no OCI, Docker or network command.
  `oci-agent-new` writes the code, as today.
* No other example in this spec. The folder layout allows more examples
  later.

## Platform facts

| ID | Fact | Source |
| --- | --- | --- |
| F1 | OCI Generative AI exposes an OpenAI-compatible endpoint, `https://inference.generativeai.<region>.oci.oraclecloud.com/openai/v1`, with the Responses API; the `openai` library calls it with a Generative AI API key. | Guideline Q1; verified live (Spec 016, Spec 017) |
| F2 | The OpenAI API is called by the same library with its default base URL and an OpenAI API key; `responses.parse` with `store=False` is supported. | To verify against the OpenAI API documentation during implementation |
| F3 | A Hosted Application with Oracle-managed outbound networking (`networkMode: MANAGED`) can reach OCI Generative AI. | Observed in every LLM agent release |
| F4 | Whether Oracle-managed outbound networking can reach `api.openai.com` on the internet. | **Unknown**; acceptance criterion 6 verifies it |
| F5 | `from_env` values are read from the operator's environment, then from the tool's `.env`, and are hidden in every report. | [Manifest reference](../docs/agent-manifest-reference.md) |
| F6 | `openai.gpt-6.2-sol` is listed in `eu-frankfurt-1` with state `ACTIVE` and capability `CHAT` (`oci generative-ai model-collection list-models`). | Observed 2026-12-09, OCI CLI 3.95.0 |
| F7 | The OpenAI model identifier `gpt-6.2-sol`. | Chosen by the maintainer (2026-12-09); not verified against the OpenAI API, acceptance criterion 3 verifies it |

## Intended behavior

### LLM provider (guidelines B1, B2, Q1; template; skill)

The specification template gets a line in **Configuration**:
`LLM provider: oci (default) or openai`. When the request or the
specification does not name a provider, the draft writes `oci (default)`.

| | `oci` (default) | `openai` |
| --- | --- | --- |
| Endpoint | `https://inference.generativeai.<GENAI_REGION>.oci.oraclecloud.com/openai/v1` | Library default (OpenAI API) |
| Model variable | `GENAI_MODEL` (`value`) | `OPENAI_MODEL` (`value`) |
| Region variable | `GENAI_REGION` (`value`), guideline B1 | None; B1 does not apply, the draft writes "LLM region: not applicable (OpenAI)" |
| Authentication | `GENAI_AUTH_MODE`: `api_key` (default) with `GENAI_API_KEY` (`from_env`), or `resource_principal` | `OPENAI_API_KEY` (`from_env`) only |
| Key in the tool's `.env` | `GENAI_API_KEY` | `OPENAI_API_KEY` |
| Project | `GENAI_PROJECT_ID`, recommended | None |

Rules for both providers:

* The code calls `client.responses.parse(..., store=False)` with a Pydantic
  schema (Q1), with the timeouts of Q2. Only the client creation differs:
  one function `make_client(...)` returns the client for the provider of the
  specification.
* The code contains only the provider of the specification: no runtime
  switch, no unused variables in `agent.yaml`.
* The secret is read only from its environment variable; it is never logged
  or returned (Q3).
* A missing key or model makes `/ready` answer 503 with the cause logged
  (Q4); the client is still created at the first LLM call.
* For `openai`, the specification's **Deployment** section says that the
  question is sent to OpenAI, outside OCI, and that the developer must check
  that this is allowed for the data and by the organization's policy.
* The functional checks follow B5 for both providers.

### Example specification (`examples/ask-llm/agent-spec.md`)

A complete specification in the format of the template, in English, with
these placeholders: `{{AGENT_NAME}}`, `{{DEMO_CUSTOMER_NAME}}`,
`{{LLM_PROVIDER}}`. The agent:

* `POST /ask` with `{"question": "<text>"}`: one LLM call, synchronous, and
  `200` with `status` `answered`, `answer`, `provider` (`oci` or `openai`),
  `model`, and `error` `null`. Errors use the same schema, with `status`
  `error`, `answer` `null`, and `error` `{code, message}`
  (`INVALID_QUESTION`, `LLM_FAILED`).
* `400` when `question` is missing, not a string, empty after trimming, or
  longer than 2,000 characters; `502` when the LLM fails or answers nothing
  usable. Every response uses the same JSON schema (B3).
* Short instructions to the model: answer in the language of the question,
  in at most a few sentences.
* Access profile `public-noauth`; no database, no packaged data, no
  asynchronous jobs.
* Functional checks: an empty question → `400` (deterministic, no LLM); a
  real question → `200`, checking only `provider` (B5).
* Configuration: the provider line, the runtime variables of the table above
  for both providers, written so that `oci-agent-new` keeps only those of the
  chosen provider. Default models, which the developer may change:
  `GENAI_MODEL=openai.gpt-6.2-sol` (F6) with `GENAI_REGION` set to the
  tool's `OCI_REGION`, and `OPENAI_MODEL=gpt-6.2-sol` (F7).

The example uses no real customer name. It contains no secret and no OCID.

### Copy script (`scripts/new_from_example.sh` and `.ps1`)

```
new_from_example.sh --target DIR [--example ask-llm] [--name NAME] [--provider oci|openai]
```

* `--example`: a folder of `examples/`; default `ask-llm`. An unknown name
  lists the available examples and exits 64.
* `--target`: the new agent folder. Created when absent. When it exists it
  must hold nothing but `.git` and `.gitignore`; otherwise exit 30 with the
  files found. It must not be the tool home or inside it (exit 64).
* `--name`: the agent name, which is also the application name; default: the
  last component of `--target`. It must match
  `^[A-Za-z0-9][A-Za-z0-9._-]*$` (exit 64). The script reminds the user that
  in a shared compartment the name must be unique, for example with the
  user's initials as a prefix.
* `--provider`: `oci` (default) or `openai`.
* It writes one file, `<target>/agent-spec.md`, with the placeholders
  filled: the demo customer name comes from `tool_config.py demo-customer`.
  No other placeholder remains (checked before writing).
* It checks, without reading the value, whether the provider's key is set
  (`tool_config.py has GENAI_API_KEY` or `has OPENAI_API_KEY`) and prints
  `key: set` or `key: missing - add <NAME> to <tool home>/.env before the
  first release`. A missing key does not stop the copy.
* Closing lines: the file written, and the next steps: open the folder in a
  new Codex session and ask "Create the agent from agent-spec.md"; review or
  change `agent-spec.md` first if needed.
* Bash and PowerShell print the same lines and use the same exit codes.

Exit codes: 0 copied, 30 target not empty, 64 invalid input, 1 tool failure.

## Documentation

* `examples/ask-llm/README.md`: what the agent does, the two providers, the
  copy command for Bash and PowerShell, the next steps, and the data note for
  `openai`.
* Getting-started guides: a "Your first LLM agent" section after the
  hello-world release, with the copy command and the path to teardown.
* `.env.example`: `# OPENAI_API_KEY=` in the agent secrets, with one line
  saying it is needed only for agents with the `openai` provider.
* Agent guidelines B1, B2, Q1 and the specification template, as above;
  the `oci-agent-new` skill text where it names `GENAI_API_KEY`.
* CHANGELOG under Unreleased, with the date.

## Tests (offline)

1. Copy script, Bash and PowerShell, on temporary folders:
   * default options: the file is written, the name is the folder name, the
     provider is `oci`, no `{{` remains, the demo customer name is filled;
   * `--provider openai` and `--name`: both appear in the file;
   * a target with a file other than `.git`/`.gitignore`: exit 30, nothing
     written; a target inside the tool home: exit 64;
   * an invalid name, an unknown example, an unknown provider: exit 64;
   * key set and key missing (fake `.env`): the right `key:` line, never the
     value;
   * Bash and PowerShell outputs are equal (parity test).
2. The example specification: every section title of the template is present;
   only the three placeholders occur.
3. Guidelines and template: text checks that both providers, their variables
   and the default `oci` are described (the existing documentation tests
   style).
4. The full suite, black and pylint pass.

## Acceptance criteria

1. The copy script works as described on macOS, and on Windows (PowerShell),
   reported by the operator.
2. In a real Codex session, `oci-agent-new` turns the copied specification
   with provider `oci` into an agent whose `agent.yaml` holds only
   `GENAI_MODEL`, `GENAI_REGION`, `GENAI_AUTH_MODE` and `GENAI_API_KEY`
   (`from_env`), without asking for behavior the specification already gives.
3. The same with provider `openai`: only `OPENAI_MODEL` and `OPENAI_API_KEY`
   (`from_env`).
4. Both agents pass the local build verification (the deterministic check at
   least).
5. The `oci` agent is released, passes the remote verification, and is torn
   down.
6. The `openai` agent is released and its LLM check passes remotely, which
   proves F4; or, if the Hosted Application cannot reach the OpenAI API, the
   finding is recorded, and the documentation says that `openai` works only
   locally.
7. No secret value appears in any output, file or log line of the tests.

## Open questions

1. F4: outbound access to `api.openai.com` from a Hosted Application.
2. The OCI model `openai.gpt-6.2-sol` was seen only in `eu-frankfurt-1`.
   A workshop in another region must check that the model is listed there.

Resolved: the default models (F6, F7), chosen by the maintainer on
2026-12-09.

## Verification record

### 2026-12-09, macOS, local

* `tests/test_new_from_example.py`: 17 passed, with Bash and PowerShell 7
  (the example sections and placeholders, the guidelines and template text,
  default copy, `openai` with `--name`, not-empty target, invalid input, the
  tool home refused, identical output in both shells).
* Full suite: 654 passed. `black --check` clean; pylint 10.00/10 on the new
  helper and test.
* Manual run of both wrappers on scratch folders: the output matched the
  intended behavior; with the real tool `.env`, `key: set (GENAI_API_KEY)`
  and `key: missing` for `OPENAI_API_KEY`, no value printed (criterion 1,
  macOS part; criterion 7 for the copy script).
* Observed: an argument that starts with `-` (for example `--name -bad`) is
  rejected by the argument parser with exit 64 before the name check.

Not yet verified: criteria 2 to 6 (Codex sessions, builds, releases, outbound
access to the OpenAI API) and the Windows run of criterion 1.
