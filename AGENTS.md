# Your Move MCP

## Project context

- At the start of each new project session, read `ROADMAP.md` from the repository root to identify the active milestone, then read its linked checklist. From `chess_server/`, the roadmap is at `../ROADMAP.md`. Read any other Markdown instructions, checklists, and skill files relevant to the task. Follow any component-specific `AGENTS.md` in scope.
- `chess_server/` owns game state, move validation, the MCP tools, and the in-chat board served as an MCP App. `web/` provides a Node dev container for board frontend work. Engine analysis and benchmarking belong to a separate project, as the roadmap describes. Clients use the chess backend as the source of truth.
- When the dev container opens only `chess_server/`, use its local instructions and milestone checklist to resume.

## Working on changes

- Inspect the existing code and Git status before editing. Make routine code, test, and documentation changes within scope without asking for approval. Preserve unrelated work.
- Work iteratively. Start with the simplest solution that works and add only the logic needed for the current change.
- Keep code modular. Give each class and function a single responsibility, and keep class declarations and function signatures concise.
- Focus tests on business logic. Prefer integration tests when they cover the same behavior as unit tests.
- Run relevant checks and update the milestone checklist with verified results and remaining blockers.
- Keep credentials, Codex account state, local environment files with secrets, and generated dependencies out of version control.

## Git and the dev container

- Use a single Git repository at the Your Move MCP root. Check it with `git rev-parse --show-toplevel`. If the container sees only `chess_server/` and cannot see the root repository, perform Git operations from the host repo or reopen the container with the repository root mounted. The container can still use `chess_server/` as its working directory.
- If Git has never been initialized, initialize it at the project root. Review `.gitignore` and staged changes before the first commit.
- Use the existing Git identity. If the container lacks one, use the user's provided name and email in repo-local config. Keep the host's global configuration intact.
- Stage only files relevant to the task. Review `git diff --cached` before committing. Use focused commits with descriptive messages when asked to commit. Show the user the exact proposed commit message and wait for their approval before creating the commit. Use the approved wording.

## Remote repository

- Check `git remote -v` before adding or using a remote. If `origin` is missing, use the exact URL supplied by the user. Preserve an existing remote unless the user asks to change it.
- When asked to sync, fetch and inspect the current branch and upstream before integrating remote changes. If histories have diverged or work overlaps, preserve local changes and explain the conflict before rewriting history.
- When asked to push, confirm the destination branch and remote from the request or existing upstream. For a new branch with no upstream, use `git push -u origin <branch>` when `origin` is the intended destination.
- Ask before publishing to a new remote, force-pushing, deleting remote branches, or discarding uncommitted work. Keep tokens and private keys out of remote URLs, logs, and repo files.
