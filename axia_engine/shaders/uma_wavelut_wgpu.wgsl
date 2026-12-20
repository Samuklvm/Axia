// UMA-WaveLUT — variante WGSL portatil para wgpu/Naga (Vulkan/DX12 real, Vega 7).
// 0 MUL (nenhum operador de multiplicacao); LUT compartilhada em workgroup lds_lut 1024 u32.
@group(0) @binding(0) var<storage, read> lut: array<u32>;
@group(0) @binding(1) var<storage, read> src: array<u32>;
@group(0) @binding(2) var<storage, read_write> dst: array<u32>;
@group(0) @binding(3) var<storage, read> params: array<u32>;

var<workgroup> lds_lut: array<u32, 1024>;

@compute @workgroup_size(256, 1, 1)
fn uma_wavelut_main(
  @builtin(global_invocation_id) gid: vec3<u32>,
  @builtin(local_invocation_index) lid: u32
) {
  var k: u32 = lid;
  loop {
    if (k >= 1024u) { break; }
    lds_lut[k] = lut[k];
    k = k + 256u;
  }
  workgroupBarrier();
  let i = gid.x;
  if (i >= arrayLength(&src)) { return; }
  let v = src[i];
  let w = lds_lut[v & 1023u];
  let sh = params[0];
  dst[i] = w + (v >> sh) + (w << 1u);
}
