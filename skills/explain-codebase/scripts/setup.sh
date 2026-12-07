#!/usr/bin/env bash
# Install the tools explain-codebase needs, once, into a shared cache.
#
#   setup.sh          install whatever is missing (safe to re-run)
#   setup.sh --check  list what is missing; exit 1 if anything is
#
# Cache: ${EXPLAIN_CACHE:-~/.cache/explain-codebase}
#   venv/      Python with piper-tts, imageio-ffmpeg, playwright, faster-whisper, pyyaml
#   browsers/  Chromium for Playwright
#   voices/    Piper voice en_US-lessac-high
#   whisper/   faster-whisper base.en model
#   lib/       elk.bundled.js (elkjs, pinned)
# Everything runs locally; nothing is sent anywhere. Downloads come from PyPI,
# Hugging Face, npm and the Playwright CDN.
set -euo pipefail

cache=${EXPLAIN_CACHE:-$HOME/.cache/explain-codebase}
elk_version=0.11.1
voice=en_US-lessac-high
voice_url=https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/high
py=$cache/venv/bin/python
export PLAYWRIGHT_BROWSERS_PATH=$cache/browsers

missing=()
[[ -x $py ]] && "$py" -c 'import piper_tts, imageio_ffmpeg, playwright, faster_whisper, yaml' 2>/dev/null || missing+=(venv)
# Playwright launches the headless shell; check the executable, not just a folder.
compgen -G "$cache/browsers/chromium_headless_shell-*/chrome-*/chrome-headless-shell" >/dev/null || missing+=(browsers)
[[ -s $cache/voices/$voice.onnx && -s $cache/voices/$voice.onnx.json ]] || missing+=(voice)
[[ -s $cache/whisper/base.en/model.bin ]] || missing+=(whisper)
[[ -s $cache/lib/elk.bundled.js ]] || missing+=(elk)

if [[ ${1:-} == --check ]]; then
  if ((${#missing[@]})); then echo "missing: ${missing[*]} (run setup.sh)"; exit 1; fi
  echo "ready: $cache"; exit 0
fi
[[ -n ${1:-} ]] && { echo "unknown option: $1" >&2; exit 2; }
((${#missing[@]})) || { echo "ready: $cache"; exit 0; }

mkdir -p "$cache"/{voices,whisper,lib}
for m in "${missing[@]}"; do
  echo "installing $m"
  case $m in
    venv)
      [[ -x $py ]] || python3 -m venv "$cache/venv"
      "$py" -m pip install -q --upgrade pip
      "$py" -m pip install -q piper-tts imageio-ffmpeg playwright faster-whisper pyyaml
      ;;
    browsers)
      "$cache/venv/bin/playwright" install chromium >/dev/null
      ;;
    voice)
      for f in "$voice.onnx" "$voice.onnx.json"; do
        curl -fsSL -o "$cache/voices/$f.part" "$voice_url/$f?download=true"
        mv "$cache/voices/$f.part" "$cache/voices/$f"
      done
      ;;
    whisper)
      HF_HUB_DISABLE_PROGRESS_BARS=1 "$py" - "$cache/whisper/base.en" <<'EOF'
import sys
from huggingface_hub import snapshot_download
snapshot_download("Systran/faster-whisper-base.en", local_dir=sys.argv[1])
EOF
      ;;
    elk)
      tmp=$(mktemp -d)
      (cd "$tmp" && npm pack -q "elkjs@$elk_version" >/dev/null && tar -xzf "elkjs-$elk_version.tgz")
      cp "$tmp/package/lib/elk.bundled.js" "$cache/lib/elk.bundled.js"
      cp "$tmp/package/LICENSE.md" "$cache/lib/elk-LICENSE.md" 2>/dev/null || true
      rm -rf "$tmp"
      ;;
  esac
done
"$0" --check
