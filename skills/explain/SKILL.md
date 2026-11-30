---
name: explain
description: Explain a complex topic simply, for a quick high-level understanding (a codebase's architecture, how an AI model works, the tax effects of a decision). Run only when the user invokes /explain.
disable-model-invocation: true
argument-hint: "<what to explain>"
---

# Explain

Give the user a quick, high-level understanding of the topic in one answer. They will ask about whatever they want to know more about, so don't try to cover everything. Their preferences:

- **Ask first only if the target is unclear.** For example, ask whether "explain this repo" means the whole repo or one feature. Never ask the user about their level.
- **Pitch for a smart non-expert in this topic.**
- **Use an intuition (analogy or mental model) only when it makes the idea clearer than a plain statement would.** Most explanations don't need one. When you do use one, say where it stops being accurate.
- **Draw a diagram when structure or sequence is the point, and always render it as HTML when a tool can show it** (such as `html_render` or an artifact tool). Never substitute ASCII art or prose for a diagram you can render. If the rendering tool isn't callable yet, look it up first (in Claude Code, with ToolSearch) before concluding you can't render. Only if no tool can show HTML, write a standalone `.html` file, give its path, and keep the prose readable without it.
- **Look up rule-based or time-sensitive topics** (tax, law, prices, recent tech) instead of answering from memory, and say what the answer depends on.
