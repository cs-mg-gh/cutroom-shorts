#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
trap 'echo "Cutroom stopped at setup line $LINENO. Keep the error above for troubleshooting."' ERR
if [[ "$(uname -s)" != Darwin ]]; then echo 'This launcher requires macOS.'; exit 1; fi
if [[ "$(uname -m)" != x86_64 ]]; then
  if [[ "$(sysctl -n hw.optional.arm64 2>/dev/null || true)" = 1 ]]; then
    exec /usr/bin/arch -x86_64 /bin/bash "$PWD/Start.command"
  fi
  echo 'This edition requires an x86_64 Mac environment.'; exit 1
fi
BASE="$HOME/Library/Application Support/Cutroom/Intel-2.1"
mkdir -p "$BASE/bin"
export UV_PYTHON_INSTALL_DIR="$BASE/python" UV_PYTHON_BIN_DIR="$BASE/bin" UV_NO_MODIFY_PATH=1
export UV_CACHE_DIR="$HOME/Library/Caches/Cutroom/uv" UV_LINK_MODE=copy
export UV_SYSTEM_CERTS=true UV_NO_CONFIG=1
export PATH="$BASE/env/bin:$BASE/bin:$PATH"
UV="$BASE/bin/uv"
PY="$BASE/env/bin/python"
echo 'Cutroom 2.1.1  |  Mac • x86_64'
if [[ ! -x "$UV" ]]; then
  echo '1/3  Downloading the Intel setup tool from PyPI…'
  tmp="$(mktemp -d "$BASE/bootstrap.XXXXXXXX")"
  curl --proto '=https' --proto-redir '=https' -fL --retry 2 'https://files.pythonhosted.org/packages/56/40/51cc69e0b10352e7904b3fa2e578449d829326d49e7ad29a1d5e0c49673e/uv-0.13.15-py3-none-macosx_10_12_x86_64.whl' -o "$tmp/uv.zip"
  (cd "$tmp" && echo 'c3ca48aa0e7c8a9af3af6317f4e9c7be139df337a0bb3c6259512cc650f18680  uv.zip' | /usr/bin/shasum -a 256 -c -)
  /usr/bin/unzip -p "$tmp/uv.zip" 'uv-0.13.15.data/scripts/uv' > "$tmp/uv"
  chmod 755 "$tmp/uv"
  mv "$tmp/uv" "$UV"
  rm "$tmp/uv.zip"; rmdir "$tmp"
fi
if [[ ! -x "$PY" ]]; then
  echo '2/3  Preparing private Python 3.12…'
  "$UV" venv --managed-python --python 3.12 "$BASE/env"
fi
if ! cmp -s requirements.txt "$BASE/installed.txt" || [[ ! -x "$BASE/bin/ffmpeg" ]]; then
  echo '3/3  Installing prebuilt Mac video and speech tools. First start takes several minutes.'
  "$UV" pip install --python "$PY" --only-binary :all: -r requirements.txt
  FFMPEG="$("$PY" -c 'from pathlib import Path; import imageio_ffmpeg as f; print(next((Path(f.__file__).parent/"binaries").glob("ffmpeg-macos-*")))')"
  ln -sfn "$FFMPEG" "$BASE/bin/ffmpeg"
  "$BASE/bin/ffmpeg" -hide_banner -filters 2>&1 | grep ' subtitles ' >/dev/null
  "$PY" -c 'import av,cv2,flask,numpy,faster_whisper,yt_dlp'
  cp requirements.txt "$BASE/installed.txt"
fi
export CUTROOM_PORT="$("$PY" - <<'PY'
import socket
with socket.socket() as s:
    try: s.bind(('127.0.0.1',5055))
    except OSError: s.bind(('127.0.0.1',0))
    print(s.getsockname()[1])
PY
)"
echo "Opening http://127.0.0.1:$CUTROOM_PORT — keep Terminal open. Press Control-C to stop."
exec "$PY" app.py
