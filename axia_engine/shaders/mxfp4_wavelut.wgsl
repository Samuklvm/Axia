// MXFP4 WaveLUT — bloco OCP de 32 elementos E2M1 + escala E8M0
// Wave64 / subgroupShuffle (ds_bpermute_b32 na Vega 7), estritamente 0 MUL.
enable subgroups;

@group(0) @binding(0) var<storage, read> blocks: array<u32>;
@group(0) @binding(1) var<storage, read> scales: array<u32>;
@group(0) @binding(2) var<storage, read> acts: array<i32>;
@group(0) @binding(3) var<storage, read_write> out: array<i32>;

var<workgroup> wavelut: array<i32, 64>;

fn e2m1_x2(code: u32) -> i32 {
  let mag = (code + (code >> 1) + (code >> 2)) & 15u;
  let v = select(select(select(select(select(select(select(0, 1, code == 1u), 2, code == 2u), 3, code == 3u), 4, code == 4u), 6, code == 5u), 8, code == 6u), 12, code == 7u);
  return select(v, -v, (code & 8u) != 0u);
}

@compute @workgroup_size(64, 1, 1)
fn mxfp4_wavelut_block32(
  @builtin(global_invocation_id) gid: vec3<u32>,
  @builtin(local_invocation_index) lid: u32,
  @builtin(subgroup_invocation_id) sgi: u32
) {
  let blk = gid.x >> 5u;
  let lane = gid.x & 31u;
  let scale = scales[blk];
  let word = blocks[blk << 3u | (lane >> 3u)];
  let nib = (word >> ((lane & 7u) << 2u)) & 15u;
  let q = e2m1_x2(nib);
  let act = acts[gid.x];
  var part: i32 = 0;
  var bits = q;
  var shifted = act;
  for (var k = 0u; k < 6u; k = k + 1u) {
    if ((bits & 1) != 0) {
      part = part + shifted;
    }
    bits = bits >> 1;
    shifted = shifted + shifted;
  }
  wavelut[lid] = part;
  workgroupBarrier();
  let other = subgroupShuffle(part, (sgi + 1u) & 63u);
  let sum2 = part + other + wavelut[(lid + 32u) & 63u];
  let is_nan = scale == 255u;
  if (lane == 0u) {
    let scaled = select(sum2 >> 10, 0, is_nan);
    out[blk] = scaled;
  }
}
