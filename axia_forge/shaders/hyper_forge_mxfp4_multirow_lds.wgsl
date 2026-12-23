// Axia Hyper-Forge — Compute Shader Multi-Linha MXFP4 Zero-Dequant para AMD Vega 7 (GCN5)
//
// Invariantes auditadas e os 3 fixes obrigatorios aplicados:
//  - TILE_M = 16 linhas x 64 blocos MXFP4 por Wave64 (@workgroup_size(64, 1, 1));
//  - LDS total <= 21.2 KiB (<= 22.13 KiB <= 32 KiB -> 2 WGs/CU na Vega 7);
//  - lds_ay com stride 65 (16 * 65 = 1040 i32 = 4.06 KiB) -> 0 conflitos nos 32 bancos GCN5;
//  - 256 centroides ternarios 16D em 1.00 KiB LDS;
//  - FIX 1 (Sinais & Shift Assinado): lds_e2m1_lut com sinais negativos explicitos em 9..15
//    e shift assinado (delta >= 0 left-shift; delta < 0 right-shift arredondado, sem clamp(0));
//  - FIX 2 (Zero corrida em out_ay_f32): laco tile_b_offset interno ao kernel, escrita unica;
//  - FIX 3 (0-MUL estrito no SPIR-V): zero operador `*`, apenas shifts/adicoes e ldexp().

struct HyperForgeParams {
    n_rows: u32,
    blocks_per_row: u32,
    r_sketch: u32,
    seed: u32,
};

@group(0) @binding(0) var<uniform> params: HyperForgeParams;
@group(0) @binding(1) var<storage, read> packed_u32: array<u32>;
@group(0) @binding(2) var<storage, read> e8m0_u32: array<u32>;
@group(0) @binding(3) var<storage, read> centroids_u32: array<u32>;
@group(0) @binding(4) var<storage, read_write> out_ay_f32: array<f32>;

const TILE_M: u32 = 16u;
const TILE_B: u32 = 64u;
const AY_STRIDE: u32 = 65u; // stride 65 -> 0 conflitos nos 32 bancos LDS GCN5

var<workgroup> lds_ay: array<i32, 1040>;        // 16 * 65 * 4B = 4.06 KiB
var<workgroup> lds_e2m1_lut: array<i32, 16>;    // 64 B (sinais negativos explicitos 9..15)
var<workgroup> lds_centroids: array<u32, 256>;  // 1.00 KiB (256 centroides ternarios 16D)
var<workgroup> lds_e8_base: array<u32, 16>;     // 64 B (mediana E8M0 por linha do tile)
var<workgroup> lds_blk_cache: array<u32, 4096>; // 16.00 KiB cache cooperativo de blocos (Total LDS = 21.19 KiB)

fn arx_mix32(a: u32, b: u32, seed: u32) -> u32 {
    var x: u32 = a ^ seed;
    var y: u32 = b + 0x9E3779B9u;
    x = (x + y) ^ ((x << 7u) | (x >> 25u));
    y = (y + x) ^ ((y << 13u) | (y >> 19u));
    x = (x ^ (y >> 11u)) + (y << 5u);
    return x ^ (x >> 16u);
}

fn read_u8_from_u32(buf_idx: u32) -> u32 {
    let w = e8m0_u32[buf_idx >> 2u];
    let sh = (buf_idx & 3u) << 3u;
    return (w >> sh) & 0xFFu;
}

fn median5(a0: u32, a1: u32, a2: u32, a3: u32, a4: u32) -> u32 {
    var v: array<u32, 5> = array<u32, 5>(a0, a1, a2, a3, a4);
    for (var i: u32 = 1u; i < 5u; i = i + 1u) {
        let key = v[i];
        var j: i32 = i32(i) - 1;
        loop {
            if (j < 0 || v[u32(j)] <= key) { break; }
            v[u32(j + 1)] = v[u32(j)];
            j = j - 1;
        }
        v[u32(j + 1)] = key;
    }
    return v[2];
}

// FIX 1: Shift com sinal — left-shift se delta >= 0, right-shift arredondado se delta < 0
fn signed_scale_shift(val: i32, delta: i32) -> i32 {
    if (delta == 0) {
        return val;
    }
    if (delta > 0) {
        let sh = u32(min(delta, 14));
        return val << sh;
    }
    let rsh = u32(-delta);
    if (rsh >= 15u) {
        return 0;
    }
    let half = 1 << (rsh - 1u);
    if (val >= 0) {
        return (val + half) >> rsh;
    }
    return -((-val + half) >> rsh);
}

// Multiplicacao por blocks_per_row usando shift-add (0 instrucoes MUL no SPIR-V)
fn mul_u32_0mul(a: u32, b: u32) -> u32 {
    var acc: u32 = 0u;
    var x: u32 = a;
    var y: u32 = b;
    for (var bit: u32 = 0u; bit < 24u; bit = bit + 1u) {
        if ((y & 1u) != 0u) {
            acc = acc + x;
        }
        x = x << 1u;
        y = y >> 1u;
        if (y == 0u) { break; }
    }
    return acc;
}

@compute @workgroup_size(64, 1, 1)
fn main(
    @builtin(workgroup_id) wid: vec3<u32>,
    @builtin(local_invocation_id) lid: vec3<u32>
) {
    let lane = lid.x;
    let row_base = wid.x << 4u; // FIX 3: wid.x * TILE_M (16) -> << 4u (0 MUL)
    let bpr = params.blocks_per_row;
    let r_mask = params.r_sketch - 1u;

    // 1) Inicializa lds_e2m1_lut com sinais negativos explicitos em 9..15 (FIX 1, 0 MUL)
    if (lane < 16u) {
        let s1: i32 = 1;
        let s2: i32 = s1 + s1;
        let s3: i32 = s2 + s1;
        let s4: i32 = s2 + s2;
        let s6: i32 = s4 + s2;
        let s8: i32 = s4 + s4;
        let s12: i32 = s8 + s4;
        var v: i32 = 0;
        switch (lane) {
            case 0u:  { v = 0; }
            case 1u:  { v = s1; }
            case 2u:  { v = s2; }
            case 3u:  { v = s3; }
            case 4u:  { v = s4; }
            case 5u:  { v = s6; }
            case 6u:  { v = s8; }
            case 7u:  { v = s12; }
            case 8u:  { v = 0; }
            case 9u:  { v = -s1; }
            case 10u: { v = -s2; }
            case 11u: { v = -s3; }
            case 12u: { v = -s4; }
            case 13u: { v = -s6; }
            case 14u: { v = -s8; }
            default:  { v = -s12; }
        }
        lds_e2m1_lut[lane] = v;
    }

    // 2) Carga cooperativa dos 256 centroides ternarios 16D (1.00 KiB LDS)
    for (var ci: u32 = lane; ci < 256u; ci = ci + 64u) {
        lds_centroids[ci] = centroids_u32[ci];
    }

    // 3) Mediana exata 5 amostras E8M0 por linha do tile + zera lds_ay (stride 65)
    if (lane < TILE_M) {
        let r_global = row_base + lane;
        if (r_global < params.n_rows) {
            let row_blk_off = mul_u32_0mul(r_global, bpr);
            let b_last = select(0u, bpr - 1u, bpr > 0u);
            let b_q1 = b_last >> 2u;
            let b_mid = b_last >> 1u;
            let b_q3 = b_mid + b_q1;
            lds_e8_base[lane] = median5(
                read_u8_from_u32(row_blk_off),
                read_u8_from_u32(row_blk_off + b_q1),
                read_u8_from_u32(row_blk_off + b_mid),
                read_u8_from_u32(row_blk_off + b_q3),
                read_u8_from_u32(row_blk_off + b_last)
            );
        } else {
            lds_e8_base[lane] = 127u;
        }
    }
    for (var zi: u32 = lane; zi < 1040u; zi = zi + 64u) {
        lds_ay[zi] = 0;
    }
    workgroupBarrier();

    // 4) FIX 2: Itera tile_b_offset DENTRO do kernel -> zero corrida em out_ay_f32
    let tile_row_start_blk = mul_u32_0mul(row_base, bpr);
    for (var tile_b: u32 = 0u; tile_b < bpr; tile_b = tile_b + TILE_B) {
        let blk_end = min(tile_b + TILE_B, bpr);
        let blk_cnt = blk_end - tile_b;

        // Carga cooperativa dos blocos packed (4 u32 = 16 B por bloco) em lds_blk_cache
        var r_blk_base: u32 = tile_row_start_blk + tile_b;
        for (var rm: u32 = 0u; rm < TILE_M; rm = rm + 1u) {
            let r_global = row_base + rm;
            if (r_global < params.n_rows && lane < blk_cnt) {
                let g_word_base = (r_blk_base + lane) << 2u; // 4 u32/bloco (0 MUL)
                let l_word_base = ((rm << 6u) + lane) << 2u;
                lds_blk_cache[l_word_base]      = packed_u32[g_word_base];
                lds_blk_cache[l_word_base + 1u] = packed_u32[g_word_base + 1u];
                lds_blk_cache[l_word_base + 2u] = packed_u32[g_word_base + 2u];
                lds_blk_cache[l_word_base + 3u] = packed_u32[g_word_base + 3u];
            }
            r_blk_base = r_blk_base + bpr;
        }
        workgroupBarrier();

        // Cada thread (lane = coluna de sketch 0..63) acumula em lds_ay[rm*65 + lane]
        // garantindo 0 corridas entre threads e 0 conflitos de banco LDS!
        if (lane < params.r_sketch) {
            var rb_cursor: u32 = tile_row_start_blk + tile_b;
            for (var rm: u32 = 0u; rm < TILE_M; rm = rm + 1u) {
                let r_global = row_base + rm;
                if (r_global < params.n_rows) {
                    let e8_med = i32(lds_e8_base[rm]);
                    var local_acc: i32 = 0;
                    for (var bi: u32 = 0u; bi < blk_cnt; bi = bi + 1u) {
                        let b_global = tile_b + bi;
                        let h0 = arx_mix32(b_global, 0x1111u, params.seed);
                        let h1 = arx_mix32(b_global, 0x2222u, params.seed);
                        // Verifica se este bloco cai na coluna `lane` em algum dos 4 slots SparseStack(4,4)
                        var sign_sum: i32 = 0;
                        if ((h0 & r_mask) == lane) {
                            sign_sum = sign_sum + select(1, -1, (h0 & 0x8000u) != 0u);
                        }
                        let h0b = h0 >> 16u;
                        if ((h0b & r_mask) == lane) {
                            sign_sum = sign_sum + select(1, -1, (h0b & 0x8000u) != 0u);
                        }
                        if ((h1 & r_mask) == lane) {
                            sign_sum = sign_sum + select(1, -1, (h1 & 0x8000u) != 0u);
                        }
                        let h1b = h1 >> 16u;
                        if ((h1b & r_mask) == lane) {
                            sign_sum = sign_sum + select(1, -1, (h1b & 0x8000u) != 0u);
                        }
                        if (sign_sum != 0) {
                            let l_word_base = ((rm << 6u) + bi) << 2u;
                            var bsum: i32 = 0;
                            for (var w: u32 = 0u; w < 4u; w = w + 1u) {
                                let pw = lds_blk_cache[l_word_base + w];
                                bsum = bsum + lds_e2m1_lut[pw & 0xFu];
                                bsum = bsum + lds_e2m1_lut[(pw >> 4u) & 0xFu];
                                bsum = bsum + lds_e2m1_lut[(pw >> 8u) & 0xFu];
                                bsum = bsum + lds_e2m1_lut[(pw >> 12u) & 0xFu];
                                bsum = bsum + lds_e2m1_lut[(pw >> 16u) & 0xFu];
                                bsum = bsum + lds_e2m1_lut[(pw >> 20u) & 0xFu];
                                bsum = bsum + lds_e2m1_lut[(pw >> 24u) & 0xFu];
                                bsum = bsum + lds_e2m1_lut[(pw >> 28u) & 0xFu];
                            }
                            let e8_val = i32(read_u8_from_u32(rb_cursor + bi));
                            let scaled = signed_scale_shift(bsum, e8_val - e8_med);
                            // Aplica sign_sum (-4..+4) sem MUL (apenas adicoes)
                            if (sign_sum > 0) {
                                for (var rep: i32 = 0; rep < sign_sum; rep = rep + 1) {
                                    local_acc = local_acc + scaled;
                                }
                            } else {
                                for (var rep: i32 = 0; rep < -sign_sum; rep = rep + 1) {
                                    local_acc = local_acc - scaled;
                                }
                            }
                        }
                    }
                    let ay_idx = (rm << 6u) + rm + lane; // FIX 3: rm * 65 + lane (0 MUL)
                    lds_ay[ay_idx] = lds_ay[ay_idx] + local_acc;
                }
                rb_cursor = rb_cursor + bpr;
            }
        }
        workgroupBarrier();
    }

    // 5) Escrita unica final em out_ay_f32 usando ldexp() (FIX 3: 0 MUL, fator 1/2 absorvido em -129)
    if (lane < params.r_sketch) {
        for (var rm: u32 = 0u; rm < TILE_M; rm = rm + 1u) {
            let r_global = row_base + rm;
            if (r_global < params.n_rows) {
                let ay_idx = (rm << 6u) + rm + lane;
                let acc_i = lds_ay[ay_idx];
                let e8_base = i32(lds_e8_base[rm]);
                let out_idx = (r_global << 6u) + lane; // r_sketch = 64 -> << 6u (0 MUL)
                out_ay_f32[out_idx] = ldexp(f32(acc_i), e8_base - 129);
            }
        }
    }
}
