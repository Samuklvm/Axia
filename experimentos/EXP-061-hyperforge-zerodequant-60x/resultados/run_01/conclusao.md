# EXP-061 — Axia Hyper-Forge Zero-Dequant (>= 60x)

- **Status:** APROVADO
- **GPU:** `AMD Radeon(TM) Graphics` (`4.794 GB/s` Wave64 rANS bit-exato)
- **CPU 5T AVX2/Huff0 0-MUL:** `2.398 GB/s` (`0` MUL em assembly)
- **Vazao Combinada:** `7.192 GB/s` -> **`2.336 s/camada`** (**`64.21x`** vs `150 s`)
- **DFloat11-rANS BF16:** `10.5682 bpw` (`<= 10.65 bpw`), `0` bits divergentes
- **Equivalencia GPU vs CPU Sketch:** `max_diff = 0.0`
- **SHA-256 Bit-Exato:** `d90711f7ea96fc4f8a9e2ed046f63667581256d9cf5052d447911ccb2ae927bc` (`0` bits divergentes)
