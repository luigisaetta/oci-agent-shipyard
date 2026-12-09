"""
Author: L. Saetta
Date last modified: 2026-12-09
License: MIT
Description: Test the example specification, the copy script in both shells, and the
LLM provider guidelines (Spec 032).
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "ask-llm" / "agent-spec.md"
TEMPLATE = ROOT / "skills" / "oci-agent-new" / "assets" / "agent-spec.template.md"
GUIDELINES = ROOT / "skills" / "oci-agent-new" / "references" / "agent-guidelines.md"
BASH = shutil.which("bash")
PWSH = shutil.which("pwsh")
SECRET = "secret-value-never-printed"
PLACEHOLDERS = {"{{AGENT_NAME}}", "{{DEMO_CUSTOMER_NAME}}", "{{LLM_PROVIDER}}"}


def _shells() -> list[str]:
    shells = []
    if BASH:
        shells.append("bash")
    if PWSH:
        shells.append("pwsh")
    return shells


@pytest.fixture(name="environment")
def environment_fixture(tmp_path: Path) -> dict[str, str]:
    """Return an environment whose tool .env holds only GENAI_API_KEY."""
    tool_env = tmp_path / "tool.env"
    tool_env.write_text(
        f"OCI_REGION=eu-frankfurt-1\nGENAI_API_KEY={SECRET}\n", encoding="utf-8"
    )
    environment = {
        key: value
        for key, value in os.environ.items()
        if key not in {"GENAI_API_KEY", "OPENAI_API_KEY", "DEMO_CUSTOMER_NAME"}
    }
    environment["PATH"] = (
        f"{Path(sys.executable).parent}{os.pathsep}{environment.get('PATH', '')}"
    )
    environment["OCI_AGENT_PYTHON"] = sys.executable
    environment["OCI_AGENT_ENV_FILE"] = str(tool_env)
    return environment


def run(
    shell: str, environment: dict[str, str], **options: str
) -> subprocess.CompletedProcess[str]:
    """Run the Bash or PowerShell wrapper with long options given as keywords."""
    if shell == "bash":
        command = [str(BASH), str(ROOT / "scripts" / "new_from_example.sh")]
        for key, value in options.items():
            command += [f"--{key}", value]
    else:
        command = [
            str(PWSH),
            "-NoProfile",
            "-File",
            str(ROOT / "scripts" / "new_from_example.ps1"),
        ]
        for key, value in options.items():
            command += [f"-{key.capitalize()}", value]
    return subprocess.run(
        command, env=environment, capture_output=True, text=True, check=False
    )


def _normalized(result: subprocess.CompletedProcess[str], tmp_path: Path) -> str:
    """Return the output with the temporary path replaced, for comparisons."""
    return (result.stdout + result.stderr).replace(str(tmp_path.resolve()), "<tmp>")


def test_example_has_every_template_section_and_only_known_placeholders() -> None:
    """The example follows the template, so oci-agent-new reads it as a spec."""
    example = EXAMPLE.read_text(encoding="utf-8")
    template = TEMPLATE.read_text(encoding="utf-8")
    sections = re.findall(r"^## .+$", template, re.MULTILINE)
    assert sections
    for section in sections:
        assert section in example
    assert set(re.findall(r"\{\{[A-Z_]+\}\}", example)) == PLACEHOLDERS
    for value in ("openai.gpt-6.2-sol", "gpt-6.2-sol", "POST /ask"):
        assert value in example
    assert "ocid1." not in example


def test_guidelines_and_template_describe_both_providers() -> None:
    """B2 names both providers, the default, and the variables of each."""
    guidelines = GUIDELINES.read_text(encoding="utf-8")
    for phrase in (
        "`oci` (default) or `openai`",
        "LLM provider: oci (default)",
        "OPENAI_MODEL",
        "OPENAI_API_KEY",
        "LLM region: not applicable (OpenAI)",
        "../../../specs/032-example-agent-and-llm-provider.md",
    ):
        assert phrase in guidelines
    template = TEMPLATE.read_text(encoding="utf-8")
    assert "* LLM provider: `oci` (default) or `openai`" in template
    assert "`OPENAI_API_KEY` with `from_env`" in template
    environment_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "# OPENAI_API_KEY=" in environment_example


@pytest.mark.parametrize("shell", _shells())
def test_default_copy(shell: str, environment: dict[str, str], tmp_path: Path) -> None:
    """Default options: folder name, provider oci, demo customer, key set."""
    target = tmp_path / "ls-ask-llm"
    result = run(shell, environment, target=str(target))
    assert result.returncode == 0, result.stdout + result.stderr
    text = (target / "agent-spec.md").read_text(encoding="utf-8")
    assert "{{" not in text
    assert "# Agent specification: ls-ask-llm" in text
    assert "* Application name: ls-ask-llm" in text
    assert "* Customer: Supremo" in text
    assert "* LLM provider: `oci`" in text
    assert "key: set (GENAI_API_KEY)" in result.stdout
    assert SECRET not in result.stdout + result.stderr
    assert sorted(path.name for path in target.iterdir()) == ["agent-spec.md"]


@pytest.mark.parametrize("shell", _shells())
def test_openai_provider_and_name(
    shell: str, environment: dict[str, str], tmp_path: Path
) -> None:
    """The provider and the name reach the file; a missing key is reported."""
    target = tmp_path / "folder"
    target.mkdir()
    (target / ".gitignore").write_text("x\n", encoding="utf-8")
    (target / ".git").mkdir()
    environment["DEMO_CUSTOMER_NAME"] = "Acme Demo"
    result = run(
        shell, environment, target=str(target), provider="openai", name="my-agent"
    )
    assert result.returncode == 0, result.stdout + result.stderr
    text = (target / "agent-spec.md").read_text(encoding="utf-8")
    assert "* LLM provider: `openai`" in text
    assert "* Application name: my-agent" in text
    assert "* Customer: Acme Demo" in text
    assert "key: missing - add OPENAI_API_KEY to" in result.stdout
    assert environment["OCI_AGENT_ENV_FILE"] in result.stdout


@pytest.mark.parametrize("shell", _shells())
def test_not_empty_target(
    shell: str, environment: dict[str, str], tmp_path: Path
) -> None:
    """Exit 30 lists the files found and writes nothing."""
    target = tmp_path / "busy"
    target.mkdir()
    (target / "app.py").write_text("", encoding="utf-8")
    result = run(shell, environment, target=str(target))
    assert result.returncode == 30
    assert "found: app.py" in result.stderr
    assert not (target / "agent-spec.md").exists()


@pytest.mark.parametrize("shell", _shells())
@pytest.mark.parametrize(
    "options, message",
    [
        ({"provider": "azure"}, 'Unknown provider "azure"'),
        ({"example": "missing"}, 'Unknown example "missing". Available: ask-llm'),
        ({"name": "bad/name"}, 'Invalid agent name "bad/name"'),
    ],
)
def test_invalid_input(
    shell: str,
    environment: dict[str, str],
    tmp_path: Path,
    options: dict[str, str],
    message: str,
) -> None:
    """Invalid values exit 64 with a message and write nothing."""
    target = tmp_path / "agent"
    result = run(shell, environment, target=str(target), **options)
    assert result.returncode == 64
    assert message in result.stderr
    assert not target.exists()


@pytest.mark.parametrize("shell", _shells())
def test_target_inside_tool_home(shell: str, environment: dict[str, str]) -> None:
    """The tool home and its descendants are refused."""
    result = run(shell, environment, target=str(ROOT / "agents" / "x"))
    assert result.returncode == 64
    assert "must be outside the tool home" in result.stderr
    assert not (ROOT / "agents").exists()


@pytest.mark.skipif(not (BASH and PWSH), reason="needs both bash and pwsh")
def test_bash_and_powershell_print_the_same(
    environment: dict[str, str], tmp_path: Path
) -> None:
    """Both wrappers run the same helper, so the output is identical."""
    outputs = []
    for shell in ("bash", "pwsh"):
        target = tmp_path / shell / "same-agent"
        result = run(shell, environment, target=str(target), provider="openai")
        assert result.returncode == 0
        outputs.append(_normalized(result, tmp_path).replace(f"/{shell}/", "/"))
    assert outputs[0] == outputs[1]
