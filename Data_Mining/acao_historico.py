import re
import unicodedata

from datetime import datetime, date
from decimal import Decimal, ROUND_HALF_UP

from database import get_connection


def normalizar_texto(texto):
    """
    Remove acentos, espaços extras e
    padroniza o texto para comparação.
    """

    texto = str(texto or "").strip().upper()

    texto = unicodedata.normalize(
        "NFKD",
        texto
    )

    texto = "".join(
        caractere
        for caractere in texto
        if not unicodedata.combining(caractere)
    )

    return " ".join(texto.split())


def importar_cotahist(arquivo):
    """
    Importa cotações históricas da B3.

    Regras:
    - Importar somente empresas cadastradas.
    - Procurar primeiro pelo código.
    - Se não encontrar, procurar pelo nome.
    - Considerar ações do mercado à vista.
    - Ignorar registros duplicados.
    - Converter códigos históricos.
    - Utilizar pyodbc e get_connection().
    """

    conn = get_connection()

    total_inseridos = 0
    total_ignorados = 0
    total_duplicados = 0

    total_por_codigo = 0
    total_por_nome = 0
    total_nao_encontrados = 0
    total_ambiguos = 0

    try:
        cursor = conn.cursor()

        # ==========================================
        # 1. BUSCAR EMPRESAS CADASTRADAS
        # ==========================================

        cursor.execute("""
            SELECT ID, Nome, Codigo
            FROM dbo.Empresa
        """)

        empresas_por_codigo = {}
        empresas_por_nome = {}

        for row in cursor.fetchall():

            empresa = {
                "ID": row[0],
                "Nome": row[1],
                "Codigo": str(row[2]).strip().upper()
            }

            codigo = empresa["Codigo"]

            nome = normalizar_texto(
                empresa["Nome"]
            )

            empresas_por_codigo.setdefault(
                codigo, []
            ).append(empresa)

            empresas_por_nome.setdefault(
                nome, []
            ).append(empresa)

        # ==========================================
        # 2. IDENTIFICAR ANO DO ARQUIVO
        # ==========================================

        arquivo.seek(0)

        cabecalho = arquivo.readline().decode(
            "latin-1"
        ).strip()

        resultado_ano = re.search(
            r"COTAHIST\.(\d{4})",
            cabecalho
        )

        if not resultado_ano:
            raise ValueError(
                "Ano não encontrado no cabeçalho."
            )

        ano = int(resultado_ano.group(1))

        # ==========================================
        # 3. BUSCAR COTAÇÕES EXISTENTES
        # ==========================================

        cursor.execute("""
            SELECT Data, Codigo
            FROM dbo.Acao_Historico
            WHERE Data >= ?
              AND Data < ?
        """, (
            date(ano, 1, 1),
            date(ano + 1, 1, 1)
        ))

        cotacoes_existentes = {
            (
                row[0],
                str(row[1]).strip().upper()
            )
            for row in cursor.fetchall()
        }

        # ==========================================
        # 4. SQL DE INSERÇÃO
        # ==========================================

        sql = """
            INSERT INTO dbo.Acao_Historico (
                Data,
                Codigo,
                Abertura,
                Alta,
                Baixa,
                Fechamento,
                Volume
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """

        registros = []

        def converter_preco(valor):

            return float(
                Decimal(valor) / Decimal("100")
            )

        def salvar_lote():

            nonlocal total_inseridos

            if registros:

                cursor.executemany(
                    sql,
                    registros
                )

                total_inseridos += len(registros)

                registros.clear()

        # ==========================================
        # 5. PERCORRER ARQUIVO COTAHIST
        # ==========================================

        for numero_linha, linha_bytes in enumerate(
            arquivo,
            start=2
        ):

            linha = linha_bytes.decode(
                "latin-1"
            ).rstrip("\r\n")

            # Ignorar header e trailer
            if linha[:2] != "01":
                continue

            if len(linha) != 245:
                raise ValueError(
                    f"Linha {numero_linha}: "
                    "tamanho inválido."
                )

            # ======================================
            # 6. FILTRAR MERCADO
            # ======================================

            tipo_mercado = linha[24:27]

            codigo_bdi = linha[10:12]

            if tipo_mercado != "010":
                total_ignorados += 1
                continue

            if codigo_bdi != "02":
                total_ignorados += 1
                continue

            # ======================================
            # 7. IDENTIFICAR AÇÃO
            # ======================================

            codigo_historico = (
                linha[12:24].strip().upper()
            )

            nome_historico = (
                linha[27:39].strip()
            )

            especificacao = (
                linha[39:49].strip()
            )

            # Somente ações ON e PN
            if not especificacao.startswith(
                ("ON", "PN")
            ):
                total_ignorados += 1
                continue

            # Remover espaços do código histórico
            codigo_normalizado = re.sub(
                r"\s+",
                "",
                codigo_historico
            )

            # Separar prefixo e número da ação
            resultado = re.fullmatch(
                r"([A-Z]{2,6})(\d{1,2})",
                codigo_normalizado
            )

            if not resultado:
                total_ignorados += 1
                continue

            prefixo = resultado.group(1)
            numero_acao = resultado.group(2)

            # ======================================
            # 8. LOCALIZAR EMPRESA
            # ======================================

            empresa = None
            origem_identificacao = None

            # Primeiro procurar pelo código
            candidatas_codigo = (
                empresas_por_codigo.get(
                    prefixo,
                    []
                )
            )

            if len(candidatas_codigo) == 1:

                empresa = candidatas_codigo[0]
                origem_identificacao = "codigo"

            elif len(candidatas_codigo) > 1:

                total_ambiguos += 1
                total_ignorados += 1
                continue

            # Se não encontrou pelo código,
            # procurar pelo nome
            if empresa is None:

                nome_normalizado = normalizar_texto(
                    nome_historico
                )

                candidatas_nome = (
                    empresas_por_nome.get(
                        nome_normalizado,
                        []
                    )
                )

                if len(candidatas_nome) == 1:

                    empresa = candidatas_nome[0]
                    origem_identificacao = "nome"

                elif len(candidatas_nome) > 1:

                    total_ambiguos += 1
                    total_ignorados += 1
                    continue

            # Se não encontrou por nenhum método
            if empresa is None:

                total_nao_encontrados += 1
                total_ignorados += 1
                continue

            # Utilizar o código cadastrado
            codigo_empresa = empresa["Codigo"]

            # Montar código completo da ação
            codigo = (
                f"{codigo_empresa}{numero_acao}"
            )

            # Validar tamanho do campo
            if len(codigo) > 10:

                total_ignorados += 1
                continue

            # ======================================
            # 9. IDENTIFICAR DATA
            # ======================================

            data_pregao = datetime.strptime(
                linha[2:10],
                "%Y%m%d"
            ).date()

            chave = (
                data_pregao,
                codigo
            )

            # Evitar duplicados
            if chave in cotacoes_existentes:

                total_duplicados += 1
                continue

            # ======================================
            # 10. CONVERTER PREÇOS
            # ======================================

            abertura = converter_preco(
                linha[56:69]
            )

            alta = converter_preco(
                linha[69:82]
            )

            baixa = converter_preco(
                linha[82:95]
            )

            fechamento = converter_preco(
                linha[108:121]
            )

            # Volume financeiro
            volume_decimal = (
                Decimal(linha[170:188])
                / Decimal("100")
            )

            volume = int(
                volume_decimal.quantize(
                    Decimal("1"),
                    rounding=ROUND_HALF_UP
                )
            )

            # ======================================
            # 11. ADICIONAR REGISTRO
            # ======================================

            registros.append((
                data_pregao,
                codigo,
                abertura,
                alta,
                baixa,
                fechamento,
                volume
            ))

            cotacoes_existentes.add(chave)

            if origem_identificacao == "codigo":
                total_por_codigo += 1

            elif origem_identificacao == "nome":
                total_por_nome += 1

            # Inserir em lotes de 1000
            if len(registros) >= 1000:
                salvar_lote()

        # ==========================================
        # 12. SALVAR REGISTROS RESTANTES
        # ==========================================

        salvar_lote()

        conn.commit()

        # ==========================================
        # 13. RETORNO
        # ==========================================

        return {
            "status": "sucesso",
            "mensagem": "Importação concluída.",
            "ano": ano,
            "total_inseridos": total_inseridos,
            "total_duplicados": total_duplicados,
            "total_ignorados": total_ignorados,
            "total_por_codigo": total_por_codigo,
            "total_por_nome": total_por_nome,
            "total_nao_encontrados": total_nao_encontrados,
            "total_ambiguos": total_ambiguos
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()