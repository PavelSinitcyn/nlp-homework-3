#!/bin/bash
set -e
cd "$(dirname "$0")"
PORT="${PG_ATLAS_PORT:-8983}"
if ! [[ "$PORT" =~ ^[1-9][0-9]{0,4}$ ]] || (( PORT > 65535 )); then
  echo 'Укажите номер порта от 1 до 65535.' >&2
  exit 1
fi
if curl -fs --max-time 3 http://127.0.0.1:${PORT}/api/info >/dev/null; then
  if [ -z "$PG_ATLAS_NO_BROWSER" ]; then open "http://127.0.0.1:${PORT}"; fi
  exit
fi
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
if [ ! -f .venv/.ready ] || [ requirements.txt -nt .venv/.ready ]; then
  .venv/bin/python -m pip install -r requirements.txt
  touch .venv/.ready
fi
if [ ! -f data/pages.json ] || [ ! -f data/ru.pdf ]; then .venv/bin/python corpus.py; fi
if [ "$(uname -m)" = x86_64 ] && [ ! -f models/qwen.gguf ]; then
  .venv/bin/python setup_models.py || echo 'Доступен поиск без пересказа LLM.'
fi
echo 'Собираю индекс PG Atlas. Оставьте это окно открытым. Для остановки нажмите Ctrl+C.'
(for i in {1..300}; do
   if curl -sf --max-time 4 http://127.0.0.1:${PORT}/api/info >/dev/null; then
     if [ -z "$PG_ATLAS_NO_BROWSER" ]; then open "http://127.0.0.1:${PORT}"; fi
     exit
   fi
   sleep 2
 done) &
exec .venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port ${PORT} --no-access-log
