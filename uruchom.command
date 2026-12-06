#!/bin/bash
# Uruchomienie GUI dwuklikiem (macOS). Przy pierwszym uruchomieniu tworzy środowisko.
set -e
cd "$(dirname "$0")"

find_python_with_tk() {
  for py in \
    /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 \
    /Library/Frameworks/Python.framework/Versions/3.12/bin/python3 \
    /Library/Frameworks/Python.framework/Versions/3.11/bin/python3 \
    python3.13 python3.12 python3.11 python3 /usr/bin/python3; do
    if command -v "$py" >/dev/null 2>&1 && "$py" -c "import tkinter" >/dev/null 2>&1; then
      command -v "$py"
      return 0
    fi
  done
  return 1
}

if [ ! -x .venv/bin/python ]; then
  PY="$(find_python_with_tk)" || {
    echo "Błąd: nie znaleziono Pythona 3 z obsługą tkinter." >&2
    exit 1
  }
  "$PY" -m venv .venv
  .venv/bin/pip install -q -r requirements.txt
fi
if [ ! -f models/sentiment_model.joblib ]; then
  .venv/bin/python -m src.data_prep && .venv/bin/python -m src.train
fi
.venv/bin/python app.py
