# rotasegura-dados

Trechos de rodovia onde pode haver radar móvel (portátil), num arquivo pequeno para um avisador de radares caseiro com ESP32.

- `dados/moveis.bin`: o arquivo que o aparelho baixa (formato descrito em `gerador/gerar.py`)
- `gerador/`: baixa as listas oficiais, converte rodovia + km em posição e gera o arquivo
- Uma vez por semana, o GitHub Actions gera tudo de novo. Se uma fonte falhar ou vier incompleta, o arquivo anterior fica.

Para gerar no computador: `python gerador/gerar.py` com a variável `SAIDA=.` (Python 3.10 ou mais novo, sem dependências).

**Não é fonte oficial.** Os trechos dizem onde a fiscalização pode acontecer, não onde há radar agora. Posições são calculadas pelo km e podem estar erradas. A sinalização da via sempre prevalece.

## Fontes

DER-SP (localização de radares), Artesp (marcos quilométricos, CC BY), Cetesb (malha rodoviária estadual), PRF, DNIT e SIE-SC por meio do [Pardal](https://github.com/Murkiriel/pardal) (ODbL 1.0) e © colaboradores do [OpenStreetMap](https://www.openstreetmap.org/copyright) (ODbL 1.0).

`dados/moveis.bin` é distribuído sob a [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
