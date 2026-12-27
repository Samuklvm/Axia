.intel_syntax noprefix
.text
# Cada trecho recebe operandos da pilha interna. O fim e a proxima instrucao do Core.
compacta:
pop rdx
pop rcx
pxor xmm3,xmm3
mov eax,8
volta_compacta:
movdqu xmm0,[rcx]
movdqu xmm1,[rcx+16]
shufps xmm0,xmm1,0x88
movdqu [rdx],xmm0
movdqa xmm2,xmm0
pslld xmm2,1
pxor xmm2,xmm0
por xmm3,xmm2
add rcx,32
add rdx,16
dec eax
jnz volta_compacta
psrld xmm3,27
pxor xmm0,xmm0
pcmpeqd xmm0,xmm3
movmskps eax,xmm0
xor eax,15
fim:
