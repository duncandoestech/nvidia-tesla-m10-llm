# hwtest 19 — 6784f74, die 06:00.0, 2026-12-04 09:46

## Result: the global-buffer map did not take effect
- cuCtxCreate still hangs (rc=143). Host fine, die back on nvidia, grader 200.
- Walks in chid 0's tree: slot0 GR ctx VA mapped (unchanged). Slots 1..3 (bundle 0x1_0000_6000, pagepool 0x1_0020_0000,
  attrib 0x1_0100_0000): PDE[0x20] = 0 -> STILL NOT MAPPED at hang time.
- Header compare: chid 0 header == golden header word for word where readable (+0x04 0x1a800, +0x08 1, +0x34 2,
  +0xec 0x301a5, +0xf0 0x100002, +0xf4 2, +0xfc 0x600dc0de). Golden patch_count/adr are 0 too. So the copy is faithful;
  the header is not the problem by itself.
- NOTE COLLISION: chid 0 header notes 0x4747_0620+i (i<64) run to 0x65f and overwrite the FECS/GPCCS notes
  0x4747_0640..0x657 (chid0 +0x80..+0xdc is unreadable; e.g. golden +0x90 = 2, chid0 slot shows FECS value). Move FECS/GPCCS to 0x4747_0680+.
- FECS/GPCCS/sched state same as test 18 (watchdog 0x80000, current/next 0x800fcad8, CTXSW_TIMEOUT).

## Why the map is invisible — no notes on any of its exits
ensure_globals_mapped (uvm_node.rs:631) can silently do nothing:
  a) find_tree_by_client_and_gpu_mut(client, gpu_id) -> None (tree keyed by token/other client?);
  b) global_ctx_buffers_phys() -> (0,0,0) triples: map_global_ctx_buffers skips them, returns true, and globals_mapped is set
     to true even though nothing was mapped (bug: require at least one mapped buffer);
  c) map_page_4k fails -> rollback, false.
Also: is the GSP FFI bind path (nv_rs_uvm_iface_bind_channel_resources) or Backend::bind_channel the one CUDA hits on GM107?

## Next (test 20)
1. Notes (new base 0x4747_0800 so nothing collides): entry to ensure_globals_mapped (client, gpu_id), tree found (0/1, root_phys),
   each (va, phys, size) triple, map result per buffer, final globals_mapped; same for Backend::bind_channel's globals map; a note
   in each bind path saying it ran (+ chid).
2. Fix (b): don't set globals_mapped unless every non-zero buffer mapped and at least one existed. If phys is 0 because the
   golden buffers live elsewhere (sysmem vs vidmem, or freed after golden save), say what the engine actually holds.
3. Check the map aperture: golden buffers are VRAM or sysmem? The walk of the golden ctx's VA space (golden_pdb) at those 3 VAs
   gives the real PTEs — note them too (golden-space walk at 0x1_0000_6000 etc.) and map the same phys/aperture.
4. Move FECS/GPCCS notes to 0x4747_0680+ (no overlap with the 64-word header dump).
5. Gate per hygiene (no outputs in kernel-open/ or target/), commit, handoff/ready.
