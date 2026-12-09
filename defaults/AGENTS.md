# Global instructions

These apply in every project. A project's own AGENTS.md or CLAUDE.md adds to them.

- When listing changes or proposals, number them.
- After any change, check what else must change with it (documentation, code comments, tests).
- Match the project's conventions and reuse existing code before adding new code. Before calling work done, reread your diff in context: remove code it made obsolete, keep names and control flow plain, comment only the non-obvious why, and check that each changed test would fail without the change. Keep cleanup within the task; propose wider refactors with their benefit.
- Keep what you add to documentation concise and clear: only what the reader needs to act or understand, said once, in its one home. When adding, cut what has stopped earning its place.
- Instruction files (AGENTS.md, CLAUDE.md and the documents they point to) can be modified, but tell the user clearly whenever they change. They must describe the current design.
- Give each module one clear responsibility and a small interface. Test the design by following a real operation end to end through those interfaces, then opening any module to see how its parts work together.
- Make the parts most likely to be replaced swappable by editing only that module and the code that wires it in, then deploying. Support runtime switching only when there's a concrete reason. Add a separate swap abstraction only when you can name a realistic replacement and say what callers need from it.
- Suggest architecture improvements when you can state the concrete benefit and cost. Ask before widening the task to make them.
- Use a diagram when structure or sequence is the point (how components connect, the steps of a flow, what changed), not for simple answers. Let it replace prose rather than repeat it, and keep it small. When proposing a non-trivial design, sketch it. When asked how existing code works, draw it from the current code and tie each key step to the file and interface that implements it. Use the best-suited format available, such as an HTML diagram where one can be shown. In committed docs, use Mermaid.

## Docker

- On rootless Docker (`docker info` lists `rootless` under Security Options), run containers that mount the workspace as their default root user, not `--user`: container root maps to you, so files keep your ownership.
- Publish ports on `127.0.0.1` only; pass `--rm` to throwaway containers.
- Never mount `~/.ssh`, `~/.claude`, `~/.codex` or `~/.t3`, and never pass `--cgroup-parent` or `--security-opt no-new-privileges=false`.
- Check `docker info` for memory and CPU limits before heavy builds or parallel containers.
