# Example: ask-llm

A ready-made specification for `oci-agent-new`
([Spec 032](../../specs/032-example-agent-and-llm-provider.md)): a minimal
agent with `POST /ask` that answers a question with one LLM call. Use it for
a first agent with an LLM, or for a workshop, when every participant must get
the same agent.

This folder holds only the specification. `oci-agent-new` writes the code in
your agent folder.

## LLM provider

Both providers are called through the Responses API of the `openai` Python
library.

| Provider | Model (default) | Key in the tool's `.env` |
| --- | --- | --- |
| `oci` (default) | `openai.gpt-6.2-sol`, in the tool's `OCI_REGION` | `GENAI_API_KEY` |
| `openai` | `gpt-6.2-sol` | `OPENAI_API_KEY` |

With `openai`, the questions are sent to OpenAI, outside OCI. Check that this
is allowed for the data and by your organization's policy.

## Use it

1. Copy the specification into a new agent folder, outside the tool home.
   Choose a name that is unique in the compartment, for example with your
   initials as a prefix.

   macOS and Linux:

   ```bash
   ~/Progetti/oci-agent-shipyard/scripts/new_from_example.sh --target ~/Progetti/ls-ask-llm
   ```

   Windows (PowerShell 7):

   ```powershell
   & "$HOME\Projects\oci-agent-shipyard\scripts\new_from_example.ps1" -Target "$HOME\Projects\ls-ask-llm"
   ```

   Add `--provider openai` (`-Provider openai`) for the OpenAI API, and
   `--name NAME` (`-Name NAME`) for a name other than the folder name. The
   script says whether the provider's key is set, without showing it.
2. Put the key in the tool's `.env` if the script says `key: missing`.
3. Optional: read and change `agent-spec.md` in the new folder, for example
   the model.
4. Open the folder in a new Codex session and ask:
   "Create the agent from agent-spec.md".
5. Continue as for every agent: build, push, deploy, verify, and at the end
   teardown. See the getting-started guide for
   [macOS and Linux](../../docs/getting-started-macos-linux.md) or
   [Windows](../../docs/getting-started-windows.md), step 10.
