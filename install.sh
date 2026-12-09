#!/usr/bin/env bash
# Link this repo's skills and global instructions into each agent's config.
#
#   ./install.sh                  link for the remembered profile (personal if none)
#   ./install.sh --profile work   choose a profile and remember it
#   ./install.sh --dry-run        show what would change, change nothing
#   ./install.sh --force          also replace links that point somewhere else
#   ./install.sh --uninstall      remove the links that point into this repo
#
# Profiles:
#   personal  Claude Code and Codex. Every skills/<name>/ with a SKILL.md goes
#             to ${CLAUDE_CONFIG_DIR:-~/.claude}/skills and ~/.agents/skills;
#             defaults/AGENTS.md becomes <claude>/CLAUDE.md and
#             ${CODEX_HOME:-~/.codex}/AGENTS.md.
#   work      Claude Code only. Same Claude links without discover, plus
#             defaults/work.md as <claude>/rules/setup-t3-code-work.md and
#             agents/cross-check-reviewer.md in <claude>/agents/.
#
# The profile is remembered in ${XDG_CONFIG_HOME:-~/.config}/setup-t3-code/profile.
# A link is ours only when it has its expected name and points at its file
# here. Ours but not wanted by the profile is removed; a real file or any other
# link is never touched. Re-running is safe.
set -euo pipefail

repo=$(CDPATH= cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
skills="$repo/skills"
defaults="$repo/defaults/AGENTS.md"
claude=${CLAUDE_CONFIG_DIR:-$HOME/.claude}
codex_skills="$HOME/.agents/skills"
codex_global="${CODEX_HOME:-$HOME/.codex}/AGENTS.md"
profile_file="${XDG_CONFIG_HOME:-$HOME/.config}/setup-t3-code/profile"

dry=0 force=0 uninstall=0 profile="" chosen=0
while (( $# )); do
  case $1 in
    --dry-run) dry=1 ;;
    --force) force=1 ;;
    --uninstall) uninstall=1 ;;
    --profile) [[ $# -ge 2 ]] || { echo "--profile needs a value" >&2; exit 2; }
               profile=$2; chosen=1; shift ;;
    --profile=*) profile=${1#--profile=}; chosen=1 ;;
    -h|--help) sed -n '2,22p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $1 (see --help)" >&2; exit 2 ;;
  esac
  shift
done
# Uninstall removes every link of ours whatever the profile, so it ignores the remembered one.
if (( ! uninstall )) && [[ -z $profile && -f $profile_file ]]; then profile=$(<"$profile_file"); fi
profile=${profile:-personal}

case $profile in
  personal)
    skill_targets=("$claude/skills" "$codex_skills")
    skip_skills=()
    global_files=("$claude/CLAUDE.md" "$codex_global")
    want_rule=0
    agents=()
    ;;
  work)
    skill_targets=("$claude/skills")
    skip_skills=(discover)
    global_files=("$claude/CLAUDE.md")
    want_rule=1
    agents=(cross-check-reviewer)
    ;;
  *) echo "unknown profile: $profile (personal or work)" >&2; exit 2 ;;
esac
rule_src="$repo/defaults/work.md"
rule_link="$claude/rules/setup-t3-code-work.md"
(( uninstall )) && skill_targets=() global_files=() want_rule=0 agents=()

problems=0
run() { if (( dry )); then echo "  would: $*"; else "$@"; fi; }
in_list() { local x=$1; shift; for y in "$@"; do [[ $x == "$y" ]] && return 0; done; return 1; }

# Link one file: ok if already ours, else create, or report what is in the way.
ensure_link() {
  local src=$1 link=$2 in_way=$3
  if [[ -L $link ]]; then
    local current; current=$(readlink "$link")
    if [[ $current == "$src" ]]; then
      echo "  ok     $link"
    elif (( force )); then
      echo "  relink $link (was -> $current)"
      run ln -sfn "$src" "$link"
    else
      echo "  SKIP   $link: links to $current (use --force to replace)" >&2
      problems=$((problems + 1))
    fi
  elif [[ -e $link ]]; then
    echo "  SKIP   $link: $in_way" >&2
    problems=$((problems + 1))
  else
    echo "  link   $link"
    [[ -d $(dirname "$link") ]] || run mkdir -p "$(dirname "$link")"
    run ln -s "$src" "$link"
  fi
}

