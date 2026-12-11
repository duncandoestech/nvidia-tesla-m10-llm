#!/usr/bin/env python3
"""Read-only: NV2080_CTRL_CMD_FB_GET_INFO_V2 (0x20801303), every index 0..0x40 asked alone, on device 0.
Usage: fbinfo_probe.py [CTL_DEV [GPU_DEV]]  (default /dev/nvidiactl /dev/nvidia0). Prints JSON {index: value | "st=0x.."}."""
import ctypes as C, fcntl, json, os, struct, sys
ctl = sys.argv[1] if len(sys.argv) > 1 else "/dev/nvidiactl"
gpu = sys.argv[2] if len(sys.argv) > 2 else "/dev/nvidia0"
fd = os.open(ctl, os.O_RDWR)
gfd = os.open(gpu, os.O_RDWR)  # keeps the GPU initialized while we ask
ALLOC, CONTROL, FREE = 0xc030462b, 0xc020462a, 0xc0104629
def alloc(root, parent, new, cls, params):
    buf = C.create_string_buffer(bytes(params), len(params)) if params else None
    top = bytearray(struct.pack("<IIIIQQIII4x", root, parent, new, cls, C.addressof(buf) if buf else 0, 0, len(params) if params else 0, 0, 0))
    fcntl.ioctl(fd, ALLOC, top, True)
    st = struct.unpack_from("<I", top, 40)[0]
    if st: raise SystemExit(f"alloc class 0x{cls:x} status 0x{st:x}")
    return struct.unpack_from("<I", top, 8)[0]
def control(client, obj, cmd, params):
    buf = C.create_string_buffer(bytes(params), len(params))
    top = bytearray(struct.pack("<IIIIQII", client, obj, cmd, 0, C.addressof(buf), len(params), 0))
    fcntl.ioctl(fd, CONTROL, top, True)
    return struct.unpack_from("<I", top, 28)[0], buf.raw
root = alloc(0, 0, 0, 0, None)
try:
    dev = alloc(root, root, 0xcaf00001, 0x80, bytearray(56))          # NV01_DEVICE_0, deviceId 0
    sub = alloc(root, dev, 0xcaf00002, 0x2080, bytearray(4))          # NV20_SUBDEVICE_0, subDeviceId 0
    out = {}
    for idx in range(0x41):
        p = bytearray(1028); struct.pack_into("<II", p, 0, 1, idx)
        st, raw = control(root, sub, 0x20801303, p)
        out[f"0x{idx:02x}"] = struct.unpack_from("<I", raw, 8)[0] if st == 0 else f"st=0x{st:x}"
    print(json.dumps(dict(ctl=ctl, fb_info_v2=out), indent=1))
finally:
    top = bytearray(struct.pack("<IIII", root, 0, root, 0)); fcntl.ioctl(fd, FREE, top, True)
    os.close(gfd); os.close(fd)
