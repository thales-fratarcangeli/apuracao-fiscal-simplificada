import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from apuracao import apurar_icms, apurar_iss, criar_banco, importar_notas

CSV_EXEMPLO = Path(__file__).resolve().parent.parent / "exemplos" / "notas_fiscais.csv"


@pytest.fixture()
def banco() -> sqlite3.Connection:
    conexao = sqlite3.connect(":memory:")
    criar_banco(conexao)
    yield conexao
    conexao.close()


def test_importa_todas_as_notas_do_csv(banco: sqlite3.Connection):
    quantidade = importar_notas(banco, str(CSV_EXEMPLO))

    total_no_banco = banco.execute("SELECT COUNT(*) FROM notas_fiscais").fetchone()[0]
    assert quantidade == 8
    assert total_no_banco == 8


def test_apuracao_icms_calcula_debitos_e_creditos_do_periodo(banco: sqlite3.Connection):
    importar_notas(banco, str(CSV_EXEMPLO))

    resultado = apurar_icms(banco, competencia="2026-05")

    # Débitos: somatório do ICMS das saídas de mercadoria (notas 1001, 1002, 1005, 1008)
    assert resultado["debitos"] == pytest.approx(756.00 + 333.00 + 176.40 + 495.00)
    # Créditos: somatório do ICMS das entradas de mercadoria (notas 1003, 1006)
    assert resultado["creditos"] == pytest.approx(468.00 + 261.00)
    assert resultado["saldo_a_recolher"] == pytest.approx(resultado["debitos"] - resultado["creditos"])


def test_apuracao_icms_nao_mistura_notas_de_servico(banco: sqlite3.Connection):
    importar_notas(banco, str(CSV_EXEMPLO))

    resultado = apurar_icms(banco, competencia="2026-05")

    # As notas de serviço (1004 e 1007) não devem entrar na apuração de ICMS
    soma_notas_servico = 150.00 + 90.00
    assert resultado["debitos"] != pytest.approx(
        756.00 + 333.00 + 176.40 + 495.00 + soma_notas_servico
    )


def test_apuracao_iss_soma_apenas_servicos_prestados(banco: sqlite3.Connection):
    importar_notas(banco, str(CSV_EXEMPLO))

    resultado = apurar_iss(banco, competencia="2026-05")

    assert resultado["base_de_calculo"] == pytest.approx(3000.00 + 1800.00)
    assert resultado["iss_devido"] == pytest.approx(150.00 + 90.00)


def test_apuracao_filtra_pela_competencia_informada(banco: sqlite3.Connection):
    importar_notas(banco, str(CSV_EXEMPLO))

    resultado_sem_notas = apurar_icms(banco, competencia="2026-06")

    assert resultado_sem_notas == {"debitos": 0.0, "creditos": 0.0, "saldo_a_recolher": 0.0}
