#!/usr/bin/env bash
# Clean, isolated setup for v2 large-scale GPU vs CPU EDA benchmark on NVIDIA H100 (Ubuntu 22.04, CUDA 12.4).
# All tool builds finish BEFORE any timed benchmark begins.
set -euo pipefail

TOOLS="${1:-/workspace/tools}"
export PATH="/usr/local/cuda/bin:$PATH"
mkdir -p "$TOOLS" "$TOOLS/logs"
cd "$TOOLS"

echo "=== [1/8] System packages & hardware probe ==="
nvidia-smi
lscpu | head -n 25 || true
nproc
free -h

export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq \
  git ca-certificates curl wget build-essential cmake ninja-build unzip zip patch pkg-config \
  libx11-dev libxext-dev libxrender-dev libfontconfig1-dev libgl1-mesa-dev libglu1-mesa-dev \
  libreadline-dev libboost-all-dev libcairo2-dev bison flex \
  python3-dev python3-venv python3-pip time bc jq

echo "=== [2/8] OSS CAD Suite (modern Yosys 0.71+, Verilator 5.x, Icarus) ==="
if [ ! -d "$TOOLS/oss-cad-suite" ]; then
  curl -fLsS --retry 3 \
    https://github.com/YosysHQ/oss-cad-suite-build/releases/download/2026-12-07/oss-cad-suite-linux-x64-20261207.tgz \
    -o "$TOOLS/suite.tgz"
  tar xzf "$TOOLS/suite.tgz" -C "$TOOLS"
  rm -f "$TOOLS/suite.tgz"
fi
export PATH="$TOOLS/oss-cad-suite/bin:$PATH"
yosys -V
verilator --version

echo "=== [3/8] Modern Berkeley ABC (built from source, -O3) ==="
if [ ! -x "$TOOLS/abc/abc" ]; then
  git clone --depth 1 https://github.com/berkeley-abc/abc "$TOOLS/abc"
  make -C "$TOOLS/abc" -j"$(nproc)" ABC_USE_NO_READLINE=1 OPTFLAGS="-O3 -march=native" > "$TOOLS/logs/abc_build.log" 2>&1
fi
"$TOOLS/abc/abc" -c "version" || true

echo "=== [4/8] CULS (CUDA Logic Synthesis, sm_90) ==="
ARCH=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader | head -1 | tr -d '. ')
echo "Detected GPU compute capability: sm_${ARCH}"
if [ ! -x "$TOOLS/CULS/build/gpuls" ]; then
  [ -d "$TOOLS/CULS/.git" ] || git clone https://github.com/cuhk-eda/CULS "$TOOLS/CULS"
  git -C "$TOOLS/CULS" checkout 5d62b64563b29354151638b67e510eeaa9cf88ed
  grep -q '<cstdio>' "$TOOLS/CULS/src/misc/print.cu" || sed -i '1i#include <cstdio>' "$TOOLS/CULS/src/misc/print.cu"
  rm -rf "$TOOLS/CULS/build"
  cmake -S "$TOOLS/CULS" -B "$TOOLS/CULS/build" -DCMAKE_CUDA_COMPILER=/usr/local/cuda/bin/nvcc -DCMAKE_CUDA_ARCHITECTURES="$ARCH" > "$TOOLS/logs/culs_cmake.log" 2>&1
  cmake --build "$TOOLS/CULS/build" -j16 > "$TOOLS/logs/culs_build.log" 2>&1
fi

echo "=== [4b/8] CUPTI kernel launch probe ==="
if [ ! -f "$TOOLS/launch_count.so" ]; then
  gcc -shared -fPIC -O2 -I/usr/local/cuda/include /workspace/scripts/launch_count.c \
    -L/usr/local/cuda/lib64 -Wl,-rpath,/usr/local/cuda/lib64 -lcupti -o "$TOOLS/launch_count.so"
fi

