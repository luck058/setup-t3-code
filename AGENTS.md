# AGENTS.md

## Purpose

This repo is the source of truth for the owner's T3 Code agent setup:

- Skills
- Global instructions (CLAUDE.md / AGENTS.md defaults)
- Settings and hooks
- MCP servers
- Subagent definitions

It targets **Claude Code** and **Codex**. Most of it doesn't exist yet.
Agents work together here to design, build, and refine it.

## Installing

Files here are linked into each agent's config location by a symlink
script, not copied by hand. Keep the repo as the source of truth. The
script is still to be written.

## Working here

- Make one branch and one PR for each skill or change.
- After a PR merges, delete its local branch and verify that GitHub deleted
  its remote branch.
- Keep each skill self-contained, in its own directory.
- Record what a skill is for and when it should trigger.
- If the goal of a change is unclear, ask the owner first.
