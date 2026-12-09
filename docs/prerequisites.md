# Prerequisites

Everything you need before your first agent release, on one page: what your
tenancy administrator provides, what you prepare yourself, and the
constraints that organizations often add. The
[Getting started](getting-started.md) guides then take you through the setup
step by step.

## At a glance

| Who | What | Done once | Details |
| --- | --- | --- | --- |
| Tenancy administrator | A compartment, your user in an operator group, a runtime dynamic group and the IAM policies | Per tenancy, then per new compartment | [Setup for the administrator](iam-policies.md#setup-for-the-administrator) |
| Tenancy administrator | For agents that call an LLM: the API key policy, or a Generative AI project for Resource Principal | Per compartment | [Setup for the administrator](iam-policies.md#setup-for-the-administrator), step 4 |
| You | An OCI user with Console access, an API signing key and an OCIR auth token | Per user | [OCI access](#oci-access) |
| You | A workstation with Git, Python 3.11 or later, a container engine and Codex | Per workstation | [Workstation](#workstation) |
| You | Optional: a Generative AI API key, for agents that call an LLM with a key | Per user | [Agents that call an LLM](#agents-that-call-an-llm) |

Your first release can start only when both columns are complete: without
the policies, the build and the push work, but the deploy fails. The setup
check reports the missing operator permissions before you build.

## From your tenancy administrator

Send your administrator
[Setup for the administrator](iam-policies.md#setup-for-the-administrator).
It creates, once:

- the **compartment** for your agents, if you do not create it yourself;
- an **operator group** with your user, and its policies to manage
  repositories and Hosted Applications in the compartment;
- a **runtime dynamic group**, so that Hosted Applications can pull their
  image from the container registry (OCIR);
- for agents that call an LLM, the policy for **API keys** or, for
  **Resource Principal**, a Generative AI project and its policies.

Ask the administrator for:

- the **compartment name**;
- the **identity domain** of your user, if it is not `Default`;
- whether your agents call an LLM with an **API key** (simplest) or with
  **Resource Principal** (no key to manage; needs a Generative AI project).

Operators and Codex never create or change groups, dynamic groups or
policies: these are always the administrator's changes.

## OCI access

You need:

- an **OCI user** in an active tenancy, with access to the OCI Console, in a
  region where your tenancy can use OCI Generative AI Hosted Applications;
- permission to create an **API signing key** for yourself: the OCI CLI uses
  it ([Getting started, step 4](getting-started-macos-linux.md#4-connect-the-oci-cli-to-your-tenancy));
- permission to generate an **auth token** for yourself: it is the password
  of the container registry. Each user can have at most two
  ([Logging in to OCIR](ocir-login.md)).

Some organizations restrict API keys or auth tokens to some users. If the
Console does not let you create them, ask your administrator before
installing anything.

## Workstation

| Requirement | Notes |
| --- | --- |
| **Operating system** | macOS (the primary environment), Linux, or Windows with PowerShell 7.4 or later or with WSL2. |
| **Rights to install software** | Or the tools below in your organization's approved software catalog. On Windows, WSL2 or Hyper-V may need administrator rights and a restart. |
| **Git** | To download this project. |
| **Python 3.11 or later** | In a dedicated environment: Conda in the guides, or venv or pyenv. `requirements-dev.txt` also installs the OCI CLI. |
| **A container engine** | Docker Desktop; Rancher Desktop with the **Moby (`dockerd`)** engine; Docker Engine with Buildx on Linux; Podman on Windows. It must build `linux/amd64` images. |
| **Codex** | The desktop app, the Codex CLI or the Codex extension for VS Code, with an account to sign in. The skills run in Codex. |
| **Network access** | To the OCI APIs of your region, to OCIR, to PyPI (Python packages) and to Docker Hub (the base image `python:3.11-slim`). Behind a proxy, Docker, pip and the OCI CLI must each be configured for it. |

### Constraints to check first

- **Docker Desktop licence.** Docker Desktop is free only for small
  businesses, personal use, education and non-commercial open source
  projects; professional use in larger organizations requires a paid
  subscription
  ([Docker Desktop license agreement](https://docs.docker.com/subscription-billing/desktop-license/),
  consulted 2026-12-09). Without a subscription, use **Rancher Desktop** with
  the Moby engine, Docker Engine on Linux, or Podman on Windows.
- **Apple Silicon Macs (M1, M2, …).** The image must be `linux/amd64`, the
  architecture of Hosted Applications. Docker Desktop builds it by default.
  In Rancher Desktop, enable **Rosetta** with the **VZ** virtual machine type
  ([Getting started, step 1](getting-started-macos-linux.md#1-install-the-basic-tools)).
- **The tool home stays where you clone it.** The skills point to that
  folder: choose a stable location before installing them.

## Agents that call an LLM

Choose with your administrator:

| Choice | You need | Trade-off |
| --- | --- | --- |
| **API key** | A Generative AI API key, created in the OCI Console in the region of the model, in the tool's `.env` as `GENAI_API_KEY`. | Simplest, and testable on your workstation. The key is stored in the Hosted Application configuration in OCI. |
| **Resource Principal** | The OCID of the Generative AI project created by your administrator. | No key to manage. LLM calls work only once the agent runs in OCI, not in the local verification. |

An agent that calls no LLM, such as the example `hello_world`, needs
neither.

## Costs

The releases create resources in your compartment: Hosted Applications and
their deployments, container images in OCIR, and LLM calls for agents that
use a model. Remove an agent you no longer need with `oci-agent-teardown`;
it deletes the Hosted Application and its deployments, its managed storage,
the OCIR repository with its images, and the local images, after your
approval.

## Ready?

You are ready for [Getting started](getting-started.md) when:

- your administrator has confirmed the compartment and the policies;
- you can sign in to the OCI Console and create an API key and an auth
  token;
- the tools above are installed, or allowed by your organization.

The setup check of the guides (`scripts/check_setup.sh`, or
`scripts/check_setup.ps1` on Windows) then confirms the workstation, the
tool's settings, the OCI CLI, your operator permissions in the compartment
and the skills. It cannot check the runtime permissions of Hosted
Applications (the runtime dynamic group and the LLM policies): the first
release does.
