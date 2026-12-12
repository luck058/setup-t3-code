<img src="assets/icon.svg" width="64" height="64" alt="">

# setup-t3-code

Created in [T3 Code](https://t3.codes).

## Install

```bash
./install.sh --profile personal  # link each skills/<name>/ into ~/.claude/skills and ~/.agents/skills,
                                # and defaults/AGENTS.md as ~/.claude/CLAUDE.md and ~/.codex/AGENTS.md
./install.sh --profile work     # Claude Code only: no Codex links, no discover, plus defaults/work.md
                                # as a user rule and the cross-check-reviewer subagent (Opus, medium)
./install.sh                    # the remembered profile, or personal if none was chosen
./install.sh --dry-run          # show what would change
./install.sh --uninstall
```

The installer remembers the profile, so later runs need no flag. On a work
machine, cross-check uses the `cross-check-reviewer` subagent as a
same-provider checker instead of Sol.

Each skill and global file is a symlink back to this repo, so edits here take effect at once.
Other entries in those directories are left alone. Re-run after adding or
removing a skill.

T3 Code settings work differently. T3 Code rewrites its own `settings.json`, so
the installer merges `t3/settings.json` into it instead of linking. A
`t3/settings.<profile>.json`, if present, is applied on top, and other keys are
kept. The merge goes one way: after changing a shared setting in the T3 Code UI,
copy it into `t3/settings.json`, then re-run the installer on your other machines.
If T3 Code is running, restart it to load the merged settings.

## License

[MIT](LICENSE). `skills/unslop` keeps its own MIT licence from pstack.
