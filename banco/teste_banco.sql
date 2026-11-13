-- =====================================================================
-- Teste do banco do GG Tracker
-- Rode DEPOIS de criar o banco com schema.sql.
--
-- Tudo roda dentro de uma transacao que termina em ROLLBACK:
-- o teste nao deixa nenhum dado no banco.
--
-- Como ler o resultado:
--   "OK: ..."    a regra funcionou (a operacao invalida foi recusada)
--   "FALHA: ..." a regra NAO funcionou
-- Esperado: 10 linhas "OK" e nenhuma "FALHA" ou "ERROR".
-- =====================================================================

BEGIN;

-- ---------------------------------------------------------------------
-- 1) Dados validos: uma compra, o evento, a entrega, e um upsell
--    que depois e reembolsado.
-- ---------------------------------------------------------------------
INSERT INTO vendas (id_venda, valor, moeda, produto, email_hash,
                    clique_plataforma, clique_id, clique_campanha, status)
VALUES ('T-1', 197.00, 'BRL', 'Curso X',
        encode(sha256(convert_to('cliente@exemplo.com', 'UTF8')), 'hex'),
        'tiktok', 'CLK-1', 'campanha-a', 'aprovada');

INSERT INTO eventos (id_evento, id_venda, tipo)
VALUES ('T-1:compra', 'T-1', 'compra');

INSERT INTO entregas (id_evento, destino_nome, destino_plataforma,
                      status, tentativas, ultimo_codigo)
VALUES ('T-1:compra', 'Pixel TikTok', 'tiktok', 'enviada', 1, 200);

INSERT INTO vendas (id_venda, valor, moeda, produto, email_hash,
                    clique_plataforma, clique_id, clique_campanha,
                    id_venda_original, status)
VALUES ('T-2', 47.00, 'BRL', 'Bonus Y',
        encode(sha256(convert_to('cliente@exemplo.com', 'UTF8')), 'hex'),
        'tiktok', 'CLK-1', 'campanha-a', 'T-1', 'aprovada');

INSERT INTO eventos (id_evento, id_venda, tipo)
VALUES ('T-2:upsell', 'T-2', 'upsell');

-- aprovada -> reembolsada e uma transicao valida
UPDATE vendas SET status = 'reembolsada' WHERE id_venda = 'T-2';

-- ---------------------------------------------------------------------
-- 2) Operacoes invalidas: o banco precisa recusar todas.
-- ---------------------------------------------------------------------
DO $$
BEGIN
    -- valor negativo
    BEGIN
        INSERT INTO vendas (id_venda, valor, moeda, email_hash)
        VALUES ('X-1', -5, 'BRL', repeat('a', 64));
        RAISE NOTICE 'FALHA: aceitou valor negativo';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'OK: valor negativo recusado';
    END;

    -- moeda que o sistema nao aceita
    BEGIN
        INSERT INTO vendas (id_venda, valor, moeda, email_hash)
        VALUES ('X-2', 10, 'XXX', repeat('a', 64));
        RAISE NOTICE 'FALHA: aceitou moeda desconhecida';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'OK: moeda desconhecida recusada';
    END;

    -- e-mail em texto puro no lugar do hash
    BEGIN
        INSERT INTO vendas (id_venda, valor, moeda, email_hash)
        VALUES ('X-3', 10, 'BRL', 'cliente@exemplo.com');
        RAISE NOTICE 'FALHA: aceitou e-mail em texto puro';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'OK: e-mail em texto puro recusado';
    END;

    -- venda reembolsada voltando a aprovada
    BEGIN
        UPDATE vendas SET status = 'aprovada' WHERE id_venda = 'T-2';
        RAISE NOTICE 'FALHA: deixou reembolsada voltar a aprovada';
    EXCEPTION WHEN raise_exception THEN
        RAISE NOTICE 'OK: reembolsada nao volta a aprovada';
    END;

    -- alterar o valor de uma venda ja criada
    BEGIN
        UPDATE vendas SET valor = 1 WHERE id_venda = 'T-1';
        RAISE NOTICE 'FALHA: deixou alterar o valor da venda';
    EXCEPTION WHEN raise_exception THEN
        RAISE NOTICE 'OK: valor da venda nao pode ser alterado';
    END;

    -- venda nova ja nascendo como reembolsada
    BEGIN
        INSERT INTO vendas (id_venda, valor, moeda, email_hash, status)
        VALUES ('X-4', 10, 'BRL', repeat('a', 64), 'reembolsada');
        RAISE NOTICE 'FALHA: aceitou venda nascendo reembolsada';
    EXCEPTION WHEN raise_exception THEN
        RAISE NOTICE 'OK: venda nao nasce reembolsada';
    END;

    -- apagar uma venda aprovada
    BEGIN
        DELETE FROM vendas WHERE id_venda = 'T-1';
        RAISE NOTICE 'FALHA: deixou apagar venda aprovada';
    EXCEPTION WHEN raise_exception THEN
        RAISE NOTICE 'OK: venda aprovada nao pode ser apagada';
    END;

    -- o mesmo evento registrado duas vezes
    BEGIN
        INSERT INTO eventos (id_evento, id_venda, tipo)
        VALUES ('T-1:compra', 'T-1', 'compra');
        RAISE NOTICE 'FALHA: aceitou evento duplicado';
    EXCEPTION WHEN unique_violation THEN
        RAISE NOTICE 'OK: evento duplicado recusado';
    END;

    -- a mesma entrega para o mesmo destino duas vezes
    BEGIN
        INSERT INTO entregas (id_evento, destino_nome, destino_plataforma,
                              status, tentativas, ultimo_codigo)
        VALUES ('T-1:compra', 'Pixel TikTok', 'tiktok', 'enviada', 1, 200);
        RAISE NOTICE 'FALHA: aceitou entrega duplicada';
    EXCEPTION WHEN unique_violation THEN
        RAISE NOTICE 'OK: entrega duplicada recusada';
    END;

    -- mais de 3 tentativas de envio
    BEGIN
        INSERT INTO entregas (id_evento, destino_nome, destino_plataforma,
                              status, tentativas)
        VALUES ('T-1:compra', 'Pixel Meta', 'meta', 'falhou', 4);
        RAISE NOTICE 'FALHA: aceitou 4 tentativas';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'OK: limite de 3 tentativas respeitado';
    END;
END;
$$;

-- ---------------------------------------------------------------------
-- 3) Painel. Resultado esperado em cada view:
--    vw_resumo_diario:       vendas 2, compras 1, vendas_complementares 1,
--                            receita_bruta 244.00, perdas 47.00,
--                            receita_liquida 197.00,
--                            valor_medio_por_cliente 244.00
--    vw_desempenho_campanha: tiktok / campanha-a, mesmos valores
-- ---------------------------------------------------------------------
SELECT * FROM vw_resumo_diario;
SELECT * FROM vw_desempenho_campanha;

ROLLBACK;
