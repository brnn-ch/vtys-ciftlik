CREATE TABLE Sulama (
    SulamaId INT IDENTITY(1, 1) CONSTRAINT PK_Sulama PRIMARY KEY,
    EkimId   INT NOT NULL CONSTRAINT FK_Sulama_Ekim REFERENCES Ekim (EkimId),
    Tarih    DATE NOT NULL,
    MiktarLt DECIMAL(10, 2) NOT NULL CONSTRAINT CK_Sulama_MiktarLt CHECK (MiktarLt > 0),
    Yontem   NVARCHAR(20) NOT NULL
        CONSTRAINT CK_Sulama_Yontem CHECK (Yontem IN ('Damla', 'Yağmurlama', 'Salma'))
);

CREATE INDEX IX_Sulama_EkimId ON Sulama (EkimId);
