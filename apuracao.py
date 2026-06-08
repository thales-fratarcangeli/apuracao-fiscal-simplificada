"""Apuração fiscal simplificada (ICMS e ISS) a partir de notas fiscais.

Carrega notas fiscais de um CSV para um banco SQLite e usa consultas SQL
agregadas para apurar, por competência (mês/ano):

  - ICMS a recolher = débitos (ICMS nas saídas de mercadoria)
                      − créditos (ICMS nas entradas de mercadoria)
  - ISS devido      = soma do ISS destacado nas notas de serviço prestado

A apuração de ICMS pelo confronto entre débitos e créditos é o princípio da
não cumulatividade — a mesma lógica usada (de forma muito mais complexa) nos
sistemas reais de apuração.

Uso:
    python apuracao.py exemplos/notas_fiscais.csv --competencia 2026-05
"""
from __future__ import annotations

import argparse
import csv
import sqlite3
import sys
from pathlib import Path

CAMINHO_SCHEMA = Path(__file__).resolve().parent / "schema.sql"


def criar_banco(conexao: sqlite3.Connection) -> None:
    conexao.executescript(CAMINHO_SCHEMA.read_text(encoding="utf-8"))


def importar_notas(conexao: sqlite3.Connection, caminho_csv: str) -> int:
    """Importa as notas do CSV para a tabela `notas_fiscais`. Retorna a quantidade importada."""
    with open(caminho_csv, newline="", encoding="utf-8") as arquivo:
        leitor = csv.DictReader(arquivo, delimiter=";")
        linhas = [
            (
                linha["numero"],
                linha["data_emissao"],
                linha["tipo"],
                linha["natureza"],
                linha["cfop"],
                linha["descricao"],
                float(linha["valor_total"]),
                float(linha["aliquota"]),
                float(linha["valor_imposto"]),
            )
            for linha in leitor
        ]

    conexao.executemany(
        """
        INSERT INTO notas_fiscais
            (numero, data_emissao, tipo, natureza, cfop, descricao, valor_total, aliquota, valor_imposto)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        linhas,
    )
    conexao.commit()
    return len(linhas)


def apurar_icms(conexao: sqlite3.Connection, competencia: str) -> dict[str, float]:
    """Apura o ICMS do período (formato de competência: 'AAAA-MM').

    Retorna um dicionário com débitos, créditos e saldo a recolher
    (quando o saldo é negativo, há crédito a transportar para o próximo período).
    """
    linha = conexao.execute(
        """
        SELECT
            COALESCE(SUM(CASE WHEN tipo = 'saida'   THEN valor_imposto END), 0) AS debitos,
            COALESCE(SUM(CASE WHEN tipo = 'entrada' THEN valor_imposto END), 0) AS creditos
        FROM notas_fiscais
        WHERE natureza = 'mercadoria'
          AND substr(data_emissao, 1, 7) = ?
        """,
        (competencia,),
    ).fetchone()

    debitos, creditos = linha
    return {
        "debitos": debitos,
        "creditos": creditos,
        "saldo_a_recolher": debitos - creditos,
    }


def apurar_iss(conexao: sqlite3.Connection, competencia: str) -> dict[str, float]:
    """Apura o ISS devido sobre os serviços prestados (saídas) no período."""
    linha = conexao.execute(
        """
        SELECT
            COALESCE(SUM(valor_total), 0)   AS base_de_calculo,
            COALESCE(SUM(valor_imposto), 0) AS iss_devido
        FROM notas_fiscais
        WHERE natureza = 'servico'
          AND tipo = 'saida'
          AND substr(data_emissao, 1, 7) = ?
        """,
        (competencia,),
    ).fetchone()

    base_de_calculo, iss_devido = linha
    return {"base_de_calculo": base_de_calculo, "iss_devido": iss_devido}


def listar_notas_do_periodo(conexao: sqlite3.Connection, competencia: str) -> list[sqlite3.Row]:
    conexao.row_factory = sqlite3.Row
    return conexao.execute(
        """
        SELECT numero, data_emissao, tipo, natureza, cfop, descricao, valor_total, valor_imposto
        FROM notas_fiscais
        WHERE substr(data_emissao, 1, 7) = ?
        ORDER BY data_emissao
        """,
        (competencia,),
    ).fetchall()


def gerar_relatorio(conexao: sqlite3.Connection, competencia: str) -> str:
    icms = apurar_icms(conexao, competencia)
    iss = apurar_iss(conexao, competencia)
    notas = listar_notas_do_periodo(conexao, competencia)

    linhas = [f"=== Apuração fiscal — competência {competencia} ===", ""]

    linhas.append(f"Notas no período: {len(notas)}")
    for nota in notas:
        sinal = "+" if nota["tipo"] == "saida" else "-"
        linhas.append(
            f"  [{nota['cfop']}] {nota['data_emissao']} | {nota['tipo']:7s} | {nota['natureza']:10s} "
            f"| R$ {nota['valor_total']:>10.2f} | imposto {sinal}R$ {nota['valor_imposto']:>9.2f} | {nota['descricao']}"
        )

    linhas.append("")
    linhas.append("--- ICMS (mercadorias) ---")
    linhas.append(f"  Débitos  (saídas):  R$ {icms['debitos']:>10.2f}")
    linhas.append(f"  Créditos (entradas): R$ {icms['creditos']:>10.2f}")
    if icms["saldo_a_recolher"] >= 0:
        linhas.append(f"  Saldo a recolher:   R$ {icms['saldo_a_recolher']:>10.2f}")
    else:
        linhas.append(
            f"  Saldo credor a transportar: R$ {abs(icms['saldo_a_recolher']):>10.2f} (sem ICMS a recolher no período)"
        )

    linhas.append("")
    linhas.append("--- ISS (serviços) ---")
    linhas.append(f"  Base de cálculo:    R$ {iss['base_de_calculo']:>10.2f}")
    linhas.append(f"  ISS devido:         R$ {iss['iss_devido']:>10.2f}")

    return "\n".join(linhas)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv_notas", help="CSV com as notas fiscais do período")
    parser.add_argument("--competencia", required=True, help="competência no formato AAAA-MM, ex.: 2026-05")
    parser.add_argument(
        "--banco",
        default=":memory:",
        help="caminho do banco SQLite a ser criado (padrão: banco temporário em memória)",
    )
    args = parser.parse_args()

    conexao = sqlite3.connect(args.banco)
    try:
        criar_banco(conexao)
        quantidade = importar_notas(conexao, args.csv_notas)
        print(f"{quantidade} nota(s) importada(s) de {args.csv_notas}\n")
        print(gerar_relatorio(conexao, args.competencia))
    finally:
        conexao.close()


if __name__ == "__main__":
    main()
