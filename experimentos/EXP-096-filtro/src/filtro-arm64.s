.text
// Pilha Axia (consulta i32, filtro, k, ids, dist). Advanced SIMD.
// X6 = indice, X7 = codigos, X11 = passo, X13 = exclusoes.
.macro parte offset
    ldp q0,q1,[x1,#\offset]
    ldp q2,q3,[x15,#\offset]
    saba v4.4s,v0.4s,v2.4s
    saba v5.4s,v1.4s,v3.4s
.endm
.macro somar
    add v0.4s,v4.4s,v5.4s
    addv s0,v0.4s
    fmov w0,s0
.endm
inicio:
ldr x2,[sp],16
ldr x3,[sp],16
ldr x4,[sp],16
ldr x7,[sp],16
ldr x1,[sp],16
ldp x6,x11,[x7]
ldp q6,q7,[x7,32]
add x7,x7,64
ldr x9,[x6]
ldr x12,[x6,16]
add x6,x6,24
mov x8,0
mov x13,0
mov x10,32
lsl x10,x10,32
sub x10,x10,31
proximo:
ldp q0,q1,[x7],32
uabd v0.16b,v0.16b,v6.16b
uabd v1.16b,v1.16b,v7.16b
uaddlp v0.8h,v0.16b
uadalp v0.8h,v1.16b
uaddlv s0,v0.8h
fmov w0,s0
sub x0,x0,32
mul x0,x0,x11
add x0,x0,32
cmp x0,x10
b.ge podar
calcular:
ldr w14,[x6,x8,lsl 2]
add x15,x12,x14,lsl 7
movi v4.2d,0
movi v5.2d,0
parte 0
parte 32
parte 64
parte 96
somar
classificar:
cmp x0,x10
b.hs avancar
sub x5,x4,1
cmp x8,x4
csel x5,x8,x5,lo
inserir:
cbz x5,escrever
sub x14,x5,1
ldr x15,[x2,x14,lsl 3]
cmp x0,x15
b.hs escrever
ldr x16,[x3,x14,lsl 3]
str x15,[x2,x5,lsl 3]
str x16,[x3,x5,lsl 3]
mov x5,x14
b inserir
escrever:
str x0,[x2,x5,lsl 3]
str x8,[x3,x5,lsl 3]
sub x5,x4,1
cmp x8,x5
b.lo avancar
ldr x10,[x2,x5,lsl 3]
b avancar
podar:
add x13,x13,1
avancar:
add x8,x8,1
cmp x8,x9
b.lo proximo
mov x0,x13
fim:
