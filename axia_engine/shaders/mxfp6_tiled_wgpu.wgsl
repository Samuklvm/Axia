// MXFP6-E2M3 tiled GEMM (Vega 7 / wgpu) — estritamente 0-MUL.
// LDS tiles (workgroup 64) + Nibble-LUT/shift + wavelut + subgroupShuffle.
enable subgroups;

@group(0) @binding(0) var<storage, read> codes: array<u32>;
@group(0) @binding(1) var<storage, read> acts: array<i32>;
@group(0) @binding(2) var<storage, read_write> out: array<i32>;

var<workgroup> tile_acts: array<i32, 64>;
var<workgroup> tile_codes: array<u32, 64>;
var<workgroup> wavelut: array<i32, 64>;

fn e2m3_q8(code: u32) -> i32 {
  let c = code & 63u;
  let sign = (c >> 5u) & 1u;
  let e = (c >> 3u) & 3u;
  let m = c & 7u;
  let mu = select(8u + m, m, e == 0u);
  let s = select(0u, e - 1u, e > 1u);
  let v = i32(mu << s);
  return select(v, -v, sign != 0u);
}

fn shift_add_q8(act: i32, q8: i32) -> i32 {
  var qq = q8;
  let neg = qq < 0;
  if (neg) {
    qq = 0 - qq;
  }
  var a = act;
  var acc: i32 = 0;
  for (var b = 0u; b < 6u; b = b + 1u) {
    if ((qq & 1) != 0) {
      acc = acc + a;
    }
    qq = qq >> 1u;
    a = a + a;
  }
  if (neg) {
    acc = 0 - acc;
  }
  return acc;
}

@compute @workgroup_size(64, 1, 1)
fn mxfp6_tiled_gemm(
  @builtin(global_invocation_id) gid: vec3<u32>,
  @builtin(local_invocation_index) lid: u32,
  @builtin(subgroup_invocation_id) sgi: u32
) {
  let base = gid.x & 63u;
  tile_acts[lid] = acts[base];
  tile_codes[lid] = codes[base];
  workgroupBarrier();
  let q = e2m3_q8(tile_codes[lid]);
  let part = shift_add_q8(tile_acts[lid], q);
  wavelut[lid] = part;
  workgroupBarrier();
  let other = subgroupShuffle(part, (sgi + 1u) & 63u);
  let sum2 = part + other + wavelut[(lid + 32u) & 63u];
  out[gid.x] = sum2;
}
