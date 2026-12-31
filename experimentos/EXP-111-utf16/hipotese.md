# EXP-111 · Reserva de caminhos UTF-16 no Windows

Ao converter um caminho válido de UTF-8 para UTF-16, a Axia pode pedir à arena exatamente dois bytes por unidade UTF-16, incluindo o NUL final. A versão anterior calculava a reserva a partir do número de bytes UTF-8. A hipótese é que o novo pedido preserve o caminho e reduza o espaço ocupado pelos nomes multibyte, sem aumentar o espaço ocupado pelos nomes ASCII.

Estes critérios foram escritos depois do ensaio exploratório em Windows x64 e antes da replicação nativa em Windows ARM64.

* Comparar os bytes pedidos e os efetivamente reservados em cada uma das 60 conversões. Para um nome sem NUL interno, a referência nova é `len(nome.encode("utf-16-le")) + 2`. A anterior é `2 * (len(nome.encode("utf-8")) + 1)`. Arredondar cada pedido para cima ao múltiplo de oito, antes de somar.
* Confirmar o total previsto de 5.536 bytes reservados nos seis grupos, ante 10.208 na referência. Exigir igualdade no grupo ASCII. No grupo de 24 ideogramas, verificar separadamente a redução de mais de 50%. A composição dos grupos é sintética.
* Conferir a criação, a consulta, a gravação e a leitura dos caminhos, inclusive um nome com espaço e um com caracteres suplementares. Rejeitar as quatro sequências UTF-8 inválidas com código 74 em Windows. No Linux, conferir a mesma funcionalidade com caminhos nativos em bytes, sem contabilizar uma conversão para UTF-16.

O [verificador](src/verificar.py) testa o executável fornecido e mede o módulo Windows numa cópia temporária. A medição envolve só a chamada a `__alocar` de `__utf16` e registra o avanço da arena antes de emitir a linha do relatório. A verificação padrão exige que o módulo instrumentado tenha partido da mesma fonte embutida no compilador.

```powershell
python -B experimentos/EXP-111-utf16/src/verificar.py axia/bin/windows-x64/axia.exe
```

No executor ARM64, use `axia/bin/windows-arm64/axia.exe`. Para conferir a referência anterior numa árvore que ainda contenha o módulo anterior, acrescente `--anterior`.
