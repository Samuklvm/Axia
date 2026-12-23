// Axia Hyper-Forge — Wave64 rANS 32-bit Coalescido + LDS CDF (64 estados independentes, Vega 7)
//
// Otimizacoes GCN5 aplicadas:
//  - Carga cooperativa unica da CDF (2.0 KiB) em `var<workgroup> lds_cdf` (2 ciclos/lookup);
//  - Leitura 100% coalescida entre as 64 lanes da Wave64: `sym_in_u32[wi * n_streams + sid]`
//    (cada Wave64 faz 1 unico burst contiguo de 256 B na DDR4!);
//  - Reciproco pre-computado (mulhi_u32) -> ZERO divisoes inteiras em software no GCN5;
//  - Escrita coalescida no buffer de saida + ZERO barreiras LDS dentro do laco de codificacao!

struct RansWaveParams {
    words_per_stream: u32, // palavras u32 (4 simbolos) por stream
    out_stride_u32: u32,   // palavras de saida por stream (coalescidas)
    n_streams: u32,        // total de streams = workgroups * 64
    _pad: u32,
};

@group(0) @binding(0) var<uniform> params: RansWaveParams;
@group(0) @binding(1) var<storage, read> sym_in_u32: array<u32>;
@group(0) @binding(2) var<storage, read> cdf_lut: array<u32>; // [512]: 2*s = freq|(cum<<16), 2*s+1 = rcp32
@group(0) @binding(3) var<storage, read_write> out_words: array<u32>;
@group(0) @binding(4) var<storage, read_write> out_meta: array<u32>; // [2*sid]: final_state, byte_count

const RANS_L: u32 = 8388608u; // 1 << 23
var<workgroup> lds_cdf: array<u32, 512>; // 2.0 KiB LDS -> zero trafego DDR4 para CDF

fn mulhi_u32(a: u32, b: u32) -> u32 {
    let a_lo = a & 0xFFFFu;
    let a_hi = a >> 16u;
    let b_lo = b & 0xFFFFu;
    let b_hi = b >> 16u;
    let p0 = a_lo * b_lo;
    let p1 = a_lo * b_hi;
    let p2 = a_hi * b_lo;
    let p3 = a_hi * b_hi;
    let mid = (p0 >> 16u) + (p1 & 0xFFFFu) + (p2 & 0xFFFFu);
    return p3 + (p1 >> 16u) + (p2 >> 16u) + (mid >> 16u);
}

@compute @workgroup_size(64, 1, 1)
fn main(
    @builtin(global_invocation_id) gid: vec3<u32>,
    @builtin(local_invocation_id) lid: vec3<u32>
) {
    // 1) Carga cooperativa unica da tabela CDF (512 u32 = 2 KiB) em LDS
    for (var ci: u32 = lid.x; ci < 512u; ci = ci + 64u) {
        lds_cdf[ci] = cdf_lut[ci];
    }
    workgroupBarrier();

    let sid = gid.x;
    let n_str = params.n_streams;
    if (sid >= n_str) {
        return;
    }

    var x: u32 = RANS_L;
    var out_cnt: u32 = 0u;
    var byte_acc: u32 = 0u;
    var byte_pos: u32 = 0u;

    // 2) Loop de codificacao sem NENHUMA barreira LDS e 100% coalescido em DDR4
    var wi: u32 = params.words_per_stream;
    loop {
        if (wi == 0u) { break; }
        wi = wi - 1u;
        let packed4 = sym_in_u32[wi * n_str + sid];
        for (var bi: u32 = 4u; bi > 0u; bi = bi - 1u) {
            let sh = (bi - 1u) << 3u;
            let sym = (packed4 >> sh) & 0xFFu;
            let entry = lds_cdf[sym << 1u];
            let rcp = lds_cdf[(sym << 1u) + 1u];
            let freq = entry & 0xFFFFu;
            let start = (entry >> 16u) & 0xFFFFu;
            let x_max = freq << 19u;
            loop {
                if (x < x_max) { break; }
                let b = x & 0xFFu;
                byte_acc = byte_acc | (b << (byte_pos << 3u));
                byte_pos = byte_pos + 1u;
                if (byte_pos == 4u) {
                    if (out_cnt < params.out_stride_u32) {
                        out_words[out_cnt * n_str + sid] = byte_acc;
                        out_cnt = out_cnt + 1u;
                    }
                    byte_acc = 0u;
                    byte_pos = 0u;
                }
                x = x >> 8u;
            }
            var q: u32 = select(mulhi_u32(x, rcp), x, freq == 1u);
            if (q * freq > x) { q = q - 1u; }
            let rem = x - q * freq;
            x = (q << 12u) + rem + start;
        }
    }

    if (byte_pos > 0u && out_cnt < params.out_stride_u32) {
        out_words[out_cnt * n_str + sid] = byte_acc;
        out_cnt = out_cnt + 1u;
    }

    out_meta[sid << 1u] = x;
    out_meta[(sid << 1u) + 1u] = (out_cnt << 2u) - select(0u, 4u - byte_pos, byte_pos > 0u);
}
