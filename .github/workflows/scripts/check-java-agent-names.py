#!/usr/bin/env python3
"""Checks that the Markdown files name each Java agent, as AGENTS.md requires.

A bare "Java agent" or "the Java agent" can mean the DDOT SDK Java agent, the upstream OpenTelemetry Java agent, or
the Datadog `dd-trace-java` agent, and "agent" alone can be read as the Datadog Agent. Each mention of "Java agent"
must be qualified, or be generic, as in "a Java agent" or "two Java agents". Code blocks and inline code are skipped.

Usage: check-java-agent-names.py [Markdown files...]. Without arguments, it checks every Markdown file that git tracks.
"""
import re
import subprocess
import sys

# Qualifiers that name one Java agent, and generic determiners, allowed right before "Java agent"
ALLOWED_BEFORE = re.compile(
    r"(DDOT SDK|upstream OpenTelemetry|OpenTelemetry SDK"
    r"|\b(?:a|an|one|two|each|any|every|no|another|second)) $",
    re.IGNORECASE,
)
MENTION = re.compile(r"\bJava agents?\b", re.IGNORECASE)
FENCE = re.compile(r"^(```|~~~).*?^\1", re.MULTILINE | re.DOTALL)
INLINE_CODE = re.compile(r"`[^`\n]+`")


def check(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    # Blank out code blocks and inline code, keeping the offsets, so that the line numbers stay right
    blank = lambda m: re.sub(r"[^\n]", " ", m.group(0))
    text = INLINE_CODE.sub(blank, FENCE.sub(blank, text))
    flat = text.replace("\n", " ")
    errors = []
    for m in MENTION.finditer(flat):
        before = re.sub(r"\s+", " ", flat[max(0, m.start() - 60):m.start()])
        if not ALLOWED_BEFORE.search(before):
            line = text.count("\n", 0, m.start()) + 1
            errors.append(f"{path}:{line}: unqualified \"{m.group(0)}\" after \"...{before.strip()[-40:]}\"")
    return errors


def main():
    paths = sys.argv[1:] or subprocess.run(
        ["git", "ls-files", "*.md"], capture_output=True, text=True, check=True
    ).stdout.split()
    errors = [e for p in paths for e in check(p)]
    for e in errors:
        print(e)
    if errors:
        print(
            "\nName the Java agent: \"DDOT SDK Java agent\", \"upstream OpenTelemetry Java agent\", or "
            "\"Datadog `dd-trace-java` agent\" (AGENTS.md, Documentation guidelines).",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
