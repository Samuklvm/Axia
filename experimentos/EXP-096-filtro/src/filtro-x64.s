.intel_syntax noprefix
.text
# Pilha Axia (consulta i32, filtro, k, ids, dist). SSE2.
# RDI = consulta, RSI = mapa de IDs, R13 = codigos, RBX = passo.
# R10 = ID, R11 = n, R12 = corte, R14 = dados, R15 = exclusoes.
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
pop r9
pop rax
pop rdi
push rbx
push r12
push r13
push r14
push r15
mov rsi,[rax]
mov rbx,[rax+8]
movdqu xmm2,[rax+32]
movdqu xmm3,[rax+48]
lea r13,[rax+64]
mov r11,[rsi]
mov r14,[rsi+16]
xor r10d,r10d
xor r15d,r15d
mov r12,137438953441
proximo:
movdqu xmm0,[r13]
movdqu xmm1,[r13+16]
psadbw xmm0,xmm2
psadbw xmm1,xmm3
paddq xmm0,xmm1
pshufd xmm1,xmm0,0x4e
paddq xmm0,xmm1
movd eax,xmm0
# Limite inferior assinado (soma - 32) * passo + 32.
sub rax,32
imul rax,rbx
add rax,32
cmp rax,r12
jge podar
calcular:
mov eax,[rsi+r10*4+24]
shl rax,7
add rax,r14
pxor xmm5,xmm5
parte 0
parte 16
parte 32
parte 48
parte 64
parte 80
parte 96
parte 112
somar
movd eax,xmm0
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
jmp avancar
podar:
inc r15
avancar:
add r13,32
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
