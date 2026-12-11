#!/bin/bash
# Phase 2 on testhost: firmware pack, staged 580.178.04 userspace, guest test files.
# Writes new files only: /usr/lib/firmware/nvidia-rs/580.178.04/*.fw and $W/nvdriver/target/*.
set -u
W=/data/nvdriver-m10
R=$W/nvdriver
PKG=$W/NVIDIA-Linux-x86_64-580.178.04
exec > >(tee -a "$W/logs/02-stage.log") 2>&1
step() { echo; echo "=== $(date '+%F %T') $*"; }
export PATH="$HOME/.cargo/bin:$PATH"
cd "$R"

step "firmware extraction (all pre-GSP families) from the 580.178.04 package"
OBJ=$(ls "$PKG"/kernel/nvidia/nv-kernel.o_binary)
sha256sum "$OBJ"
python3 tools/extract_gv100_firmware.py --rm-object "$OBJ" --family all && echo FW_EXTRACT_OK || echo FW_EXTRACT_FAIL
ls -la target/firmware/nvidia-rs/*/ 2>&1
for fw in target/firmware/nvidia-rs/*/*.fw; do
  rel=${fw#target/firmware/}
  sudo -n install -d -m 0755 "/usr/lib/firmware/$(dirname "$rel")"
  sudo -n install -m 0644 "$fw" "/usr/lib/firmware/$rel"
done
ls -la /usr/lib/firmware/nvidia-rs/580.178.04/

step "stage 580.178.04 userspace into target/nv178 (visible in the guest as /repo/target/nv178)"
S=$R/target/nv178
mkdir -p "$S/lib" "$S/bin"
for f in libcuda.so.580.178.04 libnvidia-ml.so.580.178.04 libnvidia-ptxjitcompiler.so.580.178.04 \
         libnvidia-gpucomp.so.580.178.04 libnvidia-nvvm.so.580.178.04 libnvidia-cfg.so.580.178.04; do
  [ -f "$PKG/$f" ] && cp -f "$PKG/$f" "$S/lib/" || echo "missing $f"
done
( cd "$S/lib" && for f in *.so.580.178.04; do b=${f%.580.178.04}; ln -sf "$f" "$b.1"; ln -sf "$f" "$b"; done
  ln -sf libnvidia-nvvm.so.580.178.04 libnvidia-nvvm.so.4 )
cp -f "$PKG/nvidia-smi" "$S/bin/"
cp -f "$W/scripts/cuprobe" "$S/bin/"
ls -la "$S/lib" "$S/bin"

step "guest test script"
cat > "$R/target/m10-guest-test.sh" <<'EOF'
#!/bin/sh
# Runs inside the disposable VM. $1 = label. Each step has its own timeout.
echo "M10TEST begin $1"
echo "M10TEST lspci"; cat /sys/bus/pci/devices/*/device 2>/dev/null | tr '\n' ' '; echo
echo "M10TEST dev"; ls -la /dev/nvidia* 2>&1
echo "M10TEST nvidia-smi-L"; timeout 60 nvidia-smi -L; echo "rc=$?"
echo "M10TEST nvidia-smi"; timeout 60 nvidia-smi; echo "rc=$?"
echo "M10TEST nvidia-smi-q"; timeout 90 nvidia-smi -q; echo "rc=$?"
echo "M10TEST cuprobe"; timeout 120 cuprobe; echo "rc=$?"
echo "M10TEST end"
EOF
chmod +x "$R/target/m10-guest-test.sh"
cp -f "$W/scripts/run_vfio_guest_m10.py" "$R/tools/vm/run_vfio_guest_m10.py"
step "done"
