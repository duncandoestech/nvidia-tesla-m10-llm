
## Stock GM107 mmiotrace (2026-12-03, driver 580.196.07, in the VFIO guest)

TL;DR: The stock driver's RAMFC is almost the same as ours, and it does not write nouveau's extra words (+0xac/+0xb8/+0xfc stay 0), so the PB-timeslice theory is dead. The real difference is the address space. Stock channels use a Maxwell page directory in VRAM with a 40-bit limit (+0x200 = 0x00210000, +0x208 = 0xff_ffffffff). Our CUDA channels use a Volta-style PDE3 root: +0x200 = 0x05880c06 (sysmem, VER2 bit 10, 64K bit 11), limit 0x1ffff_ffffffff, plus subcontext PDBs at +0x2a0. GM107's MMU cannot walk that, so the PBDMA never fetches GPFIFO VA 0x2_0000_0000.

- [method] tools/vm guest with --driver stock, rmmod, mmiotrace on, insmod, ctxhold (cuInit + cuCtxCreate OK, ctx 0). The host was never traced: taint 12293 before and after, the die was restored to nvidia, and the grader returned 200. Scripts: /data/nvdriver-m10/hwmmio.sh plus nvdriver/target/mmio-stock.sh. Raw trace: nvdriver/target/mmio-mmio2.txt. Decode: /data/nvdriver-m10/handoff/stock-mmio-gm107.txt. The guest needs the host libcuda (580.196.07); nv178 libs give cuInit 803.
- [verified, trace] Stock CUDA GR channel RAMFC (chid 8-15), as written: +0x08 = 0xff1a0000 + chid*0x200 with +0x0c = 1 (USERD in VRAM), +0x10 = 0xface, +0x30 = 0x7ffff902, +0x48/+0x4c = GP_BASE, +0x84 = 0x20400000, +0x94 = 0x30000001, +0x9c = 0x100, +0xe4 = 0x20, +0xe8 = chid, +0xf8 = 0x10003080. No +0xac, +0xb8 or +0xfc write. Ours differs only by +0x9c = 0 (fifo.rs).
- [verified, trace] Stock instance PDB: +0x200 = 0x00210000, +0x204 = 0 (VRAM, no VER2/64K bits), +0x208 = 0xff_ffffffff (40-bit), +0x210/+0x214 = GR ctx 0x4_004c3004. The Dec 2 readback (inst-s6) agrees. Ours: rmapi_engine.rs:1485-1490 (also 1627, 1784, 2173, 3142) writes `pde3 | 0xc00 [| 2]` and limit 0x0001_ffff.
- [verified, trace] Stock FIFO order per channel: 0x800000+chid*8 = 0x80000000 | inst>>12, 0x800004+chid*8 = 0x11000400 (enable_set), then runlist submit (0x2270 = 0x001ff6a6/0x001ff6aa alternating buffers, 0x2274 = runlist<<20 | count). Runlist 0 ends at 0xb entries. 0x2254 = 0x1000fee0 (BAR1 USERD at 0xfee0000).
- [guess] The missing MMU fault is the remaining puzzle. A wrong-format PD may decode as "not present" without a reportable fault, or the fault may sit in a register we don't dump.

### Next (Juan)
1. Build the CUDA channel VA space in Maxwell format: a 2-level PD/PT (GF100 PDE: lo = big PT, hi = small PT; 128K big pages; 40-bit). Follow the golden-ctx PD builder, which already works on this chip (walker control 47470500). Write +0x200 without the 0xc00 bits, limit 0xff_ffffffff, and no +0x2a0 subcontext PDBs on GM107.
2. Set RAMFC +0x9c = 0x100 in fifo.rs initialize_ramfc. Revert the nouveau-only words (+0xac/+0xb8/+0xfc): stock does not write them.
3. Check the PTEs the UVM path writes for GPFIFO/USERD. They use the VER2 PTE layout; GM107 needs the GF100 PTE layout.
