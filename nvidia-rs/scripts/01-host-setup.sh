#!/bin/bash
# Phase 1 on testhost: toolchain, clone, NVIDIA 580.178.04 package, qemu/busybox, build nvidia_rs.ko.
# Nothing here touches the running stock driver or the GPUs.
set -u
W=/data/nvdriver-m10
mkdir -p "$W/logs"
exec > >(tee -a "$W/logs/01-setup.log") 2>&1
step() { echo; echo "=== $(date '+%F %T') $*"; }

step "packages (qemu, busybox, clang/lld for the build, unicorn for oracles)"
sudo -n dnf -y install qemu-system-x86-core qemu-kvm busybox clang lld llvm python3-pip >/dev/null && echo DNF_OK || echo DNF_FAIL

step "rustup"
if [ ! -x "$HOME/.cargo/bin/rustup" ]; then
  curl -sSf https://sh.rustup.rs -o "$W/rustup-init.sh" && sh "$W/rustup-init.sh" -y --profile minimal --default-toolchain none --no-modify-path && echo RUSTUP_OK
fi
export PATH="$HOME/.cargo/bin:$PATH"

step "clone nvdriver"
if [ ! -d "$W/nvdriver/.git" ]; then
  git clone -q https://github.com/QuixiAI/nvdriver.git "$W/nvdriver"
fi
cd "$W/nvdriver" && git log --oneline -1
rustup show active-toolchain || rustup toolchain install 1.100.0 --profile minimal -c rustfmt -c clippy -t x86_64-unknown-none
rustc --version

step "NVIDIA 580.178.04 package (userspace + nv-kernel.o_binary for firmware extraction)"
cd "$W"
if [ ! -d "$W/NVIDIA-Linux-x86_64-580.178.04" ]; then
  curl -sSfLO https://download.nvidia.com/XFree86/Linux-x86_64/580.178.04/NVIDIA-Linux-x86_64-580.178.04.run && \
  sh NVIDIA-Linux-x86_64-580.178.04.run --extract-only >/dev/null && echo NVPKG_OK || echo NVPKG_FAIL
fi
ls -la "$W"/NVIDIA-Linux-x86_64-580.178.04/kernel*/nvidia/nv-kernel.o_binary 2>&1

step "make modules"
cd "$W/nvdriver"
time make modules -j"$(nproc)" > "$W/logs/01-make-modules.log" 2>&1; echo "MAKE_MODULES_RC=$?"
tail -25 "$W/logs/01-make-modules.log"
ls -la kernel-open/*.ko 2>&1
step "done"
