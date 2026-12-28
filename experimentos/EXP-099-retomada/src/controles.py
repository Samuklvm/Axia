"""Casos sintéticos do verificador. Tempos e decisões aqui não são medições."""
from retomada import simular, exigir


def controles():
    # Estado esperado até o primeiro lote de volta, com blocos ativos na origem.
    base = []
    for i in range(1,16):
        fase = 2 if 7<=i<=14 else 1
        antes = int(i<=8)
        modo = int(i<8)
        recuos = 61 if i in (7,8) else 0
        estado = [modo,recuos,int(i==7),int(i==15),int(i==15),0,0,int(i>=8),0,0,0,704,
                  -1 if recuos else int(i==15),int(i>=2),min(2,i) if i<=6 else 0,
                  int(i<=8 or i==15),-2 if i<=8 else 2016 if i==15 else 0]
        base.append([i,fase,antes,*estado,int(i==15),0,0,0,0,0,100,100,100])
    casos = [
        # Resultado curto, completo, aceitação curta e promoção final.
        ((40,30,3),(0,0,0),1,1),
        ((40,31,4),(100,90,3),0,1),
        ((40,10,2),(100,91,4),0,0),
        ((0,0,0),(0,0,0),0,0),
        ((0,0,0),(100,20,4),0,1),
    ]
    for curto,completo,aceito,modo in casos:
        row = [16,1,0,modo,0,0,0,0,0 if modo else 6,1-aceito,1+modo,
               *completo,704,1,0,0,1,2016,0,1,aceito,*curto,100,100,100]
        simular('retorno',1,[*base,row])
        for col in (3,9,10,21,22):
            errado = row.copy()
            errado[col] += 1
            try:
                simular('retorno',1,[*base,errado])
            except ValueError:
                continue
            exigir(False,'Adulteração aceita')
    print('5 decisões de controle e 25 adulterações conferidas')


if __name__=='__main__':
    controles()
