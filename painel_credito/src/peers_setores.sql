-- painel_credito/src/peers_setores.sql
-- Peers e Setores. Os fundos e os índices de cada peer (grupo de pares), com PL, cota, prazo de resgate e gestor,
-- as colunas do FUNDOS_DADOS_RETORNO (a.*) e a captação acumulada do FUNDOS_DADOS_FLUXOS.
-- É a consulta enviada em 02/12/2026, com três mudanças.
--   1. (nolock) nas tabelas que estavam sem, ANBIMA_FUNDOS_INDUSTRIA_CADASTRO (todos os blocos),
--      RT2_AI6_IMM9820_EIF_001 (no ROW_NUMBER do bloco 1) e FUNDOS_DADOS_FLUXOS.
--   2. A captação sai como fluxo_wtd ... fluxo_12m (no original, acum_wtd ... acum_12m), para não se confundir com
--      as colunas do FUNDOS_DADOS_RETORNO, que vêm pelo a.*.
--   3. Saiu o bloco comentado do fim, uma variante do bloco 1 com CNPJs fixos e a.date = '2026-06-30'.
-- O peers_setores.py acrescenta no fim o filtro da data (where a.date = ... ou >= ...). Por isso, a consulta tem de
-- terminar no left join do FUNDOS_DADOS_FLUXOS, sem where nem order by depois dele. Sem o filtro (no SSMS), ela
-- traz o histórico inteiro.

