"""Verificação opcional dos trechos emitidos. Requer Unicorn 2 no laboratório."""
from pathlib import Path
from random import Random
import re
from struct import pack
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_ARCH_X86, UC_MODE_64
from unicorn.arm64_const import UC_ARM64_REG_SP, UC_ARM64_REG_X0
from unicorn.x86_const import UC_X86_REG_RSP, UC_X86_REG_RAX

CORE = Path(__file__).resolve().parents[3]/'axia'


def trechos(idx, alvo):
    src = (CORE/'alvo.ax').read_text(encoding='utf-8')
    for nome in ('validar32','compactar32','distancia32'):
        func = src.split('fn emitir_'+nome+'(')[1].split('\n}')[0]
        blocos = re.findall(r'instr\(e,m,"([a-f0-9]+)","([a-f0-9]+)"', func)
        if nome == 'distancia32':
            a, b, c = blocos
            blocos = [a]+[b]*4+[c]
        codigo = bytes.fromhex(''.join(b[idx] for b in blocos))
        for sistema, ext in [('windows','.exe'),('linux','')]:
            f = CORE/'bin'/f'{sistema}-{alvo}'/('bancada'+ext)
            assert codigo and codigo in f.read_bytes(), (nome,f)
        yield codigo


def testar(idx, alvo, arch, mode, sp, retorno, passo):
    mu = Uc(arch, mode)
    for base in (0x10000,0x20000,0x30000,0x40000,0x50000):
        mu.mem_map(base,4096)
    rotinas = list(trechos(idx, alvo))
    for i, codigo in enumerate(rotinas):
        mu.mem_write(0x10000+i*512,codigo)

    def executar(i, *args):
        mu.mem_write(0x20000, b''.join(pack('<Q',p).ljust(passo,b'\0') for p in reversed(args)))
        mu.reg_write(sp,0x20000)
        inicio = 0x10000+i*512
        mu.emu_start(inicio,inicio+len(rotinas[i]),count=500)
        assert mu.reg_read(sp) == 0x20000+len(args)*passo
        return mu.reg_read(retorno)

    rng = Random(93)
    lo, hi = -(2**31), 2**31-1
    for t in range(2048):
        x = [lo]*32 if t==0 else [hi]*32 if t==1 else [rng.randint(lo,hi) for _ in range(32)]
        q = [hi]*32 if t==0 else [lo]*32 if t==1 else x if t==2 else [rng.randint(lo,hi) for _ in range(32)]
        a, b, c = 0x31000-256-8*(t%2), 0x41000-128-8*(t//2%2), 0x51000-128-8*(t//4%2)
        mu.mem_write(a,pack('<32q',*q))
        mu.mem_write(c,pack('<32i',*x))
        assert executar(0,a) == 1
        mu.mem_write(b-8,b'X'*136)
        executar(1,a,b)
        assert mu.mem_read(b-8,136) == b'X'*8+pack('<32i',*q)
        assert executar(2,b,c) == sum(abs(u-v) for u,v in zip(x,q))
        mu.mem_write(a+8*(t%32),pack('<q',(lo-1,hi+1,-2**63,2**63-1)[t//32%4]))
        assert executar(0,a) == 0
    print(alvo, '2048 distâncias e compactações, 4096 validações')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Execute sem -O para manter as verificações')
    testar(0, 'x64', UC_ARCH_X86, UC_MODE_64, UC_X86_REG_RSP, UC_X86_REG_RAX, 8)
    testar(1, 'arm64', UC_ARCH_ARM64, UC_MODE_ARM, UC_ARM64_REG_SP, UC_ARM64_REG_X0, 16)
