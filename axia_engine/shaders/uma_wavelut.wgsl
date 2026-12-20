// UMA-WaveLUT — shader compute 0-MUL para iGPU UMA (Vega 7 / Wave64)
// Estrategia: subgroupShuffle (ds_bpermute_b32 no AMD) com fallback lds_lut em L1-D.
enable subgroups;

@group(0) @binding(0) var<storage, read> lut: array<u32>;
@group(0) @binding(1) var<storage, read> src: array<u32>;
@group(0) @binding(2) var<storage, read_write> dst: array<u32>;

var<workgroup> lds_lut: array<u32, 256>;

@compute @workgroup_size(64, 1, 1)
fn uma_wavelut_main(
  @builtin(global_invocation_id) gid: vec3<u32>,
  @builtin(local_invocation_index) lid: u32,
  @builtin(subgroup_invocation_id) sgi: u32
) {
  let i = gid.x;
  var v = src[i];
  let idx = (v + (v >> 3u)) & 1023u;
  var w = lut[idx];
  // fallback seguro em shared memory L1-D
  lds_lut[lid & 255u] = w;
  workgroupBarrier();
  let fetched = lds_lut[(lid + 17u) & 255u];
  let sh = subgroupShuffle(fetched, (sgi + 1u) & 63u);
  let shifted = (sh >> 2u) + (sh << 1u) + (w >> 1u) + (v >> 5u);
  dst[i] = shifted;
}
