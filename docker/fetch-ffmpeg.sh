#!/usr/bin/env bash
# Prefetch the A29 ffmpeg pin into docker/vendor/ for reliable image builds.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
VENDOR="${ROOT}/vendor"
URL="${FFMPEG_URL:-https://johnvansickle.com/ffmpeg/old-releases/ffmpeg-4.2.1-amd64-static.tar.xz}"
SHA="${FFMPEG_SHA256:-93584d7bd016fa1ba484610477890e34925bdc88c6e013249bdd963a69485654}"
OUT="${VENDOR}/ffmpeg-4.2.1-amd64-static.tar.xz"

mkdir -p "${VENDOR}"
if [[ -f "${OUT}" ]] && echo "${SHA}  ${OUT}" | shasum -a 256 -c -; then
  echo "ffmpeg pin already present and verified"
  exit 0
fi

echo "downloading ${URL}"
curl --http1.1 --retry 10 --retry-all-errors --retry-delay 2 -L --fail -C - -o "${OUT}.partial" "${URL}"
mv "${OUT}.partial" "${OUT}"
echo "${SHA}  ${OUT}" | shasum -a 256 -c -
ls -lh "${OUT}"
