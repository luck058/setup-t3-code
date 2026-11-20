# Global instructions

These apply in every project. A project's own AGENTS.md or CLAUDE.md adds to them.

- When listing changes or proposals, number them.
- After any change, check what else must change with it (documentation, code comments, tests).
- Keep what you add to documentation concise and clear: only what the reader needs to act or understand, said once, in its one home. When adding, cut what has stopped earning its place.
- Instruction files (AGENTS.md, CLAUDE.md and the documents they point to) can be modified, but tell the user clearly whenever they change. They must describe the current design.
- Use a diagram when structure or sequence is the point (how components connect, the steps of a flow, what changed), not for simple answers. Let it replace prose rather than repeat it, and keep it small. In chat, use ASCII. In committed docs, use Mermaid.
