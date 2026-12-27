"""Importacao da lista B3 'Razao Social;Fundo;Codigo' para dbo.ETF.
A coluna Codigo da lista B3 e uma raiz de negociacao, nao o ticker completo.
Por padrao, gera raiz + '11' como candidato; valide antes de importar historicos.
"""
import csv
import io
import os
import re
import pyodbc


def importar_etfs(conteudo: bytes, sufixo: str = '11', simular: bool = True):
    if not re.fullmatch(r'[0-9]{1,3}', sufixo):
        raise ValueError('Sufixo invalido')
    texto = None
    for codificacao in ('utf-8-sig', 'cp1252'):
        try:
            texto = conteudo.decode(codificacao)
            break
        except UnicodeDecodeError:
            pass
    if texto is None:
        raise ValueError('Codificacao do CSV nao reconhecida')
    leitor = csv.DictReader(io.StringIO(texto), delimiter=';')
    if not leitor.fieldnames or not {'Razão Social', 'Fundo', 'Código'}.issubset(set(leitor.fieldnames)):
        raise ValueError('CSV deve conter Razão Social;Fundo;Código')
    dados = {}
    for numero, linha in enumerate(leitor, 2):
        raiz = (linha.get('Código') or '').strip().upper()
        nome = (linha.get('Razão Social') or '').strip()
        if not raiz or not nome:
            raise ValueError(f'Linha {numero}: codigo ou razao social ausente')
        if not re.fullmatch(r'[A-Z0-9]{4,10}', raiz):
            raise ValueError(f'Linha {numero}: codigo raiz invalido: {raiz}')
        codigo = raiz + sufixo
        if len(codigo) > 20 or len(nome) > 255:
            raise ValueError(f'Linha {numero}: tamanho excedido')
        if codigo in dados:
            raise ValueError(f'Codigo duplicado no CSV: {codigo}')
        dados[codigo] = nome
    if not dados:
        raise ValueError('CSV vazio')
    conexao = os.getenv('DATABASE_URL')
    if not conexao:
        raise ValueError('Variavel DATABASE_URL nao configurada')
    conn = pyodbc.connect(conexao, autocommit=False)
    try:
        cursor = conn.cursor()
        cursor.execute('SELECT Codigo FROM dbo.ETF')
        existentes = {str(r[0]).upper().strip() for r in cursor.fetchall()}
        novos = [(codigo, nome) for codigo, nome in dados.items() if codigo not in existentes]
        if not simular:
            for codigo, nome in novos:
                cursor.execute('INSERT INTO dbo.ETF (Codigo, Nome, Ativo) VALUES (?, ?, 1)', codigo, nome)
            conn.commit()
        else:
            conn.rollback()
        return {
            'status': 'simulacao' if simular else 'sucesso',
            'total_csv': len(dados),
            'ja_cadastrados': len(dados) - len(novos),
            'novos': len(novos),
            'inseridos': 0 if simular else len(novos),
            'aviso': 'Codigos formados por raiz B3 + sufixo informado. Tickers precisam de validacao antes de importar cotacoes.',
            'amostra_novos': [{'Codigo': c, 'Nome': n} for c, n in novos[:20]]
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
