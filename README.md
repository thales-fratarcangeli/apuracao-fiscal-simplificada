# Apuração Fiscal Simplificada (ICMS e ISS)

[![Testes](https://github.com/thales-fratarcangeli/apuracao-fiscal-simplificada/actions/workflows/testes.yml/badge.svg)](https://github.com/thales-fratarcangeli/apuracao-fiscal-simplificada/actions/workflows/testes.yml) ![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)

Ferramenta de linha de comando que importa notas fiscais de um CSV para um
banco SQLite e usa **consultas SQL agregadas** para apurar, por competência
(mês/ano), o ICMS a recolher (pelo confronto entre débitos e créditos) e o
ISS devido sobre serviços prestados.

O objetivo do projeto é mostrar, de forma direta, como uma rotina fiscal real
— a apuração mensal de impostos a partir do livro de notas — pode ser
modelada com um banco relacional e consultas SQL bem escritas, em vez de
fórmulas espalhadas em planilhas.

## Conceito por trás da apuração

- **ICMS**: segue o princípio da não cumulatividade. O imposto destacado nas
  notas de **saída** (vendas de mercadoria) gera **débito**, e o imposto
  destacado nas notas de **entrada** (compras) gera **crédito**. O valor a
  recolher no período é `débitos − créditos` (se negativo, gera saldo credor a
  ser usado no período seguinte).
- **ISS**: incide sobre o valor dos **serviços prestados** (notas de saída com
  natureza "serviço"). Não há sistemática de créditos — o devido é a soma do
  imposto destacado nessas notas.

Essas regras estão implementadas como consultas SQL parametrizadas em
[`apuracao.py`](apuracao.py), usando `CASE WHEN` para separar débitos de
créditos e `substr(data_emissao, 1, 7)` para filtrar por competência.

## Estrutura do projeto

```
apuracao-fiscal-simplificada/
├── apuracao.py             # CLI: importa o CSV e gera o relatório de apuração
├── schema.sql              # esquema da tabela notas_fiscais (SQLite)
├── exemplos/
│   └── notas_fiscais.csv   # massa de dados de exemplo (8 notas, maio/2026)
└── tests/
    └── test_apuracao.py    # testes das consultas de apuração
```

## Como rodar

Requer apenas Python 3.10+ (usa `sqlite3` da biblioteca padrão).

```bash
python apuracao.py exemplos/notas_fiscais.csv --competencia 2026-05
```

Por padrão, o banco é criado em memória (os dados não persistem entre
execuções). Para gerar um arquivo `.db` que pode ser aberto no DBeaver e
explorado com outras consultas:

```bash
python apuracao.py exemplos/notas_fiscais.csv --competencia 2026-05 --banco apuracao_maio.db
```

### Exemplo de saída

```
8 nota(s) importada(s) de exemplos/notas_fiscais.csv

=== Apuração fiscal — competência 2026-05 ===

Notas no período: 8
  [5102] 2026-05-03 | saida   | mercadoria | R$    4200.00 | imposto +R$    756.00 | Venda de mercadoria - cliente ABC
  ...

--- ICMS (mercadorias) ---
  Débitos  (saídas):  R$    1760.40
  Créditos (entradas): R$     729.00
  Saldo a recolher:   R$    1031.40

--- ISS (serviços) ---
  Base de cálculo:    R$    4800.00
  ISS devido:         R$     240.00
```

## Testes

```bash
pip install pytest
pytest tests/
```

Os testes validam que: a importação carrega todas as linhas do CSV; a apuração
de ICMS soma corretamente débitos e créditos e calcula o saldo; notas de
serviço não entram na apuração de ICMS (e vice-versa); e a filtragem por
competência funciona (período sem notas retorna zerado).

## Possíveis evoluções

- Suporte a múltiplas alíquotas e situações tributárias (substituição
  tributária, isenções, diferencial de alíquota).
- Exportação do relatório de apuração em PDF para anexar à guia de recolhimento.
- Importação direta de XML de NF-e, em vez de CSV pré-processado.

## Stack

`Python` · `SQLite` (`sqlite3`, biblioteca padrão) · `SQL` · `pytest`

## Aviso

Projeto com finalidade educacional/demonstrativa. As regras fiscais reais têm
muito mais nuances (substituição tributária, benefícios fiscais por estado,
regimes especiais etc.) e não devem ser substituídas por esta ferramenta sem
a orientação de um contador.
