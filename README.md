<img src="assets/icon.svg" width="64" height="64" alt="">

# setup-t3-code

Created in [T3 Code](https://t3.codes).

## Install

```bash
./install.sh --profile personal  # link each skills/<name>/ (except the work-only powerpoint-live) into
                                # ~/.claude/skills and ~/.agents/skills,
                                # and defaults/AGENTS.md as ~/.claude/CLAUDE.md and ~/.codex/AGENTS.md
./install.sh --profile work     # Claude Code only: no Codex links, no discover, plus powerpoint-live and defaults/work.md
                                # as a user rule, the cross-check-reviewer subagent (Sonnet, high)
                                # and credit-guard (below)
./install.sh                    # the remembered profile, or personal if none was chosen
./install.sh --dry-run          # show what would change
./install.sh --uninstall
```

The installer remembers the profile, so later runs need no flag. On a work
machine, cross-check uses the `cross-check-reviewer` subagent as a
same-provider checker instead of Astra.

Each skill and global file is a symlink back to this repo, so edits here take effect at once.
Other entries in those directories are left alone. Re-run after adding or
removing a skill.

T3 Code settings work differently. T3 Code rewrites its own `settings.json`, so
the installer merges `t3/settings.json` into it instead of linking. A
`t3/settings.<profile>.json`, if present, is applied on top, and other keys are
kept. The merge goes one way: after changing a shared setting in the T3 Code UI,
copy it into `t3/settings.json`, then re-run the installer on your other machines.
If T3 Code is running, restart it to load the merged settings.

## lizard (both profiles)

`record complexity` in the cross-check skill counts branches with
[lizard](https://github.com/terryyin/lizard). Without it, `record` still works
and says lizard is missing. Install it once per machine, without sudo (on
Ubuntu, `python3 -m venv` may need `sudo apt install python3-venv` first):

```bash
python3 -m venv ~/.local/share/lizard
~/.local/share/lizard/bin/pip install lizard==1.26.1
mkdir -p ~/.local/bin
ln -sf ~/.local/share/lizard/bin/lizard ~/.local/bin/lizard
```

## credit-guard (work profile)

The work profile installs the [credit-guard](https://github.com/trungjason/claude-credit-guard)
plugin at the version in `credit-guard/VERSION`, and makes T3 Code run Claude
through `credit-guard/claude-guarded` (linked as `~/.local/bin/claude-guarded`).
When a limit stops work in a T3 Code thread, T3 Code resumes the thread once
that limit resets.

How: the launcher puts a local proxy between Claude and the API. Before each
model request, the proxy asks the plugin about the session. On a stop it answers
as the API does at a usage limit, with the reset time, so T3 Code's own "Resume
after usage limits" takes over. The plugin's hooks still answer
`/credit-guard:*` commands but no longer stop work themselves.

- Credit stops, and stops whose reset can't be read, are not resumed. Type
  `/credit-guard:continue`, `:ack` or `:off` in the thread as usual.
- The guard checks before each model request, not before each tool. Tools the
  model already asked for in its last allowed reply still run.
- The thread shows "Server is temporarily limiting requests (not your usage
  limit)" followed by the guard's message and "(reset after …)".
- Without the proxy, Claude runs as before, with the plugin's hooks stopping work
  and nothing resumed. That happens when the plugin is missing or at another
  version than `credit-guard/VERSION`, when Claude settings set
  `ANTHROPIC_BASE_URL`, or when an outbound proxy (`HTTPS_PROXY`, `HTTP_PROXY`)
  is set, which the proxy doesn't use. The reason goes to stderr.
- Limits set everywhere live in `credit-guard/config.json` (the plugin's
  `config.json` format) and are merged into the plugin's config on each install.
  Like T3 Code settings, repo values win and a limit set with `/credit-guard:limit`
  doesn't come back here: put lasting limits in the file.
- Moving from a direct install: copy any limits missing from
  `credit-guard/config.json` into it (`/credit-guard:limits` lists them), remove
  the old marketplace or manual install (this deletes its limits), and re-run
  `./install.sh`. The installer reports, and doesn't change, an install it
  didn't make.
- The installer points T3 Code at the launcher only when the pinned plugin is
  installed. Leaving the work profile, or `--uninstall`, points T3 Code back at
  plain `claude` and removes the launcher. The plugin stays installed.

Tests: `node --test credit-guard/test/*.test.js`. Set `CREDIT_GUARD_SRC` to a
credit-guard checkout at the pinned version to include the tests against the
real plugin.

## License

[MIT](LICENSE). `skills/unslop` keeps its own MIT licence from pstack.
