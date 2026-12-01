#!/bin/sh
# Zip game/ for Dokploy's Drop upload (files at the zip root).
# Leaves out the dev server and the locked PTPOM level's media (stage.jpg stays: the locked portal shows it).
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$HERE/deploy"
cd "$HERE/game"
chmod -R a+rX .
rm -f "$HERE/deploy/just-boogie.zip"
zip -qr "$HERE/deploy/just-boogie.zip" . -x "serve.py" -x "*.DS_Store" -x "__pycache__/*" \
  -x "songs/ptpom/song.mp3" -x "songs/ptpom/coach.webm" -x "songs/ptpom/coach.json" \
  -x "songs/ptpom/reference.json" -x "songs/ptpom/choreo.json" -x "songs/ptpom/pictos.json"
ls -lh "$HERE/deploy/just-boogie.zip"
