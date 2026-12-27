.intel_syntax noprefix
.text
pop r8
pop rdx
pop rcx
mov r9,[r8]
mov r8,[r8+16]
lea r9,[r8+r9*8]
lea rax,[rcx-1]
imul rax,rdx
add rax,rax
cmp r8,r9
jae pronto
proximo:
mov r10,[r8+16]
mov r11,[r8+8]
cmp r10,rcx
ja geral
cmp [r8],r10
ja geral
cmp r11,rdx
jae geral
inc r11
cmp [r8+24],r11
jne geral
cmp qword ptr [r8+32],0
je salta
mov r11,r10
sub r11,[r8]
je salta
sub rax,r11
cmp r10,rcx
adc rax,1
salta:
add r8,40
cmp r8,r9
jb proximo
pronto:
shr rax,63
jmp fim
geral:
mov rax,-1
fim:
