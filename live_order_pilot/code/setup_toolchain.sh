#!/bin/bash
# Node 18.20.8 toolchain used by the pilot (matches the profiles' node_version=18).
set -euo pipefail
mkdir -p toolchain
curl -L --retry 3 -o toolchain/node-v18.20.8.tar.xz https://nodejs.org/dist/v18.20.8/node-v18.20.8-linux-x64.tar.xz
tar -xf toolchain/node-v18.20.8.tar.xz -C toolchain
rm toolchain/node-v18.20.8.tar.xz
