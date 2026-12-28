USE AssetsIndicators;

DECLARE @Ano INT = 2025;
DECLARE @Mes INT = 12;

DECLARE @DataInicial DATE = DATEFROMPARTS(@Ano, 1, 1);

DECLARE @DataLimite DATE =
    DATEADD(MONTH, 1, DATEFROMPARTS(@Ano, @Mes, 1));

WITH HistoricoMensal AS (
    SELECT
        Data,
        Codigo,
        LEFT(Codigo, PATINDEX('%[0-9]%', Codigo + '0123456789') - 1) AS CodigoBase,
        SUBSTRING(
            Codigo,
            PATINDEX('%[0-9]%', Codigo + '0123456789'),
            LEN(Codigo)
        ) AS TipoAcao,
        Fechamento,
        ROW_NUMBER() OVER (
            PARTITION BY Codigo
            ORDER BY Data DESC
        ) AS Sequencia
    FROM dbo.Acao_Historico
    WHERE Data >= @DataInicial
      AND Data < @DataLimite
)

SELECT
    empresa.Nome,
    empresa.Codigo,
    historico.Codigo AS CodigoAcao,
    historico.TipoAcao,
    historico.Data,
    historico.Fechamento,
    segmento.Descritivo AS segmentoDescritivo,
    segmentoClassificacao.Descritivo AS segmentoClassificacaoDescritivo,
    setorEconomico.Descritivo AS setorEconomicoDescritivo,
    subsetor.Descritivo AS subsetor

FROM dbo.Empresa AS empresa

LEFT JOIN dbo.Segmento AS segmento
    ON empresa.SegmentoID = segmento.ID

LEFT JOIN dbo.SegmentoClassificacao AS segmentoClassificacao
    ON empresa.SegmentoClassificacaoID = segmentoClassificacao.ID

LEFT JOIN dbo.SetorEconomico AS setorEconomico
    ON empresa.SetorEconomicoID = setorEconomico.ID

LEFT JOIN dbo.Subsetor AS subsetor
    ON empresa.SubsetorID = subsetor.ID

LEFT JOIN HistoricoMensal AS historico
    ON LTRIM(RTRIM(empresa.Codigo)) = historico.CodigoBase
    AND historico.Sequencia = 1

WHERE historico.Fechamento IS NOT NULL

ORDER BY historico.Fechamento DESC;