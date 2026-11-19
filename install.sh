#!/usr/bin/env bash
# Link this repo's skills into each agent's user skill directory.
#
#   ./install.sh               link every skills/<name>/ that has a SKILL.md
#   ./install.sh --dry-run     show what would change, change nothing
#   ./install.sh --force       also replace links that point somewhere else
#   ./install.sh --uninstall   remove the links that point into this repo
#
# Targets: ${CLAUDE_CONFIG_DIR:-~/.claude}/skills (Claude Code) and
# ~/.agents/skills (Codex). Each skill gets its own symlink, so other entries
# in those directories are left alone. A real file or directory in the way is
# never touched. Re-running is safe; links into this repo whose skill is gone
# are removed.
set -euo pipefail

repo=$(CDPATH= cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
skills="$repo/skills"
targets=("${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills" "$HOME/.agents/skills")

dry=0 force=0 uninstall=0
for arg in "$@"; do
  case $arg in
    --dry-run) dry=1 ;;
    --force) force=1 ;;
    --uninstall) uninstall=1 ;;
    -h|--help) sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $arg (see --help)" >&2; exit 2 ;;
  esac
done

problems=0
run() { if (( dry )); then echo "  would: $*"; else "$@"; fi; }

for target in "${targets[@]}"; do
  echo "$target"
  if [[ -e $target && ! -d $target ]]; then
    echo "  SKIP   all: $target is not a directory" >&2
    problems=$((problems + 1))
    continue
  fi
  if [[ ! -d $target ]]; then
    (( uninstall )) && continue
    run mkdir -p "$target"
  fi

  # Our links are exactly <target>/<name> -> <repo>/skills/<name>. Remove them
  # on uninstall, or when their skill is gone. Any other link is not ours.
  for link in "$target"/*; do
    [[ -L $link ]] || continue
    dest=$(readlink "$link")
    [[ $dest == "$skills/$(basename "$link")" ]] || continue
    if (( uninstall )) || [[ ! -f $dest/SKILL.md ]]; then
      echo "  remove $(basename "$link")"
      run rm "$link"
    fi
  done
  (( uninstall )) && continue

  for src in "$skills"/*/; do
    src=${src%/}
    [[ -f $src/SKILL.md ]] || continue
    name=$(basename "$src")
    link="$target/$name"
    if [[ -L $link ]]; then
      current=$(readlink "$link")
      if [[ $current == "$src" ]]; then
        echo "  ok     $name"
      elif (( force )); then
        echo "  relink $name (was -> $current)"
        run ln -sfn "$src" "$link"
      else
        echo "  SKIP   $name: links to $current (use --force to replace)" >&2
        problems=$((problems + 1))
      fi
    elif [[ -e $link ]]; then
      echo "  SKIP   $name: a real file or directory is in the way; move it first" >&2
      problems=$((problems + 1))
    else
      echo "  link   $name"
      run ln -s "$src" "$link"
    fi
  done
done

if (( problems )); then
  echo "$problems problem(s); see SKIP above." >&2
  exit 1
fi
