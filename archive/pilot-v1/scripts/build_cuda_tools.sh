#!/usr/bin/env bash
# Ubuntu 22.04 x86-64, nvidia/cuda:12.4.1-devel-ubuntu22.04, root for apt.
set -euo pipefail
mkdir -p "$1"
cd "$1"
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq git ca-certificates curl build-essential cmake unzip zip patch pkg-config libx11-dev libxext-dev libxrender-dev libfontconfig1-dev libgl1-mesa-dev libglu1-mesa-dev yosys iverilog python3-venv time bc
git clone https://github.com/cuhk-eda/CULS
git -C CULS checkout 5d62b64563b29354151638b67e510eeaa9cf88ed
# Explicit declaration needed by the standalone CUDA compiler.
sed -i '1i#include <cstdio>' CULS/src/misc/print.cu
cmake -S CULS -B CULS/build
cmake --build CULS/build -j4

curl -fLsS https://github.com/bazelbuild/bazelisk/releases/download/v1.31.0/bazelisk-linux-amd64 -o bazelisk
chmod +x bazelisk
git init -q road
git -C road remote add origin https://github.com/The-OpenROAD-Project/OpenROAD
git -C road fetch --depth 1 origin 93e80ffb10e39dc3ab0a8aca889c84f5a0ba8e3b
cd road
git checkout -q FETCH_HEAD
git submodule update --init --recursive --depth=1
# LLVM 23 ships the same four placement operators and header guard as LLVM 22
# for this C++20 build. The pinned OpenROAD revision still checks for 22 only.
sed -i 's/_LIBCPP_VERSION >= 230000/_LIBCPP_VERSION >= 240000/' bazel/gpu/cuda_placement_new.h
export OPENROAD_CUDA_PATH=/usr/local/cuda-12.4
arch=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader | head -1 | tr -d '. ')
../bazelisk build --jobs=7 --config=gpu "--//:cuda_arch=sm_$arch" :openroad
