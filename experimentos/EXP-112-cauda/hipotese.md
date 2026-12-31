# EXP-112 · Recursão terminal direta

Uma chamada já tipada que ocupa todo o retorno da própria função pode reutilizar o quadro da chamada anterior. A previsão é manter uma única ativação durante 200.003 rotações com variáveis locais. O custo de cada passo ainda inclui os cálculos dos argumentos. A hipótese não se aplica à recursão mútua, a chamadas com uma operação pendente ou a expressões entre parênteses externos.

Os critérios foram consolidados depois do piloto Windows x64. Exigir a mesma saída nos quatro alvos, inversão correta de até 480 parâmetros e rejeição de quadros acima do limite. Inspecionar as transferências dos argumentos e os saltos nas imagens nativas. Manter sete controles fora da otimização. Oito programas inválidos precisam continuar rejeitados.

Execute a partir da raiz com a semente desta versão.

```sh
python -B experimentos/EXP-112-cauda/src/verificar.py CAMINHO_AXIA
```
