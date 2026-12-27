.text
ldr x2,[sp],16
ldr x1,[sp],16
ldr x0,[sp],16
ldr x3,[x2]
ldr x2,[x2,16]
add x3,x2,x3,lsl 3
sub x4,x0,1
mul x4,x4,x1
add x4,x4,x4
cmp x2,x3
b.hs pronto
proximo:
ldp x5,x6,[x2]
ldp x7,x8,[x2,16]
cmp x7,x0
b.hi geral
cmp x5,x7
b.hi geral
cmp x6,x1
b.hs geral
add x6,x6,1
cmp x6,x8
b.ne geral
ldr x9,[x2,32]
cbz x9,salta
subs x9,x7,x5
b.eq salta
sub x4,x4,x9
add x4,x4,1
cmp x7,x0
cinc x4,x4,lo
salta:
add x2,x2,40
cmp x2,x3
b.lo proximo
pronto:
lsr x0,x4,63
b fim
geral:
mov x0,-1
fim:
