# LangStore

- Before each new repository task, run `git status --porcelain=v1 --untracked-files=all`; if staged, unstaged, untracked, or conflicted changes exist, stop before editing or switching branches and ask whether to continue on the current branch, explaining the risk of mixing work.
- Use a task branch for implementation; never commit directly to main. Preserve unrelated changes; never stash, discard, push, or merge without permission.
- Implement only requested work; planning is not permission to implement. Prefer small changes without speculative abstractions or unrelated refactors.
- Handle failures explicitly, protect user isolation and secrets, and never treat exposure as proof of understanding.
- Run relevant available checks; report changes, results, and limitations honestly.
- Never commit code without approval

## Agent skills

### Issue tracker

For ticket operations in the Tuttly Linear project, read [Issue tracker](docs/agents/issue-tracker.md).

### Triage labels

Before triaging a ticket, read [Triage labels](docs/agents/triage-labels.md).

### Domain docs

Before exploring a domain change, read [Domain docs](docs/agents/domain.md) for the single-context layout.
