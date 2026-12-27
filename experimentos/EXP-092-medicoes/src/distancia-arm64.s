.text
// A consulta em i64 cabe em i32. SABD deixa um modulo u32 por coordenada.
ldr x1,[sp],16
ldr x0,[sp],16
mov x2,4
movi v5.2d,#0
prox:
.rept 2
ldr q0,[x1],16
ldp q3,q4,[x0],32
uzp1 v1.4s,v3.4s,v4.4s
sabd v2.4s,v0.4s,v1.4s
uadalp v5.2d,v2.4s
.endr
subs x2,x2,1
b.ne prox
addp d0,v5.2d
fmov x0,d0
