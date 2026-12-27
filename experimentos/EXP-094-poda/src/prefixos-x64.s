.intel_syntax noprefix
.text
# Trecho de emitir_prefixos depois de retirar os argumentos da pilha.
# RAX = inicio, RCX = fim exclusivo, RDX = passo em bytes.
cmp rdx,8
jne espacado
mov r8,[rax-8]
lea r9,[rcx-24]
cmp rax,r9
jae resto
bloco:
.irp off,0,8,16,24
    add r8,[rax+\off]
    mov [rax+\off],r8
.endr
add rax,32
cmp rax,r9
jb bloco
resto:
cmp rax,rcx
jae fim
unidade:
add r8,[rax]
mov [rax],r8
add rax,8
cmp rax,rcx
jb unidade
jmp fim
espacado:
# O caminho de passo maior conserva as mesmas duas pistas da 0.11.
mov r8,rax
sub r8,rdx
par:
movdqu xmm0,[rax]
movdqu xmm1,[r8]
paddq xmm0,xmm1
movdqu [rax],xmm0
add rax,16
add r8,16
lea r9,[rax+8]
cmp r9,rcx
jb par
cmp rax,rcx
je fim
mov r9,[r8]
add [rax],r9
fim:
