<img src="assets/icon.svg" width="64" height="64" alt="">

# setup-t3-code

Created in [T3 Code](https://t3.codes).

## Install

```bash
./install.sh            # link each skills/<name>/ into ~/.claude/skills and ~/.agents/skills
./install.sh --dry-run  # show what would change
./install.sh --uninstall
```

Each skill is a symlink back to this repo, so edits here take effect at once.
Other entries in those directories are left alone. Re-run after adding or
removing a skill.
