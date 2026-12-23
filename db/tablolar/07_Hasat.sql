CREATE TABLE Hasat (
    HasatId INT IDENTITY(1, 1) CONSTRAINT PK_Hasat PRIMARY KEY,
    EkimId  INT NOT NULL CONSTRAINT FK_Hasat_Ekim REFERENCES Ekim (EkimId),
    Tarih   DATE NOT NULL,
    Miktar  DECIMAL(10, 2) NOT NULL CONSTRAINT CK_Hasat_Miktar CHECK (Miktar > 0),
    Kalite  CHAR(1) NOT NULL CONSTRAINT CK_Hasat_Kalite CHECK (Kalite IN ('A', 'B', 'C'))
);

CREATE INDEX IX_Hasat_EkimId ON Hasat (EkimId);
