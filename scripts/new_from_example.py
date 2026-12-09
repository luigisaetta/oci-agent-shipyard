#!/usr/bin/env python3
"""
Author: L. Saetta
Date last modified: 2026-12-09
License: MIT
Description: Copy an example agent specification into a new agent folder (Spec 032).

The helper behind scripts/new_from_example.sh and .ps1. It writes only
<target>/agent-spec.md, with the agent name, the demo customer name, and the
LLM provider filled in. It runs no OCI, Docker, or network command and never
reads or prints a secret value: for the provider's key it reports only whether
the key is set.
"""

import argparse
import re
import sys
from pathlib import Path

if __package__:
    from .tool_config import (
        configuration_file,
        credential_value,
        demo_customer_name,
    )
else:
    # Direct script execution puts scripts/ on sys.path.
    from tool_config import (  # pylint: disable=import-error
        configuration_file,
        credential_value,
        demo_customer_name,
    )

TOOL_HOME = Path(__file__).resolve().parent.parent
EXAMPLES = TOOL_HOME / "examples"
SPECIFICATION = "agent-spec.md"
NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
PROVIDER_KEYS = {"oci": "GENAI_API_KEY", "openai": "OPENAI_API_KEY"}
ALLOWED_IN_TARGET = {".git", ".gitignore"}
PLACEHOLDER = re.compile(r"\{\{[A-Z_]+\}\}")
EXIT_FAILURE = 1
EXIT_NOT_EMPTY = 30
EXIT_INVALID_INPUT = 64


class InputError(Exception):
    """An invalid option value; the message is printed as is."""


class ArgumentParser(argparse.ArgumentParser):
    """Report command-line errors with the tool's invalid-input exit code."""

    def error(self, message: str) -> None:
        """Print the usage and the error, then exit 64.

        Args:
            message: The argparse error message.
        """
        self.print_usage(sys.stderr)
        print(f"{self.prog}: error: {message}", file=sys.stderr)
        raise SystemExit(EXIT_INVALID_INPUT)


def available_examples() -> list[str]:
    """Return the names of the example folders that hold a specification.

    Returns:
        Sorted folder names of examples/.
    """
    if not EXAMPLES.is_dir():
        return []
    return sorted(
        path.name for path in EXAMPLES.iterdir() if (path / SPECIFICATION).is_file()
    )


def resolve_target(raw: str) -> Path:
    """Return the absolute target folder and check that it is outside the tool home.

    Args:
        raw: The --target value.

    Returns:
        The resolved target path.

    Raises:
        InputError: When the target is the tool home or inside it, or is a file.
    """
    target = Path(raw).expanduser().resolve()
    if target == TOOL_HOME or TOOL_HOME in target.parents:
        raise InputError(
            f"The target must be outside the tool home ({TOOL_HOME}): {target}"
        )
    if target.exists() and not target.is_dir():
        raise InputError(f"The target is not a folder: {target}")
    return target


def unexpected_entries(target: Path) -> list[str]:
    """Return the entries of an existing target other than .git and .gitignore.

    Args:
        target: The agent folder.

    Returns:
        Sorted entry names; empty when the folder is absent or clean.
    """
    if not target.is_dir():
        return []
    return sorted(
        entry.name for entry in target.iterdir() if entry.name not in ALLOWED_IN_TARGET
    )


def render(template: str, values: dict[str, str]) -> str:
    """Fill the placeholders of the example specification.

    Args:
        template: The example text.
        values: Placeholder name (without braces) to value.

    Returns:
        The filled text.

    Raises:
        InputError: When a placeholder remains unfilled.
    """
    text = template
    for name, value in values.items():
        text = text.replace("{{" + name + "}}", value)
    left = sorted(set(PLACEHOLDER.findall(text)))
    if left:
        raise InputError("Unfilled placeholders in the example: " + ", ".join(left))
    return text


def parse_arguments(argv: list[str]) -> argparse.Namespace:
    """Parse the command line.

    Args:
        argv: Arguments without the program name.

    Returns:
        The parsed options.
    """
    parser = ArgumentParser(
        description="Copy an example agent specification into a new agent folder."
    )
    parser.add_argument("--target", required=True)
    parser.add_argument("--example", default="ask-llm")
    parser.add_argument("--name", default="")
    parser.add_argument("--provider", default="oci")
    return parser.parse_args(argv)


def copy_example(args: argparse.Namespace) -> int:
    """Validate the options, write the specification, and print the next steps.

    Args:
        args: The parsed options.

    Returns:
        The process exit code.
    """
    examples = available_examples()
    if args.example not in examples:
        raise InputError(
            f'Unknown example "{args.example}". Available: '
            + (", ".join(examples) or "none")
        )
    if args.provider not in PROVIDER_KEYS:
        raise InputError(
            f'Unknown provider "{args.provider}". Use one of: '
            + ", ".join(PROVIDER_KEYS)
        )
    target = resolve_target(args.target)
    name = args.name or target.name
    if not NAME_PATTERN.fullmatch(name):
        raise InputError(
            f'Invalid agent name "{name}": use letters, digits, ".", "_" and "-", '
            "starting with a letter or digit."
        )
    found = unexpected_entries(target)
    if found:
        print(f"The target folder is not empty: {target}", file=sys.stderr)
        for entry in found:
            print(f"  found: {entry}", file=sys.stderr)
        print(
            "Use a new folder, or one that holds only .git and .gitignore.",
            file=sys.stderr,
        )
        return EXIT_NOT_EMPTY
    template = (EXAMPLES / args.example / SPECIFICATION).read_text(encoding="utf-8")
    text = render(
        template,
        {
            "AGENT_NAME": name,
            "DEMO_CUSTOMER_NAME": demo_customer_name(),
            "LLM_PROVIDER": args.provider,
        },
    )
    target.mkdir(parents=True, exist_ok=True)
    destination = target / SPECIFICATION
    destination.write_text(text, encoding="utf-8")
    key = PROVIDER_KEYS[args.provider]
    print(f"Example: {args.example}")
    print(f"Agent name: {name}")
    print(f"LLM provider: {args.provider}")
    print(f"Written: {destination}")
    if credential_value(key):
        print(f"key: set ({key})")
    else:
        print(
            f"key: missing - add {key} to {configuration_file()} "
            "before the first release"
        )
    print(
        "In a shared compartment the agent name must be unique, "
        "for example with your initials as a prefix."
    )
    print("Next steps:")
    print("  1. Optional: review or change agent-spec.md in the new folder.")
    print("  2. Open the folder in a new Codex session and ask:")
    print('     "Create the agent from agent-spec.md"')
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run the helper.

    Args:
        argv: Arguments without the program name; defaults to sys.argv.

    Returns:
        The process exit code.
    """
    args = parse_arguments(sys.argv[1:] if argv is None else argv)
    try:
        return copy_example(args)
    except InputError as error:
        print(str(error), file=sys.stderr)
        return EXIT_INVALID_INPUT
    except OSError as error:
        print(f"Could not write the specification: {error}", file=sys.stderr)
        return EXIT_FAILURE


if __name__ == "__main__":
    sys.exit(main())
