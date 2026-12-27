.text
// Pilha Axia (q, indice, k, plano, ids, dist). Retorno = cortes.
// X8 = ID, X9 = n, X10 = corte, X11 = proximo grupo inedito.
// X12 = vetores compactos, X13 = contagem. X6 = mapa, X7 = cache.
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
ldr x0,[sp],16
ldr x4,[sp],16
ldr x6,[sp],16
ldr x1,[sp],16
ldp x9,x5,[x6]
ldr x12,[x6,16]
mov x7,0
mov x8,0
mov x11,0
mov x13,0
mov x10,32
lsl x10,x10,32
sub x10,x10,31
cmp x5,x9
b.eq sem_mapa
add x6,x6,24
cbnz x0,proximo
add x7,x6,x9,lsl 3
b proximo
sem_mapa:
mov x6,0
proximo:
mov x14,x8
cbz x6,calcular
ldr w14,[x6,x8,lsl 2]
cbz x7,calcular
cmp x14,x11
b.lo recuperar
add x11,x11,1
calcular:
add x15,x12,x14,lsl 7
movi v4.2d,0
movi v5.2d,0
parte 0
parte 32
somar
cmp x0,x10
b.hs podar
parte 64
parte 96
somar
b guardar
podar:
add x13,x13,1
guardar:
cbz x7,classificar
str x0,[x7,x14,lsl 3]
b classificar
recuperar:
ldr x0,[x7,x14,lsl 3]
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
avancar:
add x8,x8,1
cmp x8,x9
b.lo proximo
mov x0,x13
fim:
