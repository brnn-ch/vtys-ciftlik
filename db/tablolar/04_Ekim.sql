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

CREATE INDEX IX_Ekim_ParselId ON Ekim (ParselId);
CREATE INDEX IX_Ekim_UrunId ON Ekim (UrunId);
