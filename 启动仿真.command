#!/bin/zsh
cd "$(dirname "$0")" || exit 1
export PATH="$PWD/.runtime/gazebo/bin:$PATH"
export PYTHONNOUSERSITE=1
unset PYTHONHOME PYTHONPATH
if curl -fsS --max-time 2 http://127.0.0.1:8767/state 2>/dev/null | grep -q '"navigation"'; then
  open http://127.0.0.1:8767/
  exit
fi
exec "$PWD/.runtime/gazebo/bin/python" -u app.py --open
