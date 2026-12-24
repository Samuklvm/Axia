// shannonic_tans_rwh4_vega7.wgsl — Decodificador Cooperativo Shannonic tANS + [RWH]_4 0-MUL na LDS da Vega 7
// Arquitetura: 1 Wave64 (64 threads) por tile 8x8; estado 530 B por wavefront; 0 instrucoes MUL/DIV.
// Replay deterministico CPU-iGPU (IsoMoE) garantindo 0 router flips e reconstrucao bit-exata.

struct TansEntry {
    sym: u32,
    nbits: u32,
    new_state_base: u32,
    pad: u32,
};

struct Params {
    n_tiles: u32,
    table_mask: u32,
    tile_stride_words: u32,
    pad: u32,
};

@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> tans_table: array<TansEntry>;
@group(0) @binding(2) var<storage, read> bitstream_words: array<u32>;
@group(0) @binding(3) var<storage, read> init_states: array<u32>;
@group(0) @binding(4) var<storage, read_write> out_nibs: array<u32>;

// LDS <= 16 KiB por workgroup (448 KiB LDS total na Vega 7 @ 1.702 GB/s)
var<workgroup> lds_sym_buf: array<i32, 256>;
var<workgroup> lds_wave_state: array<u32, 136>; // 544 bytes (~530 B estado Shannonic tANS)

fn rwh4_inv_inplace(base: u32) {
    let y0: i32 = lds_sym_buf[base];
    let y1: i32 = lds_sym_buf[base + 1u];
    let y2: i32 = lds_sym_buf[base + 2u];
    let y3: i32 = lds_sym_buf[base + 3u];

    let s2: i32 = y0 - (y1 >> 1u);
    let s1: i32 = s2 + y1;
    let d2: i32 = y2 - (y3 >> 1u);
    let d1: i32 = d2 + y3;
    let b:  i32 = s1 - (d1 >> 1u);
    let a:  i32 = b + d1;
    let d:  i32 = s2 - (d2 >> 1u);
    let c:  i32 = d + d2;

    lds_sym_buf[base]      = a;
    lds_sym_buf[base + 1u] = b;
    lds_sym_buf[base + 2u] = c;
    lds_sym_buf[base + 3u] = d;
}

fn phi4_inv(q: i32) -> u32 {
    if (q >= 0) {
        return u32(q) & 15u;
    }
    return u32(7 - q) & 15u;
}

@compute @workgroup_size(64, 1, 1)
fn shannonic_tans_rwh4_decode(@builtin(workgroup_id) wid: vec3<u32>,
                              @builtin(local_invocation_id) lid_v: vec3<u32>) {
    let lid: u32 = lid_v.x;
    let tile_id: u32 = wid.x;
    if (tile_id >= params.n_tiles) {
        return;
    }

    // 64 lanes decodificam 4 simbolos cada = 256 simbolos (64 quartetas [RWH]_4) por tile sem MUL
    let lane_idx: u32 = (tile_id << 6u) + lid;
    var state: u32 = init_states[lane_idx];
    lds_wave_state[lid] = state;

    let word_base: u32 = (tile_id << 7u) + (lid << 1u);
    var bit_buf: u32 = bitstream_words[word_base];
    var bit_next: u32 = bitstream_words[word_base + 1u];
    var bits_left: u32 = 32u;

    let qbase: u32 = lid << 2u;
    for (var s: u32 = 0u; s < 4u; s = s + 1u) {
        let idx: u32 = state & params.table_mask;
        let ent: TansEntry = tans_table[idx];
        let raw_q: i32 = i32(ent.sym) - 8;
        lds_sym_buf[qbase + s] = raw_q;

        let nb: u32 = ent.nbits;
        var extra: u32 = 0u;
        if (nb > 0u) {
            if (bits_left < nb) {
                let take: u32 = bits_left;
                let rem: u32 = nb - take;
                let lo: u32 = bit_buf & ((1u << take) - 1u);
                let hi: u32 = bit_next & ((1u << rem) - 1u);
                extra = lo | (hi << take);
                bit_buf = bit_next >> rem;
                bits_left = 32u - rem;
            } else {
                extra = bit_buf & ((1u << nb) - 1u);
                bit_buf = bit_buf >> nb;
                bits_left = bits_left - nb;
            }
        }
        state = ent.new_state_base + extra;
    }
    lds_wave_state[lid + 64u] = state;
    workgroupBarrier();

    // Inversao [RWH]_4 0-MUL cooperativa em LDS
    rwh4_inv_inplace(qbase);
    workgroupBarrier();

    // Emissao bit-exata dos 4 nibbles E2M1 empacotados em 1 u32 por lane
    let n0: u32 = phi4_inv(lds_sym_buf[qbase]);
    let n1: u32 = phi4_inv(lds_sym_buf[qbase + 1u]);
    let n2: u32 = phi4_inv(lds_sym_buf[qbase + 2u]);
    let n3: u32 = phi4_inv(lds_sym_buf[qbase + 3u]);
    out_nibs[lane_idx] = n0 | (n1 << 4u) | (n2 << 8u) | (n3 << 12u);
}
