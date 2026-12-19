-- Tables of the farm database. Running this file again drops and recreates
-- every table, so all data is lost.

DROP TABLE IF EXISTS SatisKalemi;
DROP TABLE IF EXISTS Satis;
DROP TABLE IF EXISTS Musteri;
DROP TABLE IF EXISTS Hasat;
DROP TABLE IF EXISTS Gubreleme;
DROP TABLE IF EXISTS Sulama;
DROP TABLE IF EXISTS Ekim;
DROP TABLE IF EXISTS Urun;
DROP TABLE IF EXISTS Parsel;
DROP TABLE IF EXISTS Sera;
GO

CREATE TABLE Sera (
    SeraId        INT IDENTITY(1, 1) CONSTRAINT PK_Sera PRIMARY KEY,
    Ad            NVARCHAR(50)  NOT NULL CONSTRAINT UQ_Sera_Ad UNIQUE,
    AlanM2        DECIMAL(10, 2) NOT NULL CONSTRAINT CK_Sera_AlanM2 CHECK (AlanM2 > 0),
    IsitmaVar     BIT NOT NULL CONSTRAINT DF_Sera_IsitmaVar DEFAULT 0,
    KurulusTarihi DATE NULL
);

-- SeraId is NULL for open-field plots.
CREATE TABLE Parsel (
    ParselId   INT IDENTITY(1, 1) CONSTRAINT PK_Parsel PRIMARY KEY,
    Ad         NVARCHAR(50)  NOT NULL CONSTRAINT UQ_Parsel_Ad UNIQUE,
    AlanM2     DECIMAL(10, 2) NOT NULL CONSTRAINT CK_Parsel_AlanM2 CHECK (AlanM2 > 0),
    ToprakTuru NVARCHAR(20)  NOT NULL
        CONSTRAINT CK_Parsel_ToprakTuru
        CHECK (ToprakTuru IN ('Tınlı', 'Killi', 'Kumlu', 'Humuslu')),
    SeraId     INT NULL CONSTRAINT FK_Parsel_Sera REFERENCES Sera (SeraId)
);

CREATE TABLE Urun (
    UrunId     INT IDENTITY(1, 1) CONSTRAINT PK_Urun PRIMARY KEY,
    Ad         NVARCHAR(50) NOT NULL,
    Cesit      NVARCHAR(50) NOT NULL,
    Birim      VARCHAR(10)  NOT NULL
        CONSTRAINT CK_Urun_Birim CHECK (Birim IN ('kg', 'adet', 'demet')),
    BirimFiyat DECIMAL(10, 2) NOT NULL CONSTRAINT CK_Urun_BirimFiyat CHECK (BirimFiyat >= 0),
    CONSTRAINT UQ_Urun_Ad_Cesit UNIQUE (Ad, Cesit)
);

CREATE TABLE Ekim (
    EkimId             INT IDENTITY(1, 1) CONSTRAINT PK_Ekim PRIMARY KEY,
    ParselId           INT NOT NULL CONSTRAINT FK_Ekim_Parsel REFERENCES Parsel (ParselId),
    UrunId             INT NOT NULL CONSTRAINT FK_Ekim_Urun REFERENCES Urun (UrunId),
    EkimTarihi         DATE NOT NULL,
    TahminiHasatTarihi DATE NOT NULL,
    TohumMaliyeti      DECIMAL(10, 2) NOT NULL
        CONSTRAINT DF_Ekim_TohumMaliyeti DEFAULT 0
        CONSTRAINT CK_Ekim_TohumMaliyeti CHECK (TohumMaliyeti >= 0),
    Durum              NVARCHAR(20) NOT NULL
        CONSTRAINT DF_Ekim_Durum DEFAULT 'Devam'
        CONSTRAINT CK_Ekim_Durum CHECK (Durum IN ('Devam', 'Hasat edildi', 'İptal')),
    CONSTRAINT CK_Ekim_Tarihler CHECK (TahminiHasatTarihi >= EkimTarihi)
);

CREATE TABLE Sulama (
    SulamaId INT IDENTITY(1, 1) CONSTRAINT PK_Sulama PRIMARY KEY,
    EkimId   INT NOT NULL CONSTRAINT FK_Sulama_Ekim REFERENCES Ekim (EkimId),
    Tarih    DATE NOT NULL,
    MiktarLt DECIMAL(10, 2) NOT NULL CONSTRAINT CK_Sulama_MiktarLt CHECK (MiktarLt > 0),
    Yontem   NVARCHAR(20) NOT NULL
        CONSTRAINT CK_Sulama_Yontem CHECK (Yontem IN ('Damla', 'Yağmurlama', 'Salma'))
);