select a.*,
b.acum_wtd as fluxo_wtd, b.acum_mtd as fluxo_mtd, b.acum_ytd as fluxo_ytd,
b.acum_3m as fluxo_3m, b.acum_6m as fluxo_6m, b.acum_12m as fluxo_12m from (

-- BLOCO 1 (fundos com PEER do cadastro)
select b.VL_PATRIM_LIQ, isnull(c.nome, codigo_IAM_1) as FUNDO_NOME,
case when c.prazo_disp_resgate = 'Data de encerramento da Classe+1' then null
when c.prazo_disp_resgate = 'Data de encerramento da Classe' then null
else cast(replace(replace(c.prazo_disp_resgate, '(vide regulamento)','') , 'D+','') as int) end as prazo,
isnull(cad.valor_str, 'Dual') as PEER, 
isnull(cad1.valor_str, 'Abertos') as PEER_MACRO, VL_QUOTA,
gestor AS gestor,
a.* from FUNDOS_DADOS_RETORNO (nolock) as a
left join FUNDOS_CADASTRO_FUNDOS (nolock) as cad on a.codigo_IAM_1=cad.codigo_IAM_fundo and cad.campo='PEER_CE'
left join FUNDOS_CADASTRO_FUNDOS (nolock) as cad1 on a.codigo_IAM_1=cad1.codigo_IAM_fundo and cad1.campo='PEER_CE_MACRO'
left join (
select CNPJ_FUNDO, DT_COMPTC as DT_COMPTC, VL_QUOTA, VL_PATRIM_LIQ from (
SELECT CNPJ_FUNDO, DT_COMPTC as DT_COMPTC, VL_QUOTA, VL_PATRIM_LIQ
FROM CVM_FUNDOS_INDUSTRIA_COTA_PL_MOV (nolock) as a
where 1=1 and (ID_SUBCLASSE not in ('WMJYY1759499791','KOHSJ1754341488','PGWJI1759499578') or ID_SUBCLASSE is null)
union all
SELECT
    a.tickersymbol AS CNPJ_FUNDO,
    a.reportdate AS DT_COMPTC,
    a.lastprice AS VL_QUOTA,
    iif(b.VL_PATRIM_LIQ<>0,b.VL_PATRIM_LIQ/VL_QUOTA*lastprice,marketcapitalisation*lastprice) as VL_PATRIM_LIQ
FROM RT2_AI6_IMM9820_EIF_001 (NOLOCK) AS a
LEFT JOIN (
    SELECT b1.CNPJ_FUNDO, b1.VL_PATRIM_LIQ, VL_QUOTA, m.DT_COMPTC
    FROM CVM_FUNDOS_INDUSTRIA_COTA_PL_MOV (NOLOCK) b1
    INNER JOIN (
        SELECT CNPJ_FUNDO, MAX(DT_COMPTC) AS DT_COMPTC
        FROM CVM_FUNDOS_INDUSTRIA_COTA_PL_MOV (NOLOCK)
        GROUP BY CNPJ_FUNDO
    ) m ON m.CNPJ_FUNDO = b1.CNPJ_FUNDO AND m.DT_COMPTC = b1.DT_COMPTC
) b ON b.CNPJ_FUNDO = a.IssrCNPJ
union all 
SELECT codigo_IAM_fundo, date, cota, patrimonio 
FROM FUNDOS_COTAS_PL (nolock)
) as a
inner join FUNDOS_CADASTRO_FUNDOS (nolock) as b on a.CNPJ_FUNDO=codigo_IAM_fundo and b.campo='fundos_peers_ce'
union all
SELECT 'CDI', date, preco_limpo AS cota, NULL
FROM FUNDOS_DADOS_INDICES (NOLOCK) WHERE codigo_IAM_indice IN ('CDIAcumulado')
UNION ALL
SELECT DISTINCT indice, data_referencia, numero_indice, NULL
FROM tbhh3025_anbima_indices_mais_ida_resultados_componentes (nolock) WHERE indice = 'IDA-DI'
) as b on a.codigo_IAM_1=b.CNPJ_FUNDO and b.DT_COMPTC=a.date
left join (SELECT
    ISNULL(b.tickersymbol, a.razao_social) AS nome, ISNULL(b.tickersymbol, a.cnpj) AS cnpj, a.prazo_disp_resgate,a.gestor FROM ANBIMA_FUNDOS_INDUSTRIA_CADASTRO (nolock) AS a
LEFT JOIN (SELECT IssrCNPJ, tickersymbol, ROW_NUMBER() OVER (PARTITION BY IssrCNPJ ORDER BY tickersymbol) AS rn FROM (SELECT DISTINCT IssrCNPJ, tickersymbol FROM RT2_AI6_IMM9820_EIF_001 (nolock)) x
) AS b ON a.cnpj = b.IssrCNPJ AND b.rn = 1
--union all 
--SELECT codigo_IAM_fundo, codigo_IAM_fundo, null, 'ITAU UNIBANCO ASSET MANAGEMENT LTDA.' 
--FROM FUNDOS_COTAS_PL (nolock)
)AS c on c.cnpj=a.codigo_IAM_1 
where 1=1 and codigo_IAM_2='PM' and tipo_iam='peers_mercado' and codigo_IAM_1 not in ('IFIX','IMA_B','IMA_B5','IDA_IPCA_INFRAESTRUTURA')

---------------------------------------
union all
-- BLOCO 2 (Precision)
select b.VL_PATRIM_LIQ, isnull(c.nome, codigo_IAM_1) as FUNDO_NOME,
cast(replace(replace(c.prazo_disp_resgate, '(vide regulamento)','') , 'D+','') as int) as prazo,
'Precision' as PEER, 'Abertos' as PEER_MACRO, VL_QUOTA,
gestor AS gestor,
a.* from FUNDOS_DADOS_RETORNO (nolock) as a
left join (
SELECT CNPJ_FUNDO, DT_COMPTC, VL_QUOTA, VL_PATRIM_LIQ
FROM CVM_FUNDOS_INDUSTRIA_COTA_PL_MOV (nolock)
inner join FUNDOS_CADASTRO_FUNDOS (nolock) as b on CNPJ_FUNDO=codigo_IAM_fundo and b.campo='fundos_peers_ce'
union all
SELECT 'CDI', date, preco_limpo, NULL FROM FUNDOS_DADOS_INDICES (NOLOCK) WHERE codigo_IAM_indice IN ('CDIAcumulado')
UNION ALL
SELECT DISTINCT indice, data_referencia, numero_indice, NULL FROM tbhh3025_anbima_indices_mais_ida_resultados_componentes (nolock) WHERE indice = 'IDA-DI'
) as b 
on a.codigo_IAM_1=b.CNPJ_FUNDO and b.DT_COMPTC=a.date
left join (select razao_social as nome, cnpj, prazo_disp_resgate, gestor from ANBIMA_FUNDOS_INDUSTRIA_CADASTRO (nolock)) AS c on c.cnpj=a.codigo_IAM_1
where 1=1 and codigo_IAM_2='PM' and tipo_iam='peers_mercado' and codigo_IAM_1 in ('CDI','IDA-DI')

------------------------------------------
union all
-- BLOCO 3 (Infra - Inflação / Abertos)
select b.VL_PATRIM_LIQ, isnull(c.nome, codigo_IAM_1) as FUNDO_NOME,
cast(replace(replace(c.prazo_disp_resgate, '(vide regulamento)','') , 'D+','') as int) as prazo,
'Infra - Inflação' as PEER, 'Abertos' as PEER_MACRO, VL_QUOTA,
NULL AS gestor,
a.* from FUNDOS_DADOS_RETORNO (nolock) as a
left join (
SELECT CNPJ_FUNDO, DT_COMPTC, VL_QUOTA, VL_PATRIM_LIQ FROM CVM_FUNDOS_INDUSTRIA_COTA_PL_MOV (nolock)
inner join FUNDOS_CADASTRO_FUNDOS (nolock) as b on CNPJ_FUNDO=codigo_IAM_fundo and b.campo='fundos_peers_ce'
union all
SELECT 'CDI', date, preco_limpo, NULL FROM FUNDOS_DADOS_INDICES (NOLOCK) WHERE codigo_IAM_indice IN ('CDIAcumulado')
) as b on a.codigo_IAM_1=b.CNPJ_FUNDO and b.DT_COMPTC=a.date
left join (select razao_social as nome, cnpj, prazo_disp_resgate, gestor from ANBIMA_FUNDOS_INDUSTRIA_CADASTRO (nolock)) AS c on c.cnpj=a.codigo_IAM_1
where 1=1 and codigo_IAM_2='PM' and tipo_iam='peers_mercado' and codigo_IAM_1 in ('IMA_B','IDA_IPCA_INFRAESTRUTURA')

------------------------------------------
union all
-- BLOCO 4 (Infra - Macro / Abertos)
select b.VL_PATRIM_LIQ, isnull(c.nome, codigo_IAM_1) as FUNDO_NOME,
cast(replace(replace(c.prazo_disp_resgate, '(vide regulamento)','') , 'D+','') as int) as prazo,
'Infra - Macro' as PEER, 'Abertos' as PEER_MACRO, VL_QUOTA,
NULL AS gestor,
a.* from FUNDOS_DADOS_RETORNO (nolock) as a
left join (
SELECT CNPJ_FUNDO, DT_COMPTC, VL_QUOTA, VL_PATRIM_LIQ FROM CVM_FUNDOS_INDUSTRIA_COTA_PL_MOV (nolock)
inner join FUNDOS_CADASTRO_FUNDOS (nolock) as b on CNPJ_FUNDO=codigo_IAM_fundo and b.campo='fundos_peers_ce'
union all
SELECT 'CDI', date, preco_limpo, NULL FROM FUNDOS_DADOS_INDICES (NOLOCK) WHERE codigo_IAM_indice IN ('CDIAcumulado')
) as b on a.codigo_IAM_1=b.CNPJ_FUNDO and b.DT_COMPTC=a.date
left join (select razao_social as nome, cnpj, prazo_disp_resgate, gestor from ANBIMA_FUNDOS_INDUSTRIA_CADASTRO (nolock)) AS c on c.cnpj=a.codigo_IAM_1
where 1=1 and codigo_IAM_2='PM' and tipo_iam='peers_mercado' and codigo_IAM_1 in ('CDI')

------------------------------------------
union all
-- BLOCO 5 (Infra - CDI / Abertos)
select b.VL_PATRIM_LIQ, isnull(c.nome, codigo_IAM_1) as FUNDO_NOME,
cast(replace(replace(c.prazo_disp_resgate, '(vide regulamento)','') , 'D+','') as int) as prazo,
'Infra - CDI' as PEER, 'Abertos' as PEER_MACRO, VL_QUOTA,
NULL AS gestor,
a.* from FUNDOS_DADOS_RETORNO (nolock) as a
left join (
SELECT CNPJ_FUNDO, DT_COMPTC, VL_QUOTA, VL_PATRIM_LIQ FROM CVM_FUNDOS_INDUSTRIA_COTA_PL_MOV (nolock)
inner join FUNDOS_CADASTRO_FUNDOS (nolock) as b on CNPJ_FUNDO=codigo_IAM_fundo and b.campo='fundos_peers_ce'
union all
SELECT 'CDI', date, preco_limpo, NULL FROM FUNDOS_DADOS_INDICES (NOLOCK) WHERE codigo_IAM_indice IN ('CDIAcumulado')
) as b on a.codigo_IAM_1=b.CNPJ_FUNDO and b.DT_COMPTC=a.date
left join (select razao_social as nome, cnpj, prazo_disp_resgate, gestor from ANBIMA_FUNDOS_INDUSTRIA_CADASTRO (nolock)) AS c on c.cnpj=a.codigo_IAM_1
where 1=1 and codigo_IAM_2='PM' and tipo_iam='peers_mercado' and codigo_IAM_1 in ('CDI')

------------------------------------------
union all
-- BLOCO 6 (Infra - CDI / Listados)
select b.VL_PATRIM_LIQ, isnull(c.nome, codigo_IAM_1) as FUNDO_NOME,
cast(replace(replace(c.prazo_disp_resgate, '(vide regulamento)','') , 'D+','') as int) as prazo,
'Infra - CDI' as PEER, 'Listados' as PEER_MACRO, VL_QUOTA,
NULL AS gestor,
a.* from FUNDOS_DADOS_RETORNO (nolock) as a
left join (
SELECT CNPJ_FUNDO, DT_COMPTC, VL_QUOTA, VL_PATRIM_LIQ FROM CVM_FUNDOS_INDUSTRIA_COTA_PL_MOV (nolock)
inner join FUNDOS_CADASTRO_FUNDOS (nolock) as b on CNPJ_FUNDO=codigo_IAM_fundo and b.campo='fundos_peers_ce'
union all
SELECT 'CDI', date, preco_limpo, NULL FROM FUNDOS_DADOS_INDICES (NOLOCK) WHERE codigo_IAM_indice IN ('CDIAcumulado')
) as b on a.codigo_IAM_1=b.CNPJ_FUNDO and b.DT_COMPTC=a.date
left join (select razao_social as nome, cnpj, prazo_disp_resgate, gestor from ANBIMA_FUNDOS_INDUSTRIA_CADASTRO (nolock)) AS c on c.cnpj=a.codigo_IAM_1
where 1=1 and codigo_IAM_2='PM' and tipo_iam='peers_mercado' and codigo_IAM_1 in ('CDI')

------------------------------------------
union all
-- BLOCO 7 (Infra - Inflação / Listados)
select b.VL_PATRIM_LIQ, isnull(c.nome, codigo_IAM_1) as FUNDO_NOME,
cast(replace(replace(c.prazo_disp_resgate, '(vide regulamento)','') , 'D+','') as int) as prazo,
'Infra - Inflação' as PEER, 'Listados' as PEER_MACRO, VL_QUOTA,
NULL AS gestor,
a.* from FUNDOS_DADOS_RETORNO (nolock) as a
left join (
SELECT CNPJ_FUNDO, DT_COMPTC, VL_QUOTA, VL_PATRIM_LIQ FROM CVM_FUNDOS_INDUSTRIA_COTA_PL_MOV (nolock)
inner join FUNDOS_CADASTRO_FUNDOS (nolock) as b on CNPJ_FUNDO=codigo_IAM_fundo and b.campo='fundos_peers_ce'
union all
SELECT 'CDI', date, preco_limpo, NULL FROM FUNDOS_DADOS_INDICES (NOLOCK) WHERE codigo_IAM_indice IN ('CDIAcumulado')
) as b on a.codigo_IAM_1=b.CNPJ_FUNDO and b.DT_COMPTC=a.date
left join (select razao_social as nome, cnpj, prazo_disp_resgate, gestor from ANBIMA_FUNDOS_INDUSTRIA_CADASTRO (nolock)) AS c on c.cnpj=a.codigo_IAM_1
where 1=1 and codigo_IAM_2='PM' and tipo_iam='peers_mercado' and codigo_IAM_1 in ('IMA_B','IDA_IPCA_INFRAESTRUTURA')

------------------------------------------
union all
-- BLOCO 8 (RURA / Listados)
select b.VL_PATRIM_LIQ, isnull(c.nome, codigo_IAM_1) as FUNDO_NOME,
cast(replace(replace(c.prazo_disp_resgate, '(vide regulamento)','') , 'D+','') as int) as prazo,
'RURA' as PEER, 'Listados' as PEER_MACRO, VL_QUOTA,
NULL AS gestor,
a.* from FUNDOS_DADOS_RETORNO (nolock) as a
left join (
SELECT CNPJ_FUNDO, DT_COMPTC, VL_QUOTA, VL_PATRIM_LIQ FROM CVM_FUNDOS_INDUSTRIA_COTA_PL_MOV (nolock)
inner join FUNDOS_CADASTRO_FUNDOS (nolock) as b on CNPJ_FUNDO=codigo_IAM_fundo and b.campo='fundos_peers_ce'
union all
SELECT 'CDI', date, preco_limpo, NULL FROM FUNDOS_DADOS_INDICES (NOLOCK) WHERE codigo_IAM_indice IN ('CDIAcumulado')
) as b on a.codigo_IAM_1=b.CNPJ_FUNDO and b.DT_COMPTC=a.date
left join (select razao_social as nome, cnpj, prazo_disp_resgate, gestor from ANBIMA_FUNDOS_INDUSTRIA_CADASTRO (nolock)) AS c on c.cnpj=a.codigo_IAM_1
where 1=1 and codigo_IAM_2='PM' and tipo_iam='peers_mercado' and codigo_IAM_1 in ('CDI')

------------------------------------------
union all
-- BLOCO 9 (ICRI / Listados)
select b.VL_PATRIM_LIQ, isnull(c.nome, codigo_IAM_1) as FUNDO_NOME,
cast(replace(replace(c.prazo_disp_resgate, '(vide regulamento)','') , 'D+','') as int) as prazo,
'ICRI' as PEER, 'Listados' as PEER_MACRO, VL_QUOTA,
NULL AS gestor,
a.* from FUNDOS_DADOS_RETORNO (nolock) as a
left join (
SELECT CNPJ_FUNDO, DT_COMPTC, VL_QUOTA, VL_PATRIM_LIQ FROM CVM_FUNDOS_INDUSTRIA_COTA_PL_MOV (nolock)
inner join FUNDOS_CADASTRO_FUNDOS (nolock) as b on CNPJ_FUNDO=codigo_IAM_fundo and b.campo='fundos_peers_ce'
union all
SELECT codigo_IAM_indice, date, preco_limpo, NULL FROM FUNDOS_DADOS_INDICES (NOLOCK) WHERE codigo_IAM_indice IN ('IMA_B','IMA_B5')
) as b on a.codigo_IAM_1=b.CNPJ_FUNDO and b.DT_COMPTC=a.date
left join (select razao_social as nome, cnpj, prazo_disp_resgate, gestor from ANBIMA_FUNDOS_INDUSTRIA_CADASTRO (nolock)) AS c on c.cnpj=a.codigo_IAM_1
where 1=1 and codigo_IAM_2='PM' and tipo_iam='peers_mercado' and codigo_IAM_1 in ('IMA_B','IMA_B5')

------------------------------------------
union all
-- BLOCO 10 (ITRI / Listados)
select b.VL_PATRIM_LIQ, isnull(c.nome, codigo_IAM_1) as FUNDO_NOME,
cast(replace(replace(c.prazo_disp_resgate, '(vide regulamento)','') , 'D+','') as int) as prazo,
'ITRI' as PEER, 'Listados' as PEER_MACRO, VL_QUOTA,
NULL AS gestor,
a.* from FUNDOS_DADOS_RETORNO (nolock) as a
left join (
SELECT CNPJ_FUNDO, DT_COMPTC, VL_QUOTA, VL_PATRIM_LIQ FROM CVM_FUNDOS_INDUSTRIA_COTA_PL_MOV (nolock)
inner join FUNDOS_CADASTRO_FUNDOS (nolock) as b on CNPJ_FUNDO=codigo_IAM_fundo and b.campo='fundos_peers_ce'
union all
SELECT 'IFIX', date, preco_limpo, NULL FROM FUNDOS_DADOS_INDICES (NOLOCK) WHERE codigo_IAM_indice IN ('IFIX')
) as b on a.codigo_IAM_1=b.CNPJ_FUNDO and b.DT_COMPTC=a.date
left join (select razao_social as nome, cnpj, prazo_disp_resgate, gestor from ANBIMA_FUNDOS_INDUSTRIA_CADASTRO (nolock)) AS c on c.cnpj=a.codigo_IAM_1
where 1=1 and codigo_IAM_2='PM' and tipo_iam='peers_mercado' and codigo_IAM_1 in ('IFIX')



------------------------------------------
union all
-- BLOCO 11 (PREV / Abertos)
select b.VL_PATRIM_LIQ, isnull(c.nome, codigo_IAM_1) as FUNDO_NOME,
cast(replace(replace(c.prazo_disp_resgate, '(vide regulamento)','') , 'D+','') as int) as prazo,
'Prev' as PEER, 'Abertos' as PEER_MACRO, VL_QUOTA,
NULL AS gestor,
a.* from FUNDOS_DADOS_RETORNO (nolock) as a
left join (
SELECT CNPJ_FUNDO, DT_COMPTC, VL_QUOTA, VL_PATRIM_LIQ FROM CVM_FUNDOS_INDUSTRIA_COTA_PL_MOV (nolock)
inner join FUNDOS_CADASTRO_FUNDOS (nolock) as b on CNPJ_FUNDO=codigo_IAM_fundo and b.campo='fundos_peers_ce'
union all
SELECT 'CDI', date, preco_limpo, NULL FROM FUNDOS_DADOS_INDICES (NOLOCK) WHERE codigo_IAM_indice IN ('CDIAcumulado')
) as b on a.codigo_IAM_1=b.CNPJ_FUNDO and b.DT_COMPTC=a.date
left join (select razao_social as nome, cnpj, prazo_disp_resgate, gestor from ANBIMA_FUNDOS_INDUSTRIA_CADASTRO (nolock)) AS c on c.cnpj=a.codigo_IAM_1
where 1=1 and codigo_IAM_2='PM' and tipo_iam='peers_mercado' and codigo_IAM_1 in ('CDI')

---------------------------------------------------------------------------------------------------

union all
-- BLOCO 12 (ICDI / Listados)
select b.VL_PATRIM_LIQ, isnull(c.nome, codigo_IAM_1) as FUNDO_NOME,
cast(replace(replace(c.prazo_disp_resgate, '(vide regulamento)','') , 'D+','') as int) as prazo,
'ICDI' as PEER, 'Listados' as PEER_MACRO, VL_QUOTA,
NULL AS gestor,
a.* from FUNDOS_DADOS_RETORNO (nolock) as a
left join (
SELECT CNPJ_FUNDO, DT_COMPTC, VL_QUOTA, VL_PATRIM_LIQ FROM CVM_FUNDOS_INDUSTRIA_COTA_PL_MOV (nolock)
inner join FUNDOS_CADASTRO_FUNDOS (nolock) as b on CNPJ_FUNDO=codigo_IAM_fundo and b.campo='fundos_peers_ce'
union all
SELECT 'CDI', date, preco_limpo, NULL FROM FUNDOS_DADOS_INDICES (NOLOCK) WHERE codigo_IAM_indice IN ('CDIAcumulado')
) as b on a.codigo_IAM_1=b.CNPJ_FUNDO and b.DT_COMPTC=a.date
left join (select razao_social as nome, cnpj, prazo_disp_resgate, gestor from ANBIMA_FUNDOS_INDUSTRIA_CADASTRO (nolock)) AS c on c.cnpj=a.codigo_IAM_1
where 1=1 and codigo_IAM_2='PM' and tipo_iam='peers_mercado' and codigo_IAM_1 in ('CDI')

) as a
left join FUNDOS_DADOS_FLUXOS (nolock) as b on a.codigo_IAM_1=b.codigo_IAM_1 and a.codigo_IAM_2=b.codigo_IAM_2 and a.date=b.date
