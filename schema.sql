-- Esquema simplificado para apuração de ICMS e ISS a partir de notas fiscais.
--
-- Cada linha representa uma nota fiscal de entrada ou saída. O CFOP determina
-- se a operação é tributada por ICMS (mercadorias) ou ISS (serviços), e o
-- "tipo" determina se ela soma ou abate na apuração do período.

CREATE TABLE IF NOT EXISTS notas_fiscais (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    numero          TEXT    NOT NULL,
    data_emissao    TEXT    NOT NULL,           -- formato 'AAAA-MM-DD'
    tipo            TEXT    NOT NULL CHECK (tipo IN ('entrada', 'saida')),
    natureza        TEXT    NOT NULL CHECK (natureza IN ('mercadoria', 'servico')),
    cfop            TEXT    NOT NULL,
    descricao       TEXT    NOT NULL,
    valor_total     REAL    NOT NULL,
    aliquota        REAL    NOT NULL,           -- alíquota aplicada (decimal, ex.: 0.18 = 18%)
    valor_imposto   REAL    NOT NULL            -- ICMS ou ISS destacado na nota
);

CREATE INDEX IF NOT EXISTS idx_notas_periodo ON notas_fiscais (data_emissao);
CREATE INDEX IF NOT EXISTS idx_notas_natureza ON notas_fiscais (natureza, tipo);
