// MXFP4 WaveLUT — variante WGSL portatil para wgpu/Naga (Vulkan/DX12 real, Vega 7).
// Bloco OCP de 32 elementos E2M1 + escala E8M0; 0 MUL; workgroup LUT de reducao 64 i32.
@group(0) @binding(0) var<storage, read> blocks: array<u32>;
@group(0) @binding(1) var<storage, read> scales: array<u32>;
@group(0) @binding(2) var<storage, read> acts: array<i32>;
@group(0) @binding(3) var<storage, read_write> out: array<i32>;

var<workgroup> wavelut: array<i32, 64>;

fn e2m1_mag(code: u32) -> i32 {
  let c = code & 7u;
  var v: i32 = 0;
  if (c == 1u) { v = 1; }
  else if (c == 2u) { v = 2; }
  else if (c == 3u) { v = 3; }
  else if (c == 4u) { v = 4; }
  else if (c == 5u) { v = 6; }
  else if (c == 6u) { v = 8; }
  else if (c == 7u) { v = 12; }
  return v;
}

@compute @workgroup_size(64, 1, 1)
fn mxfp4_wavelut_block32(
  @builtin(global_invocation_id) gid: vec3<u32>,
  @builtin(local_invocation_index) lid: u32
) {
  let e = gid.x;
  let blk = e >> 5u;
  let lane = e & 31u;
  var part: i32 = 0;
  if (blk < arrayLength(&out)) {
    let scale = scales[blk];
    if (scale != 255u) {
      let word = blocks[(blk << 3u) | (lane >> 3u)];
      let nib = (word >> ((lane & 7u) << 2u)) & 15u;
      let mag = e2m1_mag(nib);
      let act = acts[e];
      var bits: u32 = u32(mag);
      var shifted: i32 = act;
      var acc: i32 = 0;
      for (var k: u32 = 0u; k < 4u; k = k + 1u) {
        if ((bits & 1u) != 0u) { acc = acc + shifted; }
        bits = bits >> 1u;
        shifted = shifted + shifted;
      }
      if ((nib & 8u) != 0u) { part = -acc; } else { part = acc; }
    }
  }
  wavelut[lid] = part;
  workgroupBarrier();
  let blk_base = (gid.x >> 6u) << 1u;
  if (lid == 0u) {
    var sum: i32 = 0;
    for (var j: u32 = 0u; j < 32u; j = j + 1u) { sum = sum + wavelut[j]; }
    if (blk_base < arrayLength(&out)) { out[blk_base] = sum; }
  }
  if (lid == 32u) {
    var sum2: i32 = 0;
    for (var j: u32 = 32u; j < 64u; j = j + 1u) { sum2 = sum2 + wavelut[j]; }
    if (blk_base + 1u < arrayLength(&out)) { out[blk_base + 1u] = sum2; }
  }
}
