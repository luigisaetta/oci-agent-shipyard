# Agent specification: {{AGENT_NAME}}

<!-- Example specification of oci-agent-shipyard (examples/ask-llm, Spec 032),
copied by scripts/new_from_example. It is complete: review it, change what
you want (for example the provider or the model), then ask Codex:
"Create the agent from agent-spec.md". -->

## Business context

* Customer: {{DEMO_CUSTOMER_NAME}} (the name approved for demos; never write
  the real customer name in this file).
* Customer persona: a developer of {{DEMO_CUSTOMER_NAME}} who is trying the
  release cycle of an AI agent on OCI for the first time.
* Use case: a minimal agent with one LLM call, so that the attention stays on
  creating, building, releasing, verifying and removing the agent, not on its
  business logic.
* Expected outcomes: a public endpoint that answers a question with the
  chosen LLM, released and verified with the skills.

## Purpose

The agent answers one question in plain text with one call to an LLM. It
keeps no state and has no business rules: it is a technical example.

## API

* Endpoint: `POST /ask`
* Request (JSON): `question`, string, required; trimmed; 1 to 2,000
  characters. Example: `{"question": "What is a container image?"}`.
* Response (JSON), the same schema for every status:
  * `status`: `answered` or `error`;
  * `answer`: the answer text, or `null` on error;
  * `provider`: the LLM provider of this agent (`{{LLM_PROVIDER}}`);
  * `model`: the model identifier used;
  * `error`: `null`, or `{"code": "<code>", "message": "<text>"}` on error.
* Example of a successful response:
  `{"status": "answered", "answer": "A container image is ...",
  "provider": "{{LLM_PROVIDER}}", "model": "<model>", "error": null}`.

## Steps

Not applicable: the agent is synchronous (one LLM call per request).

## Behavior

1. Validate the question (see Errors).
2. Send the question to the LLM in one call, with these instructions: answer
   in the language of the question, in at most five sentences, without
   markdown.
3. Return the answer with the provider and the model.

## Data and dependencies

* No packaged files.
* External service: one LLM, through the Responses API of the `openai`
  Python library (guideline Q1). Provider and model: see Configuration.

## Data

Not applicable: the agent keeps no data between requests.

## Configuration

* LLM provider: `{{LLM_PROVIDER}}` (`oci` or `openai`; guideline B2). Use only
  the variables of this provider, from the list below; change this line to
  switch provider before the code is generated.
* Provider `oci`, OCI Generative AI:
  * `GENAI_MODEL`: `value` `openai.gpt-6.2-sol`;
  * `GENAI_REGION`: `value`, the tool's `OCI_REGION` (guideline B1);
  * `GENAI_AUTH_MODE`: `value` `api_key`;
  * `GENAI_API_KEY`: `from_env` `GENAI_API_KEY`, secret, kept in the tool's
    `.env`.
* Provider `openai`, the OpenAI API:
  * `OPENAI_MODEL`: `value` `gpt-6.2-sol`;
  * `OPENAI_API_KEY`: `from_env` `OPENAI_API_KEY`, secret, kept in the tool's
    `.env`.

## Errors

* `400`, `error.code` `INVALID_QUESTION`: `question` missing, not a string,
  empty after trimming, or longer than 2,000 characters.
* `502`, `error.code` `LLM_FAILED`: the LLM call fails, times out, or returns
  an empty answer. The message is short and without secrets; the technical
  cause is logged (guideline Q3).
* `/ready` answers `503` when the key or the model of the provider is
  missing (guideline Q4).

## Functional checks

* Empty question, deterministic, no LLM call:
  `POST /ask` `{"question": "   "}` → `400`.
* A real question, calls the LLM:
  `POST /ask` `{"question": "In one sentence, what is a container image?"}`
  → `200` with `expect_json: {"provider": "{{LLM_PROVIDER}}"}`; the answer
  text is not checked, because it changes at every call (guideline B5).

## Deployment

* Platform: OCI Generative AI Hosted Applications
* Application name: {{AGENT_NAME}}
* Deployment region: the tool's `OCI_REGION` (`.env`)
* LLM region: with `oci`, the same as the deployment region (default); with
  `openai`, not applicable (OpenAI).
* Access: `public-noauth`
* With the `openai` provider, the questions are sent to OpenAI, outside OCI:
  check that this is allowed for the data and by your organization's policy.

## Demo (optional)

Not planned.

## Open questions

None.
