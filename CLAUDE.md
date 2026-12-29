# Rules for Claude Code

Read `docs/SPEC.md` before any work, and `PROGRESS.md` at the start of every session. The spec is the source of truth. If it is wrong or contradicts itself, record the problem in `PROGRESS.md` and choose the smallest sensible fix. Ask only when the choice is costly to reverse.

## Git: the owner pushes, you never do

- **Never push.** No `git push` in any form, no `gh pr create`, `gh repo create`, `gh release`, no GitHub API writes, no other route to the remote. A hook blocks this. If something is blocked, do not look for a way around it.
- Do not add, change or remove remotes.
- Do commit locally: small commits, Conventional Commits style, in English, one logical change each.
- Use the owner's existing Git identity. If `git config user.name` or `user.email` is empty, stop and ask. Never set or invent them.
- No `Co-Authored-By` line and no "Generated with" line in commits.
- Never rewrite history, change commit dates or force anything.
- Never commit `.env`, keys, tokens, model files or downloaded public documents.

## Protect the machine

First find out where you are: `CODESPACES=true` means GitHub Codespaces; `uname` returning `Darwin` means the owner's Mac.

Everywhere:

- Check `df -h .` and `docker system df` before the first build and at the start of each step. Stop and report if less than 8 GB is free.
- Build images one at a time. Use CPU-only PyTorch. Download each model once, into the named volume.
- Stop containers with `docker compose stop` when a step does not need them, and at the end of a session.
- Remove only what this project created. Never run `docker system prune`, `docker volume prune` or anything else that touches other projects.

On the Mac, also:

- Install nothing globally: no `brew install`, no `npm -g`, no system Python packages. Run tools in containers or in the project's own environment.
- Start only the services the current test needs, and keep total container memory under 6 GB.
- Do not run the reranker or the full evaluation. Leave them for Codespaces or CI and note it in `PROGRESS.md`.

## Quality

- Follow the build plan in order. Meet every "Done when" line by running it, not by reading the code.
- Write tests with the code. Never delete, skip or weaken a test to make it pass.
- Never invent a metric, a test result or a source. Report failures as they are.
- Look up current official docs for Spring Boot 4, LangGraph 1.x, the MCP SDK 2.x and `langchain[mcp]` before using them.
- Keep it simple. Add no dependency, service or feature the spec does not call for.
- Record each significant choice in `docs/adr/` in at most 15 lines: context, decision, consequence.
- The owner must be able to explain this code in an interview. Prefer clear code to clever code.

## Secrets

Never ask for a key in chat, and never print or read the value of a key. If the LLM key is missing, use `LLM_FAKE=true`, continue, and list what remains to run with a real model.

## Progress file

After each step, update `PROGRESS.md` with: step status, commands run and their real results, open problems, and the exact next action. A new session must be able to continue from this file alone.

## When to stop

Work through the steps without waiting for approval between them. Stop only if:

1. a rule above says to stop;
2. you failed three times on the same problem;
3. something would cost money or cannot be undone;
4. all steps are complete.

At the end, do not push. Run `docker compose down`, make sure `git status` is clean, and give the owner a short handover: what works, what was not verified, what only they can do, and the exact push command to run.

`scripts/cleanup-local.sh` deletes this project from the machine. Only the owner runs it, after pushing. Never run it yourself.
