CREATE TABLE Satis (
    SatisId   INT IDENTITY(1, 1) CONSTRAINT PK_Satis PRIMARY KEY,
    MusteriId INT NOT NULL CONSTRAINT FK_Satis_Musteri REFERENCES Musteri (MusteriId),
    Tarih     DATE NOT NULL,
    OdemeTuru NVARCHAR(10) NOT NULL
        CONSTRAINT CK_Satis_OdemeTuru CHECK (OdemeTuru IN ('Nakit', 'Kart', 'Havale'))
);

CREATE INDEX IX_Satis_MusteriId ON Satis (MusteriId);
