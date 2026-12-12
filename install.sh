#!/usr/bin/env bash
# Link this repo's skills and global instructions into each agent's config,
# and merge its T3 Code settings into T3 Code's.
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
# Both profiles also merge t3/settings.json, then t3/settings.<profile>.json if
# it exists, into ${T3CODE_HOME:-~/.t3}/userdata/settings.json (needs jq).
#
# The profile is remembered in ${XDG_CONFIG_HOME:-~/.config}/setup-t3-code/profile.
# A link is ours only when it has its expected name and points at its file
# here. Ours but not wanted by the profile is removed; any other real file or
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
    -h|--help) sed -n '2,26p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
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

# T3 Code settings: merge, not link, because the app rewrites its own file.
# Repo values win and every other key is kept. One way only: a change made in
# the T3 Code UI does not come back here. Uninstall leaves the file alone.
t3_settings="${T3CODE_HOME:-$HOME/.t3}/userdata/settings.json"
t3_sources=("$repo/t3/settings.json")
[[ -f $repo/t3/settings.$profile.json ]] && t3_sources+=("$repo/t3/settings.$profile.json")
if (( ! uninstall )); then
  echo "t3 code settings"
  if [[ ! -d $(dirname "$t3_settings") ]]; then
    echo "  skip   $(dirname "$t3_settings") not found; is T3 Code installed here?"
  elif ! command -v jq >/dev/null; then
    echo "  SKIP   $t3_settings: install jq to merge settings" >&2
    problems=$((problems + 1))
  else
    current=()
    [[ -f $t3_settings ]] && current=("$t3_settings")
    if ! merged=$(jq -n 'reduce inputs as $x ({}; . * $x)' ${current[@]+"${current[@]}"} "${t3_sources[@]}"); then
      echo "  SKIP   $t3_settings: not valid JSON; fix it first" >&2
      problems=$((problems + 1))
    else
      # Top-level keys the merge adds or changes.
      changed=$(jq -rn --argjson new "$merged" \
        '([inputs][0] // {}) as $old | $new | to_entries[]
         | select(.key as $k | ($old | has($k) | not) or $old[$k] != .value) | .key' \
        ${current[@]+"${current[@]}"} </dev/null)
      if [[ -z $changed ]]; then
        echo "  ok     $t3_settings"
      else
        while read -r key; do echo "  set    $key"; done <<<"$changed"
        if (( dry )); then
          echo "  would: write $t3_settings"
        else
          # Write a temp file and rename it, so T3 Code never reads a half-written file.
          printf '%s\n' "$merged" > "$t3_settings.tmp"
          [[ -f $t3_settings ]] && chmod --reference="$t3_settings" "$t3_settings.tmp"
          mv -f "$t3_settings.tmp" "$t3_settings"
        fi
      fi
    fi
  fi
fi

if (( uninstall && ! dry )); then rm -f "$profile_file"; fi

if (( problems )); then
  echo "$problems problem(s); see SKIP above." >&2
  exit 1
fi
