#!/bin/bash
# Fetch the three repositories at the exact profile commits and warm node_modules.
set -euo pipefail
export PATH="$PWD/toolchain/node-v18.20.8-linux-x64/bin:$PATH"
mkdir -p repos cache/npm
for spec in "axios https://github.com/axios/axios.git ef36347fb559383b04c755b07f1a8d11897fab7f" \
            "async https://github.com/caolan/async.git 23dbf76aeb04c7c3dd56276115b277e3fa9dd5cc" \
            "ws https://github.com/websockets/ws.git 726c3732b3e5319219ed73cac4826fd36917e2e1"; do
  set -- $spec
  [ -d "repos/$1" ] || git clone --filter=blob:none "$2" "repos/$1"
  git -C "repos/$1" checkout "$3"
  ( cd "repos/$1" && mkdir -p .husky && npm install --no-audit --no-fund )
done
