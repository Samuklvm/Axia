.text
// Cada trecho recebe operandos da pilha interna.
compacta:
ldr x1,[sp],16
ldr x0,[sp],16
movi v3.2d,0
mov x2,8
volta_compacta:
ldp q0,q1,[x0],32
uzp1 v2.4s,v0.4s,v1.4s
str q2,[x1],16
shl v0.4s,v2.4s,1
eor v0.16b,v0.16b,v2.16b
orr v3.16b,v3.16b,v0.16b
subs x2,x2,1
b.ne volta_compacta
ushr v3.4s,v3.4s,27
umaxv s3,v3.4s
fmov w0,s3
fim:
