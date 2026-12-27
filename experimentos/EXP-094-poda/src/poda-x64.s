.intel_syntax noprefix
.text
# Pilha Axia (q, indice, k, plano, ids, dist). Retorno = cortes.
# R10 = ID, R11 = n, R12 = corte, R13 = proximo grupo inedito.
# R14 = vetores compactos, R15 = contagem. Preservar os registradores do Core.
.macro parte offset
    movdqu xmm0,[rdi+\offset]
    movdqu xmm1,[rax+\offset]
    psubd xmm0,xmm1
    movdqa xmm1,xmm0
    psrad xmm1,31
    pxor xmm0,xmm1
    psubd xmm0,xmm1
    paddd xmm5,xmm0
.endm
.macro somar
    pshufd xmm0,xmm5,0x4e
    paddd xmm0,xmm5
    pshufd xmm1,xmm0,0xb1
    paddd xmm0,xmm1
.endm
inicio:
pop rdx
pop r8
pop rax
pop r9
pop rsi
pop rdi
push rbx
push r12
push r13
push r14
push r15
mov r11,[rsi]
mov r14,[rsi+16]
xor ebx,ebx
xor r10d,r10d
xor r13d,r13d
xor r15d,r15d
mov r12,137438953441
cmp [rsi+8],r11
je sem_mapa
test eax,eax
jnz mapa
lea rbx,[rsi+r11*8+24]
mapa:
add rsi,24
jmp proximo
sem_mapa:
xor esi,esi
proximo:
mov ecx,r10d
test rsi,rsi
jz calcular
mov ecx,[rsi+r10*4]
test rbx,rbx
jz calcular
cmp rcx,r13
jb recuperar
inc r13
calcular:
mov rax,rcx
shl rax,7
add rax,r14
pxor xmm5,xmm5
parte 0
parte 16
parte 32
parte 48
somar
# 32 magnitudes cabem em u32, com entradas de 27 bits com sinal. O empate perde pelo ID.
movq xmm1,rax
movd eax,xmm0
cmp rax,r12
jae podar
movq rax,xmm1
parte 64
parte 80
parte 96
parte 112
somar
movd eax,xmm0
jmp guardar
podar:
inc r15
guardar:
test rbx,rbx
jz classificar
mov [rbx+rcx*8],rax
jmp classificar
recuperar:
mov rax,[rbx+rcx*8]
classificar:
cmp rax,r12
jae avancar
mov rcx,r10
cmp rcx,r9
jb inserir
lea rcx,[r9-1]
inserir:
test rcx,rcx
jz escrever
cmp rax,[rdx+rcx*8-8]
jae escrever
movq xmm0,[rdx+rcx*8-8]
movq xmm1,[r8+rcx*8-8]
movq [rdx+rcx*8],xmm0
movq [r8+rcx*8],xmm1
dec rcx
jmp inserir
escrever:
mov [rdx+rcx*8],rax
mov [r8+rcx*8],r10
lea rcx,[r10+1]
cmp rcx,r9
jb avancar
mov r12,[rdx+r9*8-8]
avancar:
inc r10
cmp r10,r11
jb proximo
mov rax,r15
pop r15
pop r14
pop r13
pop r12
pop rbx
fim:
