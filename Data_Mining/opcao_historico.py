import re
import unicodedata

from datetime import datetime, date
from decimal import Decimal

from database import get_connection


def normalizar_texto(texto):
    """
    Normaliza textos para comparação.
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


def converter_preco(valor):
    """
    Converte valores monetários do COTAHIST.

    Exemplo:
    0000000001250 -> 12.50
    """

    return Decimal(valor.strip()) / Decimal("100")


def converter_data(valor):
    """
    Converte AAAAMMDD para date.
    Retorna None para datas zeradas.
    """

    valor = valor.strip()

    if not valor or valor == "00000000":
        return None

    return datetime.strptime(
        valor,
        "%Y%m%d"
    ).date()


def importar_opcoes_cotahist(arquivo):
    """
    Importa opções históricas da B3.

    Regras:
    - Importar CALL e PUT.
    - Evitar registros duplicados.
    - Identificar empresas cadastradas.
    - Permitir EmpresaID NULL.
    - Inserir registros em lotes.
    """

    conn = get_connection()

    total_inseridos = 0
    total_duplicados = 0
    total_ignorados = 0

    total_call = 0
    total_put = 0

    total_por_codigo = 0
    total_por_nome = 0
    total_sem_empresa = 0
    total_ambiguos = 0

    try:
        cursor = conn.cursor()

        # ==========================================
        # 1. CARREGAR EMPRESAS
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
        # 2. IDENTIFICAR ANO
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
        # 3. CARREGAR OPÇÕES EXISTENTES
        # ==========================================

        cursor.execute("""
            SELECT
                Data,
                Codigo,
                TipoMercado
            FROM dbo.Opcao_Historico
            WHERE Data >= ?
              AND Data < ?
        """, (
            date(ano, 1, 1),
            date(ano + 1, 1, 1)
        ))

        opcoes_existentes = {
            (
                row[0],
                str(row[1]).strip().upper(),
                str(row[2]).strip()
            )
            for row in cursor.fetchall()
        }

        # ==========================================
        # 4. SQL DE INSERÇÃO
        # ==========================================

        sql = """
            INSERT INTO dbo.Opcao_Historico (
                Data,
                Codigo,
                TipoOpcao,
                Vencimento,
                PrecoExercicio,
                Abertura,
                Alta,
                Baixa,
                Fechamento,
                QuantidadeNegocios,
                QuantidadeNegociada,
                VolumeFinanceiro,
                CodigoBDI,
                TipoMercado,
                Especificacao,
                EmpresaID
            )
            VALUES (
                ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?, ?
            )
        """

        registros = []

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
        # 5. PERCORRER ARQUIVO
        # ==========================================

        for numero_linha, linha_bytes in enumerate(
            arquivo,
            start=2
        ):

            linha = linha_bytes.decode(
                "latin-1"
            ).rstrip("\r\n")

            if linha[:2] != "01":
                continue

            if len(linha) != 245:
                raise ValueError(
                    f"Linha {numero_linha}: "
                    "tamanho inválido."
                )

            # ======================================
            # 6. IDENTIFICAR TIPO DE OPÇÃO
            # ======================================

            tipo_mercado = linha[24:27]

            if tipo_mercado == "070":
                tipo_opcao = "CALL"

            elif tipo_mercado == "080":
                tipo_opcao = "PUT"

            else:
                continue

            # ======================================
            # 7. EXTRAIR INFORMAÇÕES
            # ======================================

            data_pregao = converter_data(
                linha[2:10]
            )

            codigo_bdi = linha[10:12]

            codigo = linha[12:24].strip().upper()

            nome_historico = linha[27:39].strip()

            especificacao = linha[39:49].strip()

            vencimento = converter_data(
                linha[202:210]
            )

            preco_exercicio = converter_preco(
                linha[188:201]
            )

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

            quantidade_negocios = int(
                linha[147:152]
            )

            quantidade_negociada = int(
                linha[152:170]
            )

            volume_financeiro = converter_preco(
                linha[170:188]
            )

            if not data_pregao or not codigo:
                total_ignorados += 1
                continue

            # ======================================
            # 8. VERIFICAR DUPLICIDADE
            # ======================================

            chave = (
                data_pregao,
                codigo,
                tipo_mercado
            )

            if chave in opcoes_existentes:

                total_duplicados += 1
                continue

            # ======================================
            # 9. IDENTIFICAR EMPRESA
            # ======================================

            empresa = None
            origem_identificacao = None

            # O código da opção pode ser diferente
            # do código da empresa.
            #
            # Somente utilizar correspondência
            # direta quando o código completo
            # estiver cadastrado em Empresa.

            candidatas_codigo = (
                empresas_por_codigo.get(
                    codigo,
                    []
                )
            )

            if len(candidatas_codigo) == 1:

                empresa = candidatas_codigo[0]
                origem_identificacao = "codigo"

            elif len(candidatas_codigo) > 1:

                total_ambiguos += 1

            # Procurar pelo nome se não encontrou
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

            if empresa is None:

                empresa_id = None
                total_sem_empresa += 1

            else:

                empresa_id = empresa["ID"]

                if origem_identificacao == "codigo":
                    total_por_codigo += 1

                elif origem_identificacao == "nome":
                    total_por_nome += 1

            # ======================================
            # 10. ADICIONAR REGISTRO
            # ======================================

            registros.append((
                data_pregao,
                codigo,
                tipo_opcao,
                vencimento,
                preco_exercicio,
                abertura,
                alta,
                baixa,
                fechamento,
                quantidade_negocios,
                quantidade_negociada,
                volume_financeiro,
                codigo_bdi,
                tipo_mercado,
                especificacao,
                empresa_id
            ))

            opcoes_existentes.add(chave)

            if tipo_opcao == "CALL":
                total_call += 1

            else:
                total_put += 1

            # Inserção em lotes
            if len(registros) >= 1000:
                salvar_lote()

        # ==========================================
        # 11. SALVAR REGISTROS RESTANTES
        # ==========================================

        salvar_lote()

        conn.commit()

        # ==========================================
        # 12. RETORNO
        # ==========================================

        return {
            "status": "sucesso",
            "mensagem": "Importação das opções concluída.",
            "ano": ano,
            "total_inseridos": total_inseridos,
            "total_duplicados": total_duplicados,
            "total_ignorados": total_ignorados,
            "total_call": total_call,
            "total_put": total_put,
            "total_por_codigo": total_por_codigo,
            "total_por_nome": total_por_nome,
            "total_sem_empresa": total_sem_empresa,
            "total_ambiguos": total_ambiguos
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()