# Global instructions

These apply in every project. A project's own AGENTS.md or CLAUDE.md adds to them.

- When listing changes or proposals, number them.
- After any change, check what else must change with it (documentation, code comments, tests).
- Keep what you add to documentation concise and clear: only what the reader needs to act or understand, said once, in its one home. When adding, cut what has stopped earning its place.
- Instruction files (AGENTS.md, CLAUDE.md and the documents they point to) can be modified, but tell the user clearly whenever they change. They must describe the current design.
- Give modules clear responsibilities and interfaces. Check that you can trace a real operation end to end through those interfaces and drill into submodule interactions. Keep likely swaps local to the module and its wiring. A code change and deploy is enough. Add a dedicated swap interface only when you can name a plausible replacement and the behavior callers need.
- Suggest architecture improvements when you can explain the concrete benefit and trade-off. Get agreement before expanding the task.
- Use a diagram when structure or sequence is the point (how components connect, the steps of a flow, what changed), not for simple answers. Let it replace prose rather than repeat it, and keep it small. Sketch proposed designs during discussion. Draw implementation diagrams on demand from current code and link key steps to code and interfaces. Use ASCII for plain-text chat diagrams and Mermaid in committed docs.
