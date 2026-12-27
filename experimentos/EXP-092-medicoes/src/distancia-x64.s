.intel_syntax noprefix
.text
# q: 32 i64 validados como i32. x: 32 i32. Tratar os modulos como u32.
pop rdx
pop rcx
mov eax,4
pxor xmm4,xmm4
pxor xmm5,xmm5
prox:
.rept 2
movdqu xmm0,[rdx]
movdqu xmm1,[rcx]
movdqu xmm2,[rcx+16]
shufps xmm1,xmm2,0x88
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
add rcx,32
.endr
dec eax
jnz prox
movdqa xmm0,xmm5
psrldq xmm0,8
paddq xmm0,xmm5
movq rax,xmm0