echo "=== [5/8] OpenROAD (+GPU Kokkos CUDA, sm_${ARCH}) + CUPTI probe ==="
if [ ! -x "$TOOLS/road/bazel-bin/openroad/openroad" ]; then
  curl -fLsS https://github.com/bazelbuild/bazelisk/releases/download/v1.31.0/bazelisk-linux-amd64 -o "$TOOLS/bazelisk"
  chmod +x "$TOOLS/bazelisk"
  if [ ! -d "$TOOLS/road/.git" ]; then
    git init -q "$TOOLS/road"
    git -C "$TOOLS/road" remote add origin https://github.com/The-OpenROAD-Project/OpenROAD
    git -C "$TOOLS/road" fetch --depth 1 origin 93e80ffb10e39dc3ab0a8aca889c84f5a0ba8e3b
    git -C "$TOOLS/road" checkout -q FETCH_HEAD
    git -C "$TOOLS/road" submodule update --init --recursive --depth=1
  fi
  sed -i 's/_LIBCPP_VERSION >= 230000/_LIBCPP_VERSION >= 240000/' "$TOOLS/road/bazel/gpu/cuda_placement_new.h" || true
  export OPENROAD_CUDA_PATH=/usr/local/cuda-12.4
  (cd "$TOOLS/road" && "$TOOLS/bazelisk" build --jobs=16 --config=gpu "--//:cuda_arch=sm_${ARCH}" :openroad) > "$TOOLS/logs/openroad_build.log" 2>&1
fi
"$TOOLS/road/bazel-bin/openroad/openroad" -version

echo "=== [6/8] ORFS (AES, Ariane133, bp_quad) + KLayout venv ==="
if [ ! -d "$TOOLS/orfs/.git" ]; then
  git init -q "$TOOLS/orfs"
  git -C "$TOOLS/orfs" remote add origin https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts
  git -C "$TOOLS/orfs" sparse-checkout init --cone
  git -C "$TOOLS/orfs" sparse-checkout set \
    flow/scripts flow/util flow/platforms/common flow/platforms/nangate45 \
    flow/designs/nangate45/aes flow/designs/src/aes \
    flow/designs/nangate45/ariane133 flow/designs/src/ariane \
    flow/designs/nangate45/bp_quad flow/designs/src/black_parrot
  git -C "$TOOLS/orfs" fetch --depth 1 --filter=blob:none origin 5d5989f675a395269150ddaa589afc99b3d52696
  git -C "$TOOLS/orfs" checkout -q FETCH_HEAD
fi
if [ ! -d "$TOOLS/venv" ]; then
  python3 -m venv "$TOOLS/venv"
  "$TOOLS/venv/bin/pip" -q install --upgrade pip
  "$TOOLS/venv/bin/pip" -q install klayout==0.30.5 PyYAML==6.0.3 click numpy matplotlib
fi

echo "=== [7/8] EPFL Combinational Benchmarks + Jacquard CUDA + NVlabs GEM ==="
if [ ! -d "$TOOLS/epfl" ]; then
  git clone --depth 1 https://github.com/lsils/benchmarks "$TOOLS/epfl"
fi
mkdir -p "$TOOLS/sim"
if [ ! -x "$TOOLS/sim/jacquard" ]; then
  JACQ_URL=$(curl -fsS https://api.github.com/repos/gpu-eda/Jacquard/releases/latest | jq -r '.assets[] | select(.name | test("linux.*x86_64.*cuda|linux.*amd64.*cuda"; "i")) | .browser_download_url' | head -n 1 || true)
  if [ -n "${JACQ_URL:-}" ]; then
    echo "Downloading Jacquard CUDA: $JACQ_URL"
    curl -fLsS "$JACQ_URL" -o "$TOOLS/sim/jacquard.tar.gz"
    tar xzf "$TOOLS/sim/jacquard.tar.gz" -C "$TOOLS/sim" || true
  else
    echo "WARN: No prebuilt Linux CUDA Jacquard asset found; will build from source if needed"
  fi
  curl -fLsS https://raw.githubusercontent.com/gpu-eda/Jacquard/a604cc4596ed79fc8741194ebfa2f9ef7be72bec/aigpdk/aigpdk_nomem.lib -o "$TOOLS/sim/aigpdk_nomem.lib"
fi

echo "=== [8/8] Setup complete! ==="
echo "TOOLS=$TOOLS"
