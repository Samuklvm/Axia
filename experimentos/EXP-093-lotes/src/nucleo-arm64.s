.text
// Cada trecho recebe operandos da pilha interna.
valida:
ldr x1,[sp],16
mov x2,8
volta_valida:
ldp x3,x4,[x1],16
ldp x5,x6,[x1],16
.irp r,3,4,5,6
cmp x\r,w\r,sxtw
b.ne invalido
.endr
subs x2,x2,1
b.ne volta_valida
mov x0,1
b fim_valida
invalido:
mov x0,0
fim_valida:

// Origem validada. UZP1 recolhe as metades baixas.
compacta:
ldr x1,[sp],16
ldr x0,[sp],16
mov x2,8
volta_compacta:
ldp q0,q1,[x0],32
uzp1 v2.4s,v0.4s,v1.4s
str q2,[x1],16
subs x2,x2,1
b.ne volta_compacta
fim_compacta:

// SABD calcula as magnitudes. UADALP alarga sem sinal antes de acumular.
distancia:
ldr x1,[sp],16
ldr x0,[sp],16
movi v5.2d,#0
mov x2,2
volta_distancia:
.rept 4
ldr q0,[x1],16
ldr q1,[x0],16
sabd v2.4s,v0.4s,v1.4s
uadalp v5.2d,v2.4s
.endr
fim_bloco:
subs x2,x2,1
b.ne volta_distancia
addp d0,v5.2d
fmov x0,d0
fim_distancia:
