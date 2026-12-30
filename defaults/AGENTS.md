# Global instructions

These apply in every project. A project's own AGENTS.md or CLAUDE.md adds to them.

- When listing changes or proposals, number them.
- Make every message to the user (progress update, decision request or final reply) understandable on its own. Name each issue in plain words, and when asking for a decision, say what the choices are and what each affects. Use an internal label (a finding or call ID, a ticket number) only with its meaning in the same message.
- After any change, check what else must change with it (documentation, code comments, tests).
- Match the project's conventions and reuse existing code before adding new code. Before calling work done, reread your diff in context: remove code it made obsolete, keep names and control flow plain, comment only the non-obvious why, and check that each changed test would fail without the change. Keep cleanup within the task; propose wider refactors with their benefit.
- Keep what you add to documentation concise and clear: only what the reader needs to act or understand, said once, in its one home. When adding, cut what has stopped earning its place.
- Instruction files (AGENTS.md, CLAUDE.md and the documents they point to) can be modified, but tell the user clearly whenever they change. They must describe the current design.
- Give each module one clear responsibility and a small interface. Test the design by following a real operation end to end through those interfaces, then opening any module to see how its parts work together.
- Make the parts most likely to be replaced swappable by editing only that module and the code that wires it in, then deploying. Support runtime switching only when there's a concrete reason. Add a separate swap abstraction only when you can name a realistic replacement and say what callers need from it.
- Suggest architecture improvements when you can state the concrete benefit and cost. Ask before widening the task to make them.
- For facts that change (tools, products, prices, model capabilities, this machine or the owner's setup), check before answering and say what you couldn't confirm. Local facts: read the file or run a read-only command. T3 Code: first find out which client, versions and connection the owner uses (ask if you can't tell), then read `docs/user/` in github.com/pingdotgg/t3code at the installed tag (`t3 --version`), and the source when the docs don't cover it. Claude Code: the `claude-code-guide` agent or code.claude.com/docs/llms.txt. A skill: its installed SKILL.md. Otherwise the product's official docs, then search.
- Use a diagram when structure or sequence is the point (how components connect, the steps of a flow, what changed), not for simple answers, and keep it small. Sketch non-trivial designs; for existing code, draw from the current code and tie each step to its file and interface. To show how a software system fits together, make it a C4 container diagram (level 2). Show it as HTML where the client can (in T3 Code, `html_render`; Claude Code lists it by name only, so first load it with ToolSearch `select:mcp__t3-code__html_preview,mcp__t3-code__html_render`), otherwise in the best format available. In committed docs, use Mermaid.
- Unless a diagram is obviously self-contained, explain it in text as well (the text adds to the diagram, never replaces it): before it, a sentence or two on what it shows, why it is there and how to read it; after it, the parts that matter and what they mean, without narrating every box. `html_render` shows the page above your reply, so put the introduction at the top of the page itself, as plain text, and the explanation in the reply.

## Docker

- On rootless Docker (`docker info` lists `rootless` under Security Options), run containers that mount the workspace as their default root user, not `--user`: container root maps to you, so files keep your ownership.
- Publish ports on `127.0.0.1` only; pass `--rm` to throwaway containers.
- Never mount `~/.ssh`, `~/.claude`, `~/.codex` or `~/.t3`, and never pass `--cgroup-parent` or `--security-opt no-new-privileges=false`.
- Check `docker info` for memory and CPU limits before heavy builds or parallel containers.
