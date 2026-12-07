#!/usr/bin/env bash
# Ubuntu 22.04, x86-64. Supply a new tools directory.
set -euo pipefail
mkdir -p "$1"
cd "$1"
git init -q orfs
git -C orfs remote add origin https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts
git -C orfs sparse-checkout init --cone
git -C orfs sparse-checkout set flow/scripts flow/util flow/platforms/common flow/platforms/sky130hd flow/platforms/sky130hs flow/platforms/nangate45 flow/designs/nangate45/aes flow/designs/src/aes
git -C orfs fetch --depth 1 --filter=blob:none origin 5d5989f675a395269150ddaa589afc99b3d52696
git -C orfs checkout -q FETCH_HEAD
curl -fLsS --retry 2 https://github.com/YosysHQ/oss-cad-suite-build/releases/download/2026-12-07/oss-cad-suite-linux-x64-20261207.tgz -o suite.tgz
echo 'b47ef87aa6f678bb6e193ef53b337d94eb62da2da2caa6ffb87e6f5418e41172  suite.tgz' | sha256sum -c -
tar xzf suite.tgz
python3 -m venv venv
venv/bin/pip -q install klayout==0.30.5 PyYAML==6.0.3 click
