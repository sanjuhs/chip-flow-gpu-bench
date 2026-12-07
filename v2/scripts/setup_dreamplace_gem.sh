#!/usr/bin/env bash
# Optional Phase 0b: Install DREAMPlace (CUDA sm_90) and NVlabs GEM (Rust + CUDA) on the H100 pod.
set -euo pipefail
TOOLS="${1:-/workspace/tools}"
mkdir -p "$TOOLS/logs"
cd "$TOOLS"

echo "=== [1/2] NVlabs GEM (GPU RTL Simulator) ==="
if [ ! -x "$TOOLS/GEM/target/release/cut_map" ]; then
  if ! command -v cargo >/dev/null 2>&1; then
    curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y > "$TOOLS/logs/rustup.log" 2>&1
  fi
  export PATH="$HOME/.cargo/bin:$PATH"
  if [ ! -d "$TOOLS/GEM" ]; then
    git clone --depth 1 https://github.com/NVlabs/GEM "$TOOLS/GEM"
  fi
  (cd "$TOOLS/GEM" && cargo build --release) > "$TOOLS/logs/gem_build.log" 2>&1 || echo "WARN: GEM build failed (see logs/gem_build.log)"
fi

echo "=== [2/2] DREAMPlace (CUDA Global Placer) ==="
if [ ! -d "$TOOLS/DREAMPlace/install" ]; then
  if [ ! -d "$TOOLS/DREAMPlace" ]; then
    git clone --recursive --depth 1 https://github.com/limbo018/DREAMPlace "$TOOLS/DREAMPlace"
  fi
  if [ ! -d "$TOOLS/dp-venv" ]; then
    python3 -m venv "$TOOLS/dp-venv"
    "$TOOLS/dp-venv/bin/pip" -q install --upgrade pip
    "$TOOLS/dp-venv/bin/pip" -q install torch --index-url https://download.pytorch.org/whl/cu124
    "$TOOLS/dp-venv/bin/pip" -q install numpy scipy matplotlib shapely cairocffi
  fi
  export PATH="$TOOLS/dp-venv/bin:$PATH"
  mkdir -p "$TOOLS/DREAMPlace/build"
  (
    cd "$TOOLS/DREAMPlace/build"
    cmake .. \
      -DCMAKE_INSTALL_PREFIX="$TOOLS/DREAMPlace/install" \
      -DPython_EXECUTABLE="$TOOLS/dp-venv/bin/python" \
      -DCUDA_NVCC_FLAGS="-gencode;arch=compute_90,code=sm_90"
    make -j"$(nproc)"
    make install
  ) > "$TOOLS/logs/dreamplace_build.log" 2>&1 || echo "WARN: DREAMPlace build failed (see logs/dreamplace_build.log)"
fi

echo "=== Phase 0b complete ==="
