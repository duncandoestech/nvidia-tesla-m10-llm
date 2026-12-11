# Guest helper: hold a CUDA context open for N seconds (keeps GR powered for register reads).
import ctypes, sys, time
cu = ctypes.CDLL("libcuda.so.1")
dev, ctx = ctypes.c_int(), ctypes.c_void_p()
print("init", cu.cuInit(0), "get", cu.cuDeviceGet(ctypes.byref(dev), 0), "ctx", cu.cuCtxCreate_v2(ctypes.byref(ctx), 0, dev), flush=True)
time.sleep(float(sys.argv[1]) if len(sys.argv) > 1 else 15)
