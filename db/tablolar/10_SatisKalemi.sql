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

CREATE INDEX IX_SatisKalemi_UrunId ON SatisKalemi (UrunId);
