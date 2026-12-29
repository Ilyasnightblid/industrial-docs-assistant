"""PreToolUse hook: stop Claude Code from pushing. The owner pushes by hand.

Exit code 2 blocks the command and shows the message to Claude.
This also catches forms the deny rules miss, such as `git -C . push`
or `sh -c 'git push'`.
"""
import json
import os
import re
import shlex
import sys

MESSAGE = "Blocked: only the owner pushes to GitHub. Commit locally and continue."
# Git global options that take a separate value.
WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
SEPARATOR = re.compile(r"^[;&|()<>]+$")
CLEANUP = "cleanup-local.sh"


def tokens_of(command):
    lexer = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=";&|()<>")
    lexer.whitespace_split = True
    lexer.commenters = ""
    return list(lexer)


def is_blocked(command, depth=0):
    try:
        tokens = tokens_of(command)
    except ValueError:  # unbalanced quotes: be strict
        return bool(re.search(r"\bgit\b.*\b(push|send-pack)\b", command, re.S))

    for i, token in enumerate(tokens):
        name = os.path.basename(token.strip("`$"))
        if name == "git":
            j = i + 1
            while j < len(tokens) and tokens[j].startswith("-"):
                j += 2 if tokens[j] in WITH_VALUE else 1
            if j < len(tokens) and tokens[j].strip("`") in ("push", "send-pack"):
                return True
        if name == CLEANUP and (
            i == 0
            or SEPARATOR.match(tokens[i - 1])
            or os.path.basename(tokens[i - 1]) in ("bash", "sh", "zsh", "source", ".")
        ):
            return True
        # Look inside `sh -c "..."`, `bash -lc "..."` and `eval "..."`.
        previous = tokens[i - 1] if i else ""
        if depth < 3 and " " in token and (re.match(r"^-\w*c$", previous) or previous == "eval"):
            if is_blocked(token, depth + 1):
                return True
    return False


def main():
    try:
        command = json.load(sys.stdin).get("tool_input", {}).get("command", "")
    except (json.JSONDecodeError, AttributeError):
        return 0
    if is_blocked(command):
        print(MESSAGE, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
