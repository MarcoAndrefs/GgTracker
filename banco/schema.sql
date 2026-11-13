-- =====================================================================
-- GG Tracker - Esquema do banco de dados (PostgreSQL 14+)
-- Versão 2 - alinhada ao código do backend (gg_tracker/dominio e
-- gg_tracker/aplicacao).
--
-- O que o banco guarda:
--   vendas, eventos, entregas e o controle que o ProcessadorWebhook
--   hoje mantém só em memória (notificações já tratadas e upsells que
--   chegaram antes da compra).
--
-- O que NÃO guarda, de propósito:
--   * destinos e regras de roteamento: são montados em configuracao.py
--   * tokens de acesso: vêm das variáveis de ambiente GG_TOKEN_*
--   * e-mail e telefone em texto puro: só hash SHA-256
--
-- Para substituir uma venda RECUSADA que foi tentada de novo (como o
-- processador faz), use DELETE + INSERT na mesma transação. Não use
-- INSERT ... ON CONFLICT DO UPDATE: os dados da venda são imutáveis.
-- =====================================================================

BEGIN;

-- ---------------------------------------------------------------------
-- Tipos (espelham os Enum do código)
-- ---------------------------------------------------------------------
CREATE TYPE plataforma     AS ENUM ('meta', 'tiktok', 'google');
CREATE TYPE status_venda   AS ENUM ('pendente', 'aprovada', 'recusada', 'reembolsada', 'chargeback');
CREATE TYPE tipo_evento    AS ENUM ('compra', 'upsell', 'renovacao', 'reembolso', 'chargeback');
CREATE TYPE status_entrega AS ENUM ('pendente', 'enviada', 'falhou');

-- ---------------------------------------------------------------------
-- Vendas (classe Venda)
-- O clique rastreado (CliqueRastreado) é imutável e não tem identidade
-- própria, então fica nas colunas clique_*.
-- ---------------------------------------------------------------------
CREATE TABLE vendas (
    id_venda                 TEXT PRIMARY KEY CHECK (btrim(id_venda) <> ''),
    valor                    NUMERIC NOT NULL
                             CHECK (valor > 0 AND valor < 'Infinity'::numeric),
    -- mesma lista de MOEDAS_ACEITAS em venda.py
    moeda                    CHAR(3) NOT NULL
                             CHECK (moeda IN ('BRL', 'USD', 'EUR', 'GBP', 'MXN')),
    produto                  TEXT,
    -- só hash SHA-256 em hexadecimal; texto puro é recusado
    email_hash               CHAR(64) NOT NULL CHECK (email_hash ~ '^[0-9a-f]{64}$'),
    telefone_hash            CHAR(64) CHECK (telefone_hash ~ '^[0-9a-f]{64}$'),             -- "+5585..."
    telefone_hash_so_digitos CHAR(64) CHECK (telefone_hash_so_digitos ~ '^[0-9a-f]{64}$'), -- "5585..." (Meta)
    clique_plataforma        plataforma,
    clique_id                TEXT CHECK (btrim(clique_id) <> ''),
    clique_campanha          TEXT,
    clique_anuncio           TEXT,
    -- Upsell aponta para a compra original. O upsell que chega antes da
    -- compra fica em complementares_em_espera, então aqui a original
    -- sempre existe. DEFERRABLE permite substituir uma venda recusada
    -- na mesma transação.
    id_venda_original        TEXT REFERENCES vendas (id_venda) DEFERRABLE INITIALLY DEFERRED,
    status                   status_venda NOT NULL DEFAULT 'pendente',
    criado_em                TIMESTAMPTZ NOT NULL DEFAULT now(),
    atualizado_em            TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK ((telefone_hash IS NULL) = (telefone_hash_so_digitos IS NULL)),
    CHECK ((clique_plataforma IS NULL) = (clique_id IS NULL)),
    CHECK (clique_plataforma IS NOT NULL OR (clique_campanha IS NULL AND clique_anuncio IS NULL)),
    CHECK (id_venda_original IS NULL OR id_venda_original <> id_venda)
);

CREATE INDEX idx_vendas_email    ON vendas (email_hash);
CREATE INDEX idx_vendas_original ON vendas (id_venda_original);
CREATE INDEX idx_vendas_campanha ON vendas (clique_plataforma, clique_campanha);

-- Encapsulamento no banco: a venda só muda de situação por transições
-- válidas, os demais dados não mudam, e só uma venda recusada pode ser
-- substituída (apagada).
CREATE FUNCTION fn_venda_protege_estado() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.status <> 'recusada' THEN
            RAISE EXCEPTION 'Só uma venda recusada pode ser substituída (situação atual: %).', OLD.status;
        END IF;
        RETURN OLD;
    END IF;

    IF TG_OP = 'INSERT' THEN
        IF NEW.status NOT IN ('pendente', 'aprovada', 'recusada') THEN
            RAISE EXCEPTION 'Uma venda nova não pode nascer como %.', NEW.status;
        END IF;
        RETURN NEW;
    END IF;

    -- UPDATE
    IF ROW(NEW.id_venda, NEW.valor, NEW.moeda, NEW.produto, NEW.email_hash,
           NEW.telefone_hash, NEW.telefone_hash_so_digitos, NEW.id_venda_original)
       IS DISTINCT FROM
       ROW(OLD.id_venda, OLD.valor, OLD.moeda, OLD.produto, OLD.email_hash,
           OLD.telefone_hash, OLD.telefone_hash_so_digitos, OLD.id_venda_original)
    THEN
        RAISE EXCEPTION 'Os dados de uma venda não podem ser alterados; só a situação.';
    END IF;

    IF NEW.status IS DISTINCT FROM OLD.status THEN
        -- mesmas transições de _TRANSICOES_PERMITIDAS em venda.py
        IF NOT (
               (OLD.status = 'pendente' AND NEW.status IN ('aprovada', 'recusada'))
            OR (OLD.status = 'aprovada' AND NEW.status IN ('reembolsada', 'chargeback'))
        ) THEN
            RAISE EXCEPTION 'Uma venda % não pode passar para %.', OLD.status, NEW.status;
        END IF;
    END IF;

    NEW.atualizado_em := now();
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_venda_protege_estado
BEFORE INSERT OR UPDATE OR DELETE ON vendas
FOR EACH ROW EXECUTE FUNCTION fn_venda_protege_estado();

-- ---------------------------------------------------------------------
-- Eventos (classe EventoRastreamento)
-- Só nascem de vendas aprovadas. Reembolso e chargeback não geram
-- evento: apenas mudam a situação da venda.
-- id_evento é a "chave" da notificação (ex.: "T-1001:compra").
-- ---------------------------------------------------------------------
CREATE TABLE eventos (
    id_evento   TEXT PRIMARY KEY,
    id_venda    TEXT NOT NULL UNIQUE REFERENCES vendas (id_venda),
    tipo        tipo_evento NOT NULL CHECK (tipo IN ('compra', 'upsell', 'renovacao')),
    ocorrido_em TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_eventos_data ON eventos (ocorrido_em);

-- ---------------------------------------------------------------------
-- Entregas (classe EntregaEvento)
-- Destinos não ficam no banco (vêm de configuracao.py); guardamos o nome
-- e a plataforma, que são o que o resumo() da entrega expõe.
-- ---------------------------------------------------------------------
CREATE TABLE entregas (
    id                 BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_evento          TEXT NOT NULL REFERENCES eventos (id_evento),
    destino_nome       TEXT NOT NULL,
    destino_plataforma plataforma NOT NULL,
    status             status_entrega NOT NULL DEFAULT 'pendente',
    -- 3 = MAXIMO_DE_TENTATIVAS em entrega_evento.py
    tentativas         SMALLINT NOT NULL DEFAULT 0 CHECK (tentativas BETWEEN 0 AND 3),
    ultimo_codigo      INTEGER,   -- código devolvido pela plataforma (vazio em falha de rede)
    ultimo_erro        TEXT,      -- nunca grave aqui URL com token
    criado_em          TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id_evento, destino_nome),                 -- nunca enviar duas vezes ao mesmo destino
    CHECK ((status = 'pendente') = (tentativas = 0)),
    CHECK (status <> 'enviada' OR ultimo_erro IS NULL)
);

-- entregas que ainda podem ser reenviadas (pode_reenviar)
CREATE INDEX idx_entregas_reenvio ON entregas (id)
    WHERE status = 'falhou' AND tentativas < 3;

-- ---------------------------------------------------------------------
-- Controle do ProcessadorWebhook (hoje só em memória)
-- ---------------------------------------------------------------------