CREATE TABLE Gubreleme (
    GubrelemeId INT IDENTITY(1, 1) CONSTRAINT PK_Gubreleme PRIMARY KEY,
    EkimId      INT NOT NULL CONSTRAINT FK_Gubreleme_Ekim REFERENCES Ekim (EkimId),
    Tarih       DATE NOT NULL,
    GubreAdi    NVARCHAR(50) NOT NULL,
    MiktarKg    DECIMAL(10, 2) NOT NULL CONSTRAINT CK_Gubreleme_MiktarKg CHECK (MiktarKg > 0),
    Maliyet     DECIMAL(10, 2) NOT NULL CONSTRAINT CK_Gubreleme_Maliyet CHECK (Maliyet >= 0)
);

-- Miktar is in the unit of the product (Urun.Birim).
CREATE TABLE Hasat (
    HasatId INT IDENTITY(1, 1) CONSTRAINT PK_Hasat PRIMARY KEY,
    EkimId  INT NOT NULL CONSTRAINT FK_Hasat_Ekim REFERENCES Ekim (EkimId),
    Tarih   DATE NOT NULL,
    Miktar  DECIMAL(10, 2) NOT NULL CONSTRAINT CK_Hasat_Miktar CHECK (Miktar > 0),
    Kalite  CHAR(1) NOT NULL CONSTRAINT CK_Hasat_Kalite CHECK (Kalite IN ('A', 'B', 'C'))
);

CREATE TABLE Musteri (
    MusteriId INT IDENTITY(1, 1) CONSTRAINT PK_Musteri PRIMARY KEY,
    Ad        NVARCHAR(100) NOT NULL,
    Tur       NVARCHAR(20)  NOT NULL
        CONSTRAINT CK_Musteri_Tur CHECK (Tur IN ('Bireysel', 'Market', 'Toptancı')),
    Telefon   VARCHAR(15)   NOT NULL CONSTRAINT UQ_Musteri_Telefon UNIQUE,
    Sehir     NVARCHAR(50)  NOT NULL
);

CREATE TABLE Satis (
    SatisId   INT IDENTITY(1, 1) CONSTRAINT PK_Satis PRIMARY KEY,
    MusteriId INT NOT NULL CONSTRAINT FK_Satis_Musteri REFERENCES Musteri (MusteriId),
    Tarih     DATE NOT NULL,
    OdemeTuru NVARCHAR(10) NOT NULL
        CONSTRAINT CK_Satis_OdemeTuru CHECK (OdemeTuru IN ('Nakit', 'Kart', 'Havale'))
);

-- Items belong to their sale, so they are deleted together with it.
-- The price is stored per item because list prices change over time.
CREATE TABLE SatisKalemi (
    SatisKalemiId INT IDENTITY(1, 1) CONSTRAINT PK_SatisKalemi PRIMARY KEY,
    SatisId       INT NOT NULL
        CONSTRAINT FK_SatisKalemi_Satis REFERENCES Satis (SatisId) ON DELETE CASCADE,
    UrunId        INT NOT NULL CONSTRAINT FK_SatisKalemi_Urun REFERENCES Urun (UrunId),
    Miktar        DECIMAL(10, 2) NOT NULL CONSTRAINT CK_SatisKalemi_Miktar CHECK (Miktar > 0),
    BirimFiyat    DECIMAL(10, 2) NOT NULL
        CONSTRAINT CK_SatisKalemi_BirimFiyat CHECK (BirimFiyat >= 0),
    CONSTRAINT UQ_SatisKalemi_Satis_Urun UNIQUE (SatisId, UrunId)
);

-- SQL Server does not index foreign key columns automatically. These columns
-- are used in almost every JOIN.
CREATE INDEX IX_Parsel_SeraId ON Parsel (SeraId);
CREATE INDEX IX_Ekim_ParselId ON Ekim (ParselId);
CREATE INDEX IX_Ekim_UrunId ON Ekim (UrunId);
CREATE INDEX IX_Sulama_EkimId ON Sulama (EkimId);
CREATE INDEX IX_Gubreleme_EkimId ON Gubreleme (EkimId);
CREATE INDEX IX_Hasat_EkimId ON Hasat (EkimId);
CREATE INDEX IX_Satis_MusteriId ON Satis (MusteriId);
CREATE INDEX IX_SatisKalemi_UrunId ON SatisKalemi (UrunId);
GO
