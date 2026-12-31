USE AssetsIndicators;
-- select * from  dbo.IBOV_Historico
-- select * from dbo.[SetorEconomico]
-- select * from dbo.Subsetor
-- select * from dbo.Segmento

select * from dbo.Empresa as empresa

select 
    empresa.Nome,
    empresa.Codigo,
    segmento.Descritivo as segmentoDescritivo,
    segmentoClassificacao.Descritivo as segmentoClassificacaoDescritivo,
    setorEconomico.Descritivo as setorEconomicoDescritivo,
    subsetor.Descritivo as subsetor
from dbo.Empresa as empresa
LEFT JOIN dbo.Segmento as segmento
on empresa.SegmentoID = segmento.ID
LEFT JOIN dbo.SegmentoClassificacao as segmentoClassificacao
on empresa.SegmentoClassificacaoID = segmentoClassificacao.ID
LEFT JOIN dbo.[SetorEconomico] as setorEconomico
on empresa.SetorEconomicoID = setorEconomico.ID
LEFT JOIN dbo.[Subsetor] as subsetor
on empresa.SubsetorID = subsetor.ID
where empresa.Nome like '%ACE%'


select count(*) from Acao_Historico 

select * from Acao_Historico ORDER BY Data desc

select * from Acao_Historico where Codigo like '%WEG%' ORDER BY Data desc

SELECT *
FROM (
    SELECT TOP 1 *, 'PRIMEIRO' AS Tipo
    FROM Acao_Historico
    WHERE Codigo LIKE '%VALE%'
    ORDER BY Data ASC
) AS Primeiro

UNION ALL

SELECT *
FROM (
    SELECT TOP 1 *, 'ULTIMO' AS Tipo
    FROM Acao_Historico
    WHERE Codigo LIKE '%VALE%'
    ORDER BY Data DESC
) AS Ultimo;

select * from  dbo.Opcao_Historico where Codigo like '%PETR%' ORDER BY Data desc

select top 1 * from  dbo.Opcao_Historico where Codigo like '%PETR%' ORDER BY Data desc

select * from  dbo.Opcao_Historico where EmpresaID is not null ORDER BY Data desc

select * from dbo.ETF where Codigo like '%BOVA%'

select * from dbo.ETF_Historico where ETFID = 90

select * from dbo.ETF_Historico 


BACKUP DATABASE AssetsIndicators
TO DISK = '/var/opt/mssql/AssetsIndicators.bak'
WITH INIT, STATS = 10;

SELECT top 10 * from Acao_Historico

WITH HistoricoMensal AS (
    SELECT
        Data,
        Codigo,
        Abertura,
        Alta,
        Baixa,
        Fechamento,
        Volume,
        ROW_NUMBER() OVER (
            PARTITION BY
                Codigo,
                YEAR(Data),
                MONTH(Data)
            ORDER BY Data DESC
        ) AS Sequencia
    FROM Acao_Historico
)
SELECT
    Data,
    Codigo,
    Abertura,
    Alta,
    Baixa,
    Fechamento,
    Volume
FROM HistoricoMensal
WHERE Sequencia = 1
ORDER BY Codigo, Data;

select [Data],Fechamento from Acao_Historico where Codigo like '%PETR4%' order by Data desc

SELECT DISTINCT
    acaoHistorico.[Data] AS Data,
    acaoHistorico.Fechamento AS Fechamento,
    empresa.Nome,
    empresa.Codigo,
    acaoHistorico.Codigo AS CodigoAcao    
FROM dbo.Empresa AS empresa
INNER JOIN dbo.Acao_Historico AS acaoHistorico
    ON empresa.Codigo =
       LEFT(
           acaoHistorico.Codigo,
           PATINDEX('%[0-9]%', acaoHistorico.Codigo + '0123456789') - 1
       )
WHERE
    acaoHistorico.Data >= '2004-01-01'
    AND acaoHistorico.Data < '2004-04-01'
ORDER BY
    empresa.Codigo,
    acaoHistorico.Codigo;

select Valor from CDI_Diario    
WHERE
    Data >= '2004-01-01'
    AND Data < '2004-04-01'


select Fechamento from dbo.Acao_Historico where Codigo like '%ALPA3%' and Data = '2004-04-01'
-- select Fechamento from dbo.Acao_Historico where Codigo like '%WEGE4%' and Data = '2004-04-02'

select Fechamento, Data from dbo.Acao_Historico where Codigo like '%PETR3%' and Data > '2004-04-01' and Data < '2004-06-01'