-- Chaves de notificações já tratadas. Inclui recusadas, reembolsos,
-- chargebacks, ignoradas e upsells em espera, que não geram evento.
-- Use INSERT ... ON CONFLICT DO NOTHING como verificação de duplicidade.
CREATE TABLE notificacoes_processadas (
    chave         TEXT PRIMARY KEY,
    processada_em TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Upsell que chegou antes da compra original. Sem este registro, um
-- reinício do servidor perderia o upsell para sempre.
-- valor e moeda ficam como TEXT e sem validação, de propósito: o código
-- só valida quando cria a Venda, e um upsell inválido não pode derrubar
-- a compra.
CREATE TABLE complementares_em_espera (
    chave                    TEXT PRIMARY KEY,
    id_transacao             TEXT NOT NULL,
    id_transacao_original    TEXT NOT NULL,
    aprovado                 BOOLEAN NOT NULL,
    valor                    TEXT NOT NULL,
    moeda                    TEXT NOT NULL,
    produto                  TEXT,
    email_hash               CHAR(64) NOT NULL CHECK (email_hash ~ '^[0-9a-f]{64}$'),
    telefone_hash            CHAR(64) CHECK (telefone_hash ~ '^[0-9a-f]{64}$'),
    telefone_hash_so_digitos CHAR(64) CHECK (telefone_hash_so_digitos ~ '^[0-9a-f]{64}$'),
    clique_plataforma        plataforma,
    clique_id                TEXT,
    clique_campanha          TEXT,
    clique_anuncio           TEXT,
    ocorrido_em              TIMESTAMPTZ,
    recebido_em              TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK ((telefone_hash IS NULL) = (telefone_hash_so_digitos IS NULL)),
    CHECK ((clique_plataforma IS NULL) = (clique_id IS NULL)),
    CHECK (clique_plataforma IS NOT NULL OR (clique_campanha IS NULL AND clique_anuncio IS NULL))
);

CREATE INDEX idx_espera_original ON complementares_em_espera (id_transacao_original);

-- ---------------------------------------------------------------------
-- Views para o painel (classe Relatório, da arquitetura do README)
--
-- Regras:
--   * Vendas novas = compra + upsell. Renovação não conta como venda nova
--     nem entra na receita bruta.
--   * Reembolsos e chargebacks são atribuídos à data e à campanha da venda
--     original (visão por coorte), porque não geram evento próprio.
--   * Valores ficam separados por moeda: o código não converte moedas.
--   * ROAS, CPA e lucro não estão aqui: dependem do investimento em
--     anúncios, que o README lista como evolução prevista.
-- ---------------------------------------------------------------------
CREATE VIEW vw_vendas_contabilizadas AS
SELECT
    e.id_evento,
    e.tipo,
    e.ocorrido_em,
    v.id_venda,
    v.moeda,
    v.produto,
    v.status,
    v.clique_plataforma,
    v.clique_campanha,
    v.clique_anuncio,
    (e.tipo IN ('compra', 'upsell')) AS nova_venda,
    CASE WHEN e.tipo IN ('compra', 'upsell') THEN v.valor ELSE 0 END AS receita_bruta,
    CASE WHEN e.tipo IN ('compra', 'upsell')
          AND v.status IN ('reembolsada', 'chargeback')
         THEN v.valor ELSE 0 END AS perdas
FROM eventos e
JOIN vendas v ON v.id_venda = e.id_venda;

CREATE VIEW vw_resumo_diario AS
SELECT
    (ocorrido_em AT TIME ZONE 'UTC')::date          AS dia,
    moeda,
    COUNT(*) FILTER (WHERE nova_venda)              AS vendas,
    COUNT(*) FILTER (WHERE tipo = 'compra')         AS compras,
    COUNT(*) FILTER (WHERE tipo = 'upsell')         AS vendas_complementares,
    COUNT(*) FILTER (WHERE tipo = 'renovacao')      AS renovacoes,
    SUM(receita_bruta)                              AS receita_bruta,
    SUM(perdas)                                     AS perdas,
    SUM(receita_bruta) - SUM(perdas)                AS receita_liquida,
    ROUND(SUM(receita_bruta)
          / NULLIF(COUNT(*) FILTER (WHERE tipo = 'compra'), 0), 2) AS valor_medio_por_cliente
FROM vw_vendas_contabilizadas
GROUP BY 1, 2;

CREATE VIEW vw_desempenho_campanha AS
SELECT
    clique_plataforma                               AS plataforma,
    clique_campanha                                 AS campanha,
    moeda,
    COUNT(*)                                        AS vendas,
    COUNT(*) FILTER (WHERE tipo = 'compra')         AS compras,
    SUM(receita_bruta)                              AS receita_bruta,
    SUM(perdas)                                     AS perdas,
    SUM(receita_bruta) - SUM(perdas)                AS receita_liquida
FROM vw_vendas_contabilizadas
WHERE nova_venda AND clique_plataforma IS NOT NULL
GROUP BY clique_plataforma, clique_campanha, moeda;

CREATE VIEW vw_desempenho_produto AS
SELECT
    produto,
    moeda,
    COUNT(*)                                        AS vendas,
    SUM(receita_bruta)                              AS receita_bruta,
    SUM(perdas)                                     AS perdas,
    SUM(receita_bruta) - SUM(perdas)                AS receita_liquida
FROM vw_vendas_contabilizadas
WHERE nova_venda
GROUP BY produto, moeda;

COMMIT;
