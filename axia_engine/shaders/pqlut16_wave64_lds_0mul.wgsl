// Mako Overdrive G2 — Kernel PQ-LUT-16 Tiled para Radeon RX Vega 7 (Wave64 + LDS 0-MUL).
//
// Correcao cirurgica do bug de tiling auditado:
//  - Antes: 1 linha por workgroup -> recarregava 32 KiB de DDR4 por subespaco (0,0625 FLOPs/byte);
//  - Agora: M_TILE = 64 linhas x 64 tokens por workgroup Wave64 (@workgroup_size(64, 1, 1)),
//    compartilhando UMA unica carga cooperativa de 32 KiB na `lds_lut` para todas as 64 linhas
//    (amortizacao 64x na banda DDR4!), com sub-tiles de 8 acumuladores i32 em VGPRs por passada;
//  - Layout LDS `((s << 10u) | (code << 6u) | lid)`: como `(code << 6u)` e multiplo exato de
//    32 bancos LDS (64 = 2x32), a lane `lid` acessa sempre o banco `lid & 31u` -> 0 bank conflicts;
//  - Estritamente 0 instrucoes MUL no WGSL e no SPIR-V (enderecamento via shift/add 0-MUL).

@group(0) @binding(0) var<storage, read> params: array<u32>;
@group(0) @binding(1) var<storage, read> codes: array<u32>;
@group(0) @binding(2) var<storage, read> lut: array<i32>;
@group(0) @binding(3) var<storage, read_write> out: array<i32>;

// 32 KiB LUT cooperativa: 8 subespacos x 16 centroides PQ-4bit x 64 tokens
var<workgroup> lds_lut: array<i32, 8192>;
// 16 KiB acumuladores do tile M_TILE=64 linhas x 64 tokens (total LDS = 48 KiB <= 64 KiB Vega 7)
var<workgroup> lds_acc: array<i32, 4096>;

fn mul_u32_0mul(a_in: u32, b_in: u32) -> u32 {
  var a: u32 = a_in;
  var b: u32 = b_in;
  var acc: u32 = 0u;
  for (var k: u32 = 0u; k < 24u; k = k + 1u) {
    if ((b & 1u) != 0u) {
      acc = acc + a;
    }
    a = a << 1u;
    b = b >> 1u;
  }
  return acc;
}

@compute @workgroup_size(64, 1, 1)
fn pqlut16_wave64_tiled_0mul(
  @builtin(workgroup_id) wid: vec3<u32>,
  @builtin(local_invocation_index) lid: u32
) {
  let M: u32 = params[0];
  let T_tokens: u32 = params[1];
  let N_sub_groups: u32 = params[2];
  let T_shift: u32 = params[3];

  let row_base: u32 = wid.x << 6u;
  let tok_group: u32 = wid.y;
  let tok: u32 = (tok_group << 6u) + lid;

  // Zera os 64 acumuladores da coluna `lid` no tile M_TILE = 64
  for (var r0: u32 = 0u; r0 < 64u; r0 = r0 + 1u) {
    lds_acc[(r0 << 6u) | lid] = 0;
  }
  workgroupBarrier();

  let lut_tgroup_base: u32 = mul_u32_0mul(tok_group, N_sub_groups << 13u);

  for (var sg: u32 = 0u; sg < N_sub_groups; sg = sg + 1u) {
    // 1) UMA unica carga cooperativa de 32 KiB (8192 i32 = 128 elementos/thread) da DDR4 -> LDS
    let lut_sg_base: u32 = lut_tgroup_base + (sg << 13u);
    for (var load_idx: u32 = 0u; load_idx < 128u; load_idx = load_idx + 1u) {
      let lpos: u32 = (load_idx << 6u) | lid;
      lds_lut[lpos] = lut[lut_sg_base + lpos];
    }
    workgroupBarrier();

    // 2) Reuso 64x da mesma lds_lut: processa M_TILE = 64 linhas em 8 sub-tiles de 8 VGPRs
    let code_sg_base: u32 = mul_u32_0mul(sg, M) + row_base;
    for (var r_blk: u32 = 0u; r_blk < 8u; r_blk = r_blk + 1u) {
      let r_off: u32 = r_blk << 3u;
      let w0: u32 = codes[code_sg_base + r_off + 0u];
      let w1: u32 = codes[code_sg_base + r_off + 1u];
      let w2: u32 = codes[code_sg_base + r_off + 2u];
      let w3: u32 = codes[code_sg_base + r_off + 3u];
      let w4: u32 = codes[code_sg_base + r_off + 4u];
      let w5: u32 = codes[code_sg_base + r_off + 5u];
      let w6: u32 = codes[code_sg_base + r_off + 6u];
      let w7: u32 = codes[code_sg_base + r_off + 7u];

      var a0: i32 = lds_acc[((r_off + 0u) << 6u) | lid];
      var a1: i32 = lds_acc[((r_off + 1u) << 6u) | lid];
      var a2: i32 = lds_acc[((r_off + 2u) << 6u) | lid];
      var a3: i32 = lds_acc[((r_off + 3u) << 6u) | lid];
      var a4: i32 = lds_acc[((r_off + 4u) << 6u) | lid];
      var a5: i32 = lds_acc[((r_off + 5u) << 6u) | lid];
      var a6: i32 = lds_acc[((r_off + 6u) << 6u) | lid];
      var a7: i32 = lds_acc[((r_off + 7u) << 6u) | lid];

      for (var s: u32 = 0u; s < 8u; s = s + 1u) {
        let sh: u32 = s << 2u;
        let sb: u32 = (s << 10u) | lid;
        a0 = a0 + lds_lut[sb | (((w0 >> sh) & 15u) << 6u)];
        a1 = a1 + lds_lut[sb | (((w1 >> sh) & 15u) << 6u)];
        a2 = a2 + lds_lut[sb | (((w2 >> sh) & 15u) << 6u)];
        a3 = a3 + lds_lut[sb | (((w3 >> sh) & 15u) << 6u)];
        a4 = a4 + lds_lut[sb | (((w4 >> sh) & 15u) << 6u)];
        a5 = a5 + lds_lut[sb | (((w5 >> sh) & 15u) << 6u)];
        a6 = a6 + lds_lut[sb | (((w6 >> sh) & 15u) << 6u)];
        a7 = a7 + lds_lut[sb | (((w7 >> sh) & 15u) << 6u)];
      }

      lds_acc[((r_off + 0u) << 6u) | lid] = a0;
      lds_acc[((r_off + 1u) << 6u) | lid] = a1;
      lds_acc[((r_off + 2u) << 6u) | lid] = a2;
      lds_acc[((r_off + 3u) << 6u) | lid] = a3;
      lds_acc[((r_off + 4u) << 6u) | lid] = a4;
      lds_acc[((r_off + 5u) << 6u) | lid] = a5;
      lds_acc[((r_off + 6u) << 6u) | lid] = a6;
      lds_acc[((r_off + 7u) << 6u) | lid] = a7;
    }
    workgroupBarrier();
  }

  // Escrita final coalescida na memoria global (0-MUL via shift quando T e potencia de 2)
  if (tok < T_tokens) {
    for (var rw: u32 = 0u; rw < 64u; rw = rw + 1u) {
      let gr: u32 = row_base + rw;
      if (gr < M) {
        let out_idx: u32 = select(mul_u32_0mul(gr, T_tokens) + tok, (gr << T_shift) + tok, T_shift > 0u);
        out[out_idx] = lds_acc[(rw << 6u) | lid];
      }
    }
  }
}
