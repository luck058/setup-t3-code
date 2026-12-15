# AGENTS.md

## Purpose

This repo is the source of truth for the owner's T3 Code agent setup:

- Skills
- Global instructions (CLAUDE.md / AGENTS.md defaults)
- Settings and hooks
- MCP servers
- Subagent definitions

It targets **Claude Code** and **Codex** on the owner's personal machine, and
Claude Code alone on their work machine (the `work` profile). Most of it
doesn't exist yet.
Agents work together here to design, build, and refine it.

## Installing

`install.sh` symlinks files here into each agent's config location; never
copy them by hand. Keep the repo as the source of truth. T3 Code settings are
the exception: the app rewrites its own file, so `install.sh` merges
`t3/settings.json` (and `t3/settings.<profile>.json` if present) into it. Put only
portable preferences there, never machine IDs or UI state. Global instructions
for both agents live in `defaults/AGENTS.md`; work-only additions live in
`defaults/work.md`, subagent definitions in `agents/`, and the work profile's
credit-guard launcher and proxy in `credit-guard/` (see README). A change must
keep the personal profile working unchanged.
