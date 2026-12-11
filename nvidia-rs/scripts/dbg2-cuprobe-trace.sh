#!/bin/sh
# Guest: run only cuprobe with m10_trace=1 and save the full kernel log to the repo mount.
echo "M10MARK cuprobe start" > /dev/kmsg
timeout 120 cuprobe; echo "cuprobe rc=$?"
echo "M10MARK cuprobe end" > /dev/kmsg
dmesg > /repo/target/guest-dmesg-$1.txt
echo "saved dmesg $(wc -l < /repo/target/guest-dmesg-$1.txt) lines"
