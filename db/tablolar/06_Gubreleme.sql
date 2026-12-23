CREATE TABLE Gubreleme (
    GubrelemeId INT IDENTITY(1, 1) CONSTRAINT PK_Gubreleme PRIMARY KEY,
    EkimId      INT NOT NULL CONSTRAINT FK_Gubreleme_Ekim REFERENCES Ekim (EkimId),
    Tarih       DATE NOT NULL,
    GubreAdi    NVARCHAR(50) NOT NULL,
    MiktarKg    DECIMAL(10, 2) NOT NULL CONSTRAINT CK_Gubreleme_MiktarKg CHECK (MiktarKg > 0),
    Maliyet     DECIMAL(10, 2) NOT NULL CONSTRAINT CK_Gubreleme_Maliyet CHECK (Maliyet >= 0)
);

CREATE INDEX IX_Gubreleme_EkimId ON Gubreleme (EkimId);
