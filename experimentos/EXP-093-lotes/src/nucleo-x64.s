.intel_syntax noprefix
.text
# Cada trecho recebe operandos da pilha interna. O fim e a proxima instrucao do Core.
valida:
pop rcx
mov edx,8
volta_valida:
.irp off,0,8,16,24
movsxd rax,dword ptr [rcx+\off]
cmp rax,[rcx+\off]
jne invalido
.endr
add rcx,32
dec edx
jnz volta_valida
mov eax,1
jmp fim_valida
invalido:
xor eax,eax
fim_valida:

# A origem ja foi validada. Reunir os 32 bits baixos de quatro i64 por vez.
compacta:
pop rdx
pop rcx
mov eax,8
volta_compacta:
movdqu xmm0,[rcx]
movdqu xmm1,[rcx+16]
shufps xmm0,xmm1,0x88
movdqu [rdx],xmm0
add rcx,32
add rdx,16
dec eax
jnz volta_compacta
fim_compacta:

# Magnitudes sem sinal. Estender antes da soma, inclusive em 0xffffffff.
distancia:
pop rdx
pop rcx
pxor xmm4,xmm4
pxor xmm5,xmm5
mov eax,2
volta_distancia:
.rept 4
movdqu xmm0,[rdx]
movdqu xmm1,[rcx]
movdqa xmm3,xmm1
pcmpgtd xmm3,xmm0
psubd xmm0,xmm1
pxor xmm0,xmm3
psubd xmm0,xmm3
movdqa xmm2,xmm0
punpckldq xmm0,xmm4
punpckhdq xmm2,xmm4
paddq xmm0,xmm2
paddq xmm5,xmm0
add rdx,16
add rcx,16
.endr
fim_bloco:
dec eax
jnz volta_distancia
movdqa xmm0,xmm5
psrldq xmm0,8
paddq xmm0,xmm5
movq rax,xmm0
fim_distancia:
