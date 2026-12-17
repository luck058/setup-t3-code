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
#   personal  Claude Code and Codex. Every skills/<name>/ with a SKILL.md except
#             powerpoint-live goes to ${CLAUDE_CONFIG_DIR:-~/.claude}/skills and
#             ~/.agents/skills;
#             defaults/AGENTS.md becomes <claude>/CLAUDE.md and
#             ${CODEX_HOME:-~/.codex}/AGENTS.md.
#   work      Claude Code only. Same Claude links, including powerpoint-live but without
#             discover, plus
#             defaults/work.md as <claude>/rules/setup-t3-code-work.md,
#             agents/cross-check-reviewer.md in <claude>/agents/, and
#             credit-guard: the plugin at credit-guard/VERSION (installed with
#             the claude CLI, needs jq), its limits merged from
#             credit-guard/config.json, and ~/.local/bin/claude-guarded, set as
#             the binary of T3 Code's Claude provider.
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
    skip_skills=(powerpoint-live)
    global_files=("$claude/CLAUDE.md" "$codex_global")
    want_rule=0
    agents=()
    want_guard=0
    ;;
  work)
    skill_targets=("$claude/skills")
    skip_skills=(discover)
    global_files=("$claude/CLAUDE.md")
    want_rule=1
    agents=(cross-check-reviewer)
    want_guard=1
    ;;
  *) echo "unknown profile: $profile (personal or work)" >&2; exit 2 ;;
esac
rule_src="$repo/defaults/work.md"
rule_link="$claude/rules/setup-t3-code-work.md"
guard_src="$repo/credit-guard/claude-guarded"
guard_link="$HOME/.local/bin/claude-guarded"
guard_binary="~/.local/bin/claude-guarded"   # as T3 Code's settings hold it
t3_settings="${T3CODE_HOME:-$HOME/.t3}/userdata/settings.json"
guard_config="$claude/plugins/data/credit-guard-trungjason/config.json"
(( uninstall )) && skill_targets=() global_files=() want_rule=0 agents=() want_guard=0

problems=0
run() { if (( dry )); then echo "  would: $*"; else "$@"; fi; }
run_quiet() { if (( dry )); then echo "  would: $*"; else "$@" >/dev/null; fi; }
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

# Install the credit-guard plugin at credit-guard/VERSION from a pinned marketplace
# ref. An install from another source or at another version is reported, never
# changed, and fails the call.
install_credit_guard() {
  local version source known installed
  version=$(<"$repo/credit-guard/VERSION")
  source="https://github.com/trungjason/claude-credit-guard.git#v$version"
  if ! command -v claude >/dev/null || ! command -v jq >/dev/null; then
    echo "  SKIP   credit-guard plugin: needs claude and jq" >&2
    problems=$((problems + 1)); return 1
  fi
  if [[ -d $claude/claude-credit-guard ]]; then
    echo "  SKIP   credit-guard plugin: a manual install is in $claude/claude-credit-guard; remove it first (node install.js --uninstall in its checkout)" >&2
    problems=$((problems + 1)); return 1
  fi
  known=$(jq -r '.trungjason.source // empty | (.url // .repo // .path // .source) + (if .ref then "#\(.ref)" else "" end)' "$claude/plugins/known_marketplaces.json" 2>/dev/null || true)
  if [[ -z $known ]]; then
    echo "  add    marketplace trungjason ($source)"
    if ! run_quiet claude plugin marketplace add "$source"; then
      echo "  SKIP   credit-guard plugin: adding marketplace trungjason failed" >&2
      problems=$((problems + 1)); return 1
    fi
  elif [[ $known != "$source" ]]; then
    echo "  SKIP   credit-guard plugin: marketplace trungjason is $known, not $source; put lasting limits in credit-guard/config.json, then run: claude plugin marketplace remove trungjason (this deletes them)" >&2
    problems=$((problems + 1)); return 1
  fi
  installed=$(jq -r '.plugins["credit-guard@trungjason"][]? | select(.scope == "user") | .version' "$claude/plugins/installed_plugins.json" 2>/dev/null || true)
  if [[ -z $installed ]]; then
    echo "  install credit-guard@trungjason $version"
    if ! run_quiet claude plugin install credit-guard@trungjason; then
      echo "  SKIP   credit-guard plugin: claude plugin install failed" >&2
      problems=$((problems + 1)); return 1
    fi
  elif [[ $installed != "$version" ]]; then
    echo "  SKIP   credit-guard plugin: $installed is installed, this repo pins $version" >&2
    problems=$((problems + 1)); return 1
  else
    echo "  ok     credit-guard@trungjason $version"
  fi
}

# T3 Code's Claude provider runs this repo's launcher, saved as ~/... or expanded.
# Without jq, any mention of the launcher counts.
t3_runs_guard() {
  [[ -f $t3_settings ]] || return 1
  if ! command -v jq >/dev/null; then grep -q claude-guarded "$t3_settings"; return; fi
  local v; v=$(jq -r '.providerInstances.claudeAgent.config.binaryPath // empty' "$t3_settings" 2>/dev/null) || return 1
  [[ $v == "$guard_binary" || $v == "$guard_link" ]]
}

# Apply one jq filter to T3 Code's settings, through a temp file and a rename.
edit_t3() {
  if (( dry )); then echo "  would: write $t3_settings"; return; fi
  jq "$1" "$t3_settings" > "$t3_settings.tmp"
  chmod --reference="$t3_settings" "$t3_settings.tmp"
  mv -f "$t3_settings.tmp" "$t3_settings"
}

# Merge JSON files into <file>, which an app also rewrites: later files win, every
# other key is kept, and the file is replaced by a rename, never half-written.
# Prints each top-level key that changes. Needs jq.
merge_json() {
  local file=$1 merged changed current=(); shift
  [[ -f $file ]] && current=("$file")
  if ! merged=$(jq -n 'reduce inputs as $x ({}; . * $x)' ${current[@]+"${current[@]}"} "$@"); then
    echo "  SKIP   $file: not valid JSON; fix it first" >&2
    problems=$((problems + 1)); return
  fi
  changed=$(jq -rn --argjson new "$merged" \
    '([inputs][0] // {}) as $old | $new | to_entries[]
     | select(.key as $k | ($old | has($k) | not) or $old[$k] != .value) | .key' \
    ${current[@]+"${current[@]}"} </dev/null)
  if [[ -z $changed ]]; then echo "  ok     $file"; return; fi
  while read -r key; do echo "  set    $key"; done <<<"$changed"
  if (( dry )); then echo "  would: write $file"; return; fi
  mkdir -p "$(dirname "$file")"
  printf '%s\n' "$merged" > "$file.tmp"
  [[ -f $file ]] && chmod --reference="$file" "$file.tmp"
  mv -f "$file.tmp" "$file"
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

# credit-guard: the plugin, the launcher, and T3 Code's Claude provider running it.
# The provider is pointed at the launcher (after the settings merge below) only once
# both are in place, and back at plain claude before the launcher goes.
guard_ready=0
if (( want_guard )); then
  section
  ensure_link "$guard_src" "$guard_link" "a real file is in the way; move it first"
  if install_credit_guard; then
    # The plugin rewrites its config when a limit changes; this repo's limits win.
    merge_json "$guard_config" "$repo/credit-guard/config.json"
    if (( dry )) || [[ $(readlink "$guard_link" 2>/dev/null) == "$guard_src" ]]; then guard_ready=1; fi
  fi
else
  keep=0
  if t3_runs_guard; then
    section
    if command -v jq >/dev/null; then
      echo "  unset  T3 Code's Claude provider binary (the launcher)"
      edit_t3 'del(.providerInstances.claudeAgent.config.binaryPath)'
    else
      echo "  SKIP   $guard_link: T3 Code still runs it; install jq and re-run to switch T3 Code back first" >&2
      problems=$((problems + 1)); keep=1
    fi
  fi
  if (( ! keep )) && [[ -L $guard_link && $(readlink "$guard_link") == "$guard_src" ]]; then
    section; drop_link "$guard_src" "$guard_link"
  fi
fi

# T3 Code settings: merge, not link, because the app rewrites its own file.
# Repo values win and every other key is kept. One way only: a change made in
# the T3 Code UI does not come back here. Uninstall leaves the file alone, apart
# from the credit-guard launcher path above.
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
    merge_json "$t3_settings" "${t3_sources[@]}"
  fi
fi

# The merge above creates the settings file if T3 Code has not yet.
if (( guard_ready )) && [[ -d $(dirname "$t3_settings") ]]; then
  if t3_runs_guard; then
    echo "  ok     T3 Code runs $guard_binary"
  elif [[ -f $t3_settings ]]; then
    echo "  set    T3 Code's Claude provider to $guard_binary"
    edit_t3 '.providerInstances.claudeAgent.driver //= "claudeAgent" | .providerInstances.claudeAgent.config.binaryPath = "'"$guard_binary"'"'
  elif (( dry )); then
    echo "  would: set T3 Code's Claude provider to $guard_binary"
  fi
fi

if (( uninstall && ! dry )); then rm -f "$profile_file"; fi

if (( problems )); then
  echo "$problems problem(s); see SKIP above." >&2
  exit 1
fi
