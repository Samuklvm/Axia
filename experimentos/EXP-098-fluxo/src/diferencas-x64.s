.intel_syntax noprefix
.text
# RAX = inicio, RCX = fim exclusivo, RDX = distancia do vizinho em bytes.
pop rdx
pop rcx
pop rax
mov r8,rcx
sub r8,rdx
lea r9,[rax+64]
cmp rcx,r9
jb pares
bloco:
sub rcx,64
sub r8,64
# A ordem decrescente preserva o vizinho mesmo com passo de 8 bytes.
.irp off,48,32,16,0
    movdqu xmm0,[rcx+\off]
    movdqu xmm1,[r8+\off]
    psubq xmm0,xmm1
    movdqu [rcx+\off],xmm0
.endr
cmp rcx,r9
jae bloco
pares:
add rax,8
cmp rcx,rax
jbe resto
par:
sub rcx,16
sub r8,16
movdqu xmm0,[rcx]
movdqu xmm1,[r8]
psubq xmm0,xmm1
movdqu [rcx],xmm0
cmp rcx,rax
ja par
resto:
jb fim
mov r9,[r8-8]
sub [rcx-8],r9
fim:
