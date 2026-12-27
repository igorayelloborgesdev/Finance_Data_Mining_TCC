USE AssetsIndicators;
GO

CREATE TABLE dbo.SegmentoClassificacao (
    ID INT IDENTITY(1,1) PRIMARY KEY,  -- Chave primária autoincrementada
    Sigla VARCHAR(10) NOT NULL,        -- Sigla extraída dos parênteses
    Descritivo VARCHAR(255) NOT NULL   -- Texto após os parênteses
);

CREATE TABLE dbo.[SetorEconomico] (
    ID INT IDENTITY(1,1) PRIMARY KEY,  -- Chave primária autoincrementada
    Descritivo VARCHAR(255) NOT NULL   -- Nome do setor econômico
);

CREATE TABLE dbo.Subsetor (
    ID INT IDENTITY(1,1) PRIMARY KEY,  -- Chave primária autoincrementada
    Descritivo VARCHAR(255) NOT NULL   -- Nome do subsetor
);

CREATE TABLE dbo.Segmento (
    ID INT IDENTITY(1,1) PRIMARY KEY,  -- Chave primária autoincrementada
    Descritivo VARCHAR(255) NOT NULL   -- Nome do segmento
);

CREATE TABLE dbo.Empresa (
    ID INT IDENTITY(1,1) PRIMARY KEY,  -- Chave primária autoincrementada
    Nome VARCHAR(255) NOT NULL,         -- Nome da empresa
    Codigo VARCHAR(50) NOT NULL,        -- Código/Sigla da empresa
    
    -- Chaves estrangeiras
    SegmentoClassificacaoID INT NULL,   -- FK opcional (NÃO obrigatória)
    SetorEconomicoID INT NOT NULL,      -- FK obrigatória
    SubsetorID INT NOT NULL,            -- FK obrigatória
    SegmentoID INT NOT NULL,            -- FK obrigatória

    -- Definição das chaves estrangeiras
    CONSTRAINT FK_Empresa_SegmentoClassificacao FOREIGN KEY (SegmentoClassificacaoID) 
        REFERENCES dbo.SegmentoClassificacao(ID),
    
    CONSTRAINT FK_Empresa_SetorEconomico FOREIGN KEY (SetorEconomicoID) 
        REFERENCES dbo.SetorEconomico(ID),
    
    CONSTRAINT FK_Empresa_Subsetor FOREIGN KEY (SubsetorID) 
        REFERENCES dbo.Subsetor(ID),
    
    CONSTRAINT FK_Empresa_Segmento FOREIGN KEY (SegmentoID) 
        REFERENCES dbo.Segmento(ID)
);

CREATE TABLE CDI_Diario (
    Data DATE NOT NULL,
    Valor FLOAT NOT NULL,
    PRIMARY KEY (Data)
);

CREATE TABLE IBOV_Historico (
    Data DATE NOT NULL PRIMARY KEY,
    Abertura FLOAT NOT NULL,
    Alta FLOAT NOT NULL,
    Baixa FLOAT NOT NULL,
    Fechamento FLOAT NOT NULL,
    Volume BIGINT NOT NULL
);

CREATE TABLE Acao_Historico (
    Data DATE NOT NULL,
    Codigo VARCHAR(10) NOT NULL,
    Abertura FLOAT NOT NULL,
    Alta FLOAT NOT NULL,
    Baixa FLOAT NOT NULL,
    Fechamento FLOAT NOT NULL,
    Volume BIGINT NOT NULL,
    PRIMARY KEY (Data, Codigo) -- Permite várias ações diferentes na mesma data
);

USE AssetsIndicators;

CREATE TABLE dbo.Opcao_Historico (
    ID BIGINT IDENTITY(1,1) PRIMARY KEY,

    Data DATE NOT NULL,
    Codigo VARCHAR(20) NOT NULL,

    -- CALL ou PUT
    TipoOpcao VARCHAR(4) NOT NULL,

    -- Data de vencimento
    Vencimento DATE NULL,

    -- Preço de exercício
    PrecoExercicio DECIMAL(18,2) NULL,

    -- Cotações
    Abertura DECIMAL(18,2) NOT NULL,
    Alta DECIMAL(18,2) NOT NULL,
    Baixa DECIMAL(18,2) NOT NULL,
    Fechamento DECIMAL(18,2) NOT NULL,

    -- Negociação
    QuantidadeNegocios INT NOT NULL,
    QuantidadeNegociada BIGINT NOT NULL,
    VolumeFinanceiro DECIMAL(20,2) NOT NULL,

    -- Informações adicionais da B3
    CodigoBDI VARCHAR(2) NOT NULL,
    TipoMercado VARCHAR(3) NOT NULL,
    Especificacao VARCHAR(10) NULL,

    CONSTRAINT CK_Opcao_Historico_Tipo
        CHECK (TipoOpcao IN ('CALL', 'PUT')),

    CONSTRAINT UQ_Opcao_Historico
        UNIQUE (Data, Codigo, TipoMercado)
);

ALTER TABLE dbo.Opcao_Historico
ADD EmpresaID INT NULL;

ALTER TABLE dbo.Opcao_Historico
ADD CONSTRAINT FK_Opcao_Historico_Empresa
FOREIGN KEY (EmpresaID)
REFERENCES dbo.Empresa(ID);



CREATE TABLE dbo.ETF (
    ID INT IDENTITY(1,1) PRIMARY KEY,

    -- Identificação
    Codigo VARCHAR(20) NOT NULL,
    Nome VARCHAR(255) NOT NULL,

    -- Informações do fundo
    IndiceReferencia VARCHAR(100) NULL,
    Gestora VARCHAR(255) NULL,
    Administradora VARCHAR(255) NULL,
    CNPJ VARCHAR(18) NULL,

    -- Classificação
    TipoETF VARCHAR(50) NULL,
    Categoria VARCHAR(100) NULL,

    -- Informações adicionais
    TaxaAdministracao DECIMAL(10,6) NULL,
    DataInicio DATE NULL,
    ISIN VARCHAR(12) NULL,

    -- Controle
    Ativo BIT NOT NULL DEFAULT 1,

    CONSTRAINT UQ_ETF_Codigo UNIQUE (Codigo)
);

CREATE TABLE dbo.ETF_Historico (
    ID BIGINT IDENTITY(1,1) PRIMARY KEY,

    -- Relacionamento com ETF
    ETFID INT NOT NULL,

    -- Data da negociação
    Data DATE NOT NULL,

    -- Código negociado
    Codigo VARCHAR(20) NOT NULL,

    -- Cotações
    Abertura DECIMAL(18,2) NOT NULL,
    Alta DECIMAL(18,2) NOT NULL,
    Baixa DECIMAL(18,2) NOT NULL,
    Fechamento DECIMAL(18,2) NOT NULL,

    -- Informações adicionais de preços
    PrecoMedio DECIMAL(18,2) NULL,
    MelhorOfertaCompra DECIMAL(18,2) NULL,
    MelhorOfertaVenda DECIMAL(18,2) NULL,

    -- Negociação
    QuantidadeNegocios INT NOT NULL,
    QuantidadeNegociada BIGINT NOT NULL,
    VolumeFinanceiro DECIMAL(20,2) NOT NULL,

    -- Informações B3
    CodigoBDI VARCHAR(2) NOT NULL,
    TipoMercado VARCHAR(3) NOT NULL,
    Especificacao VARCHAR(10) NULL,
    ISIN VARCHAR(12) NULL,

    -- Relacionamento
    CONSTRAINT FK_ETF_Historico_ETF
        FOREIGN KEY (ETFID)
        REFERENCES dbo.ETF(ID),

    -- Evita duplicações
    CONSTRAINT UQ_ETF_Historico
        UNIQUE (Data, Codigo, TipoMercado)
);