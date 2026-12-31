#!/bin/sh
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:/Library/Frameworks/Python.framework/Versions/3.12/bin:$PATH"
if command -v python3.12 >/dev/null 2>&1; then
  python3.12 -B -X utf8 start.py "$@"
elif command -v uv >/dev/null 2>&1; then
  uv run --no-project --python 3.12 python -B -X utf8 start.py "$@"
else
  printf '请安装 Python 3.12 后重新打开。\nhttps://www.python.org/downloads/macos/\n'
  exit 1
fi
