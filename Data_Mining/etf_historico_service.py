"""Importa registros de ETFs de um arquivo COTAHIST B3 enviado pelo FastAPI.
Usa apenas tickers previamente cadastrados em dbo.ETF.
"""
import os
from datetime import datetime
from decimal import Decimal
import pyodbc


def importar_etf_historico(arquivo):
    conexao = os.getenv('DATABASE_URL')
    if not conexao:
        raise ValueError('DATABASE_URL nao configurada')
    conn = pyodbc.connect(conexao, autocommit=False)
    contagem = {'lidos': 0, 'identificados': 0, 'inseridos': 0, 'duplicados': 0}
    try:
        cursor = conn.cursor()
        cursor.execute('SELECT ID, Codigo FROM dbo.ETF WHERE Ativo = 1')
        etfs = {str(codigo).strip().upper(): etfid for etfid, codigo in cursor.fetchall()}
        if not etfs:
            raise ValueError('Nenhum ETF ativo cadastrado em dbo.ETF')

        # Evita insercoes repetidas ao reprocessar arquivos ja importados.
        sql = '''
        INSERT INTO dbo.ETF_Historico
        (ETFID, Data, Codigo, Abertura, Alta, Baixa, Fechamento,
         PrecoMedio, MelhorOfertaCompra, MelhorOfertaVenda,
         QuantidadeNegocios, QuantidadeNegociada, VolumeFinanceiro,
         CodigoBDI, TipoMercado, Especificacao, ISIN)
        SELECT ?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?
        WHERE NOT EXISTS (
            SELECT 1 FROM dbo.ETF_Historico WITH (UPDLOCK, HOLDLOCK)
            WHERE Data = ? AND Codigo = ? AND TipoMercado = ?
        )'''

        def preco(linha, inicio, fim):
            return Decimal(linha[inicio:fim]) / Decimal('100')

        for numero, linha_bruta in enumerate(arquivo, 1):
            linha = linha_bruta.decode('latin-1').rstrip('\r\n') if isinstance(linha_bruta, bytes) else linha_bruta.rstrip('\r\n')
            if not linha.startswith('01'):
                continue
            contagem['lidos'] += 1
            if len(linha) != 245:
                raise ValueError(f'Linha {numero}: tamanho {len(linha)}; esperado 245')
            codigo = linha[12:24].strip().upper()
            mercado = linha[24:27]
            especificacao = linha[39:49].strip()
            # CI nao e prova de ETF. Exigimos cadastro previo + mercado a vista.
            if codigo not in etfs or mercado != '010' or not especificacao.startswith('CI'):
                continue
            contagem['identificados'] += 1
            try:
                data = datetime.strptime(linha[2:10], '%Y%m%d').date()
                valores = (
                    etfs[codigo], data, codigo,
                    preco(linha, 56, 69), preco(linha, 69, 82),
                    preco(linha, 82, 95), preco(linha, 108, 121),
                    preco(linha, 95, 108), preco(linha, 121, 134),
                    preco(linha, 134, 147), int(linha[147:152]),
                    int(linha[152:170]), preco(linha, 170, 188),
                    linha[10:12], mercado, especificacao,
                    linha[230:242].strip() or None
                )
            except (ValueError, ArithmeticError) as exc:
                raise ValueError(f'Linha {numero}: valores invalidos: {exc}') from exc
            cursor.execute(sql, *valores, data, codigo, mercado)
            contagem['inseridos'] += cursor.rowcount
            contagem['duplicados'] += 1 - cursor.rowcount
        conn.commit()
        return {'status': 'sucesso', **contagem}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