# Remove one link if it is ours.
drop_link() {
  local src=$1 link=$2
  if [[ -L $link && $(readlink "$link") == "$src" ]]; then
    echo "  remove $link"
    run rm "$link"
  fi
}

# Write through a temp file and rename, so a link at the profile path is replaced, not followed.
if (( ! dry && ! uninstall && chosen )); then
  mkdir -p "$(dirname "$profile_file")"
  echo "$profile" > "$profile_file.tmp" && mv -f "$profile_file.tmp" "$profile_file"
fi
[[ $profile == personal ]] || (( uninstall )) || echo "profile: $profile"

for target in "$claude/skills" "$codex_skills"; do
  wanted=0
  in_list "$target" ${skill_targets[@]+"${skill_targets[@]}"} && wanted=1

  if (( ! wanted )); then
    # Not a target of this profile: only remove our links, quietly unless any.
    # Skip it if it is the same directory as a target (e.g. one links to the other).
    [[ -d $target ]] || continue
    same=0
    for t in ${skill_targets[@]+"${skill_targets[@]}"}; do [[ $target -ef $t ]] && same=1; done
    (( same )) && continue
    header=0
    for link in "$target"/*; do
      [[ -L $link && $(readlink "$link") == "$skills/$(basename "$link")" ]] || continue
      (( header )) || { echo "$target"; header=1; }
      echo "  remove $(basename "$link")"
      run rm "$link"
    done
    continue
  fi

  echo "$target"
  if [[ -e $target && ! -d $target ]]; then
    echo "  SKIP   all: $target is not a directory" >&2
    problems=$((problems + 1))
    continue
  fi
  [[ -d $target ]] || run mkdir -p "$target"

  # Our links are exactly <target>/<name> -> <repo>/skills/<name>. Remove them
  # when their skill is gone or this profile skips it. Any other link is not ours.
  for link in "$target"/*; do
    [[ -L $link ]] || continue
    name=$(basename "$link")
    dest=$(readlink "$link")
    [[ $dest == "$skills/$name" ]] || continue
    if [[ ! -f $dest/SKILL.md ]] || in_list "$name" ${skip_skills[@]+"${skip_skills[@]}"}; then
      echo "  remove $name"
      run rm "$link"
    fi
  done

  for src in "$skills"/*/; do
    src=${src%/}
    [[ -f $src/SKILL.md ]] || continue
    name=$(basename "$src")
    in_list "$name" ${skip_skills[@]+"${skip_skills[@]}"} && continue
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

# Global instructions: one symlink per agent, each pointing at defaults/AGENTS.md.
echo "global instructions"
for link in "$claude/CLAUDE.md" "$codex_global"; do
  if in_list "$link" ${global_files[@]+"${global_files[@]}"}; then
    ensure_link "$defaults" "$link" "a real file is in the way; merge it into defaults/AGENTS.md and remove it"
  else
    drop_link "$defaults" "$link"
  fi
done

# Work profile only: the work rule and the reviewer subagent. Under another
# profile, our links here are removed and the section prints only if any were.
header=0
section() { (( header )) || { echo "work profile"; header=1; }; }
(( want_rule )) && section
if (( want_rule )); then
  ensure_link "$rule_src" "$rule_link" "a real file is in the way; move it first"
elif [[ -L $rule_link && $(readlink "$rule_link") == "$rule_src" ]]; then
  section; drop_link "$rule_src" "$rule_link"
fi
# Our agent links are exactly <claude>/agents/<name>.md -> <repo>/agents/<name>.md.
for link in "$claude"/agents/*.md; do
  [[ -L $link ]] || continue
  src="$repo/agents/$(basename "$link")"
  [[ $(readlink "$link") == "$src" ]] || continue
  if [[ ! -f $src ]] || ! in_list "$(basename "$link" .md)" ${agents[@]+"${agents[@]}"}; then
    section; drop_link "$src" "$link"
  fi
done
for name in ${agents[@]+"${agents[@]}"}; do
  ensure_link "$repo/agents/$name.md" "$claude/agents/$name.md" "a real file is in the way; move it first"
done

if (( uninstall && ! dry )); then rm -f "$profile_file"; fi

if (( problems )); then
  echo "$problems problem(s); see SKIP above." >&2
  exit 1
fi
