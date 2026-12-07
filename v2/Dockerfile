# Production-ready GPU + CPU EDA Benchmark Container (CUDA 12.4, Ubuntu 22.04)
# Captures the exact modern stack verified on NVIDIA H100 80GB HBM3 (sm_90):
#   - OSS CAD Suite 2026-12-07 (Yosys 0.71+211, Verilator 5.055, Icarus)
#   - Modern Berkeley ABC (-O3)
#   - CULS (CUDA Logic Synthesis, sm_90/89/80)
#   - OpenROAD (+GPU Kokkos CUDA) + CUPTI kernel launch probe
#   - NVlabs GEM + Jacquard CUDA (GPU RTL/gate-level simulators)
#   - OpenROAD-flow-scripts (ORFS: aes, ariane133, bp_quad) + EPFL combinational benchmarks
#
# Build:
#   docker build --build-arg CUDA_ARCH=90 -t chip-flow-gpu-bench:v2 -f v2/Dockerfile .

FROM nvidia/cuda:12.4.1-devel-ubuntu22.04

ARG CUDA_ARCH=90
ARG BUILD_JOBS=16
ENV DEBIAN_FRONTEND=noninteractive
ENV TOOLS=/opt/eda-tools
ENV PATH="/usr/local/cuda/bin:${TOOLS}/oss-cad-suite/bin:${TOOLS}/abc:${TOOLS}/CULS/build:${TOOLS}/road/bazel-bin/openroad:${TOOLS}/sim:/root/.cargo/bin:${PATH}"

RUN apt-get update -qq && apt-get install -y -qq \
    git git-lfs ca-certificates curl wget build-essential cmake ninja-build \
    unzip zip patch pkg-config tcl libz-dev \
    libx11-dev libxext-dev libxrender-dev libfontconfig1-dev libgl1-mesa-dev libglu1-mesa-dev \
    libreadline-dev libboost-all-dev libcairo2-dev bison flex \
    python3-dev python3-venv python3-pip time bc jq && \
    rm -rf /var/lib/apt/lists/*

WORKDIR ${TOOLS}

# 1. OSS CAD Suite (modern Yosys 0.71+, Verilator 5.055, Icarus)
RUN curl -fLsS --retry 3 \
      https://github.com/YosysHQ/oss-cad-suite-build/releases/download/2026-12-07/oss-cad-suite-linux-x64-20261207.tgz \
      -o suite.tgz && \
    tar xzf suite.tgz && rm -f suite.tgz

# 2. Modern Berkeley ABC (-O3)
RUN git clone --depth 1 https://github.com/berkeley-abc/abc ${TOOLS}/abc && \
    make -C ${TOOLS}/abc -j${BUILD_JOBS} ABC_USE_NO_READLINE=1 OPTFLAGS="-O3"

# 3. CULS (CUDA Logic Synthesis)
RUN git clone https://github.com/cuhk-eda/CULS ${TOOLS}/CULS && \
    git -C ${TOOLS}/CULS checkout 5d62b64563b29354151638b67e510eeaa9cf88ed && \
    sed -i '1i#include <cstdio>' ${TOOLS}/CULS/src/misc/print.cu && \
    cmake -S ${TOOLS}/CULS -B ${TOOLS}/CULS/build \
      -DCMAKE_CUDA_COMPILER=/usr/local/cuda/bin/nvcc \
      -DCMAKE_CUDA_ARCHITECTURES=${CUDA_ARCH} && \
    cmake --build ${TOOLS}/CULS/build -j${BUILD_JOBS}

# 4. OpenROAD (+GPU Kokkos CUDA)
RUN curl -fLsS https://github.com/bazelbuild/bazelisk/releases/download/v1.31.0/bazelisk-linux-amd64 -o ${TOOLS}/bazelisk && \
    chmod +x ${TOOLS}/bazelisk && \
    git init -q ${TOOLS}/road && \
    git -C ${TOOLS}/road remote add origin https://github.com/The-OpenROAD-Project/OpenROAD && \
    git -C ${TOOLS}/road fetch --depth 1 origin 93e80ffb10e39dc3ab0a8aca889c84f5a0ba8e3b && \
    git -C ${TOOLS}/road checkout -q FETCH_HEAD && \
    git -C ${TOOLS}/road submodule update --init --recursive --depth=1 && \
    sed -i 's/_LIBCPP_VERSION >= 230000/_LIBCPP_VERSION >= 240000/' ${TOOLS}/road/bazel/gpu/cuda_placement_new.h && \
    OPENROAD_CUDA_PATH=/usr/local/cuda-12.4 bash -c "cd ${TOOLS}/road && ${TOOLS}/bazelisk build --jobs=${BUILD_JOBS} --config=gpu --//:cuda_arch=sm_${CUDA_ARCH} :openroad"

# 5. Rust + NVlabs GEM + Jacquard CUDA
RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y && \
    git clone --depth 1 --recursive https://github.com/NVlabs/GEM ${TOOLS}/GEM && \
    (cd ${TOOLS}/GEM && cargo build --release) && \
    git clone --depth 1 --recursive https://github.com/gpu-eda/Jacquard ${TOOLS}/Jacquard && \
    (cd ${TOOLS}/Jacquard && cargo build --release --features cuda) && \
    mkdir -p ${TOOLS}/sim && \
    ln -sf ${TOOLS}/Jacquard/target/release/jacquard ${TOOLS}/sim/jacquard && \
    curl -fLsS https://raw.githubusercontent.com/gpu-eda/Jacquard/a604cc4596ed79fc8741194ebfa2f9ef7be72bec/aigpdk/aigpdk_nomem.lib -o ${TOOLS}/sim/aigpdk_nomem.lib

# 6. ORFS (AES, Ariane133, bp_quad) + EPFL Benchmarks + KLayout venv
RUN git init -q ${TOOLS}/orfs && \
    git -C ${TOOLS}/orfs remote add origin https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts && \
    git -C ${TOOLS}/orfs sparse-checkout init --cone && \
    git -C ${TOOLS}/orfs sparse-checkout set \
      flow/scripts flow/util flow/platforms/common flow/platforms/nangate45 \
      flow/designs/nangate45/aes flow/designs/src/aes \
      flow/designs/nangate45/ariane133 flow/designs/src/ariane133 \
      flow/designs/nangate45/bp_quad flow/designs/src/bp_quad && \
    git -C ${TOOLS}/orfs fetch --depth 1 --filter=blob:none origin 5d5989f675a395269150ddaa589afc99b3d52696 && \
    git -C ${TOOLS}/orfs checkout -q FETCH_HEAD && \
    git clone --depth 1 https://github.com/lsils/benchmarks ${TOOLS}/epfl && \
    python3 -m venv ${TOOLS}/venv && \
    ${TOOLS}/venv/bin/pip -q install --upgrade pip && \
    ${TOOLS}/venv/bin/pip -q install klayout==0.30.5 PyYAML==6.0.3 click numpy matplotlib

# 7. Benchmark harnesses + CUPTI probe
COPY v2/scripts /workspace/scripts
RUN gcc -shared -fPIC -O2 -I/usr/local/cuda/include /workspace/scripts/launch_count.c \
      -L/usr/local/cuda/lib64 -Wl,-rpath,/usr/local/cuda/lib64 -lcupti -o ${TOOLS}/launch_count.so

WORKDIR /workspace
CMD ["/bin/bash"]
