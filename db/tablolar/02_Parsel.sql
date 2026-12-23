CREATE TABLE Parsel (
    ParselId   INT IDENTITY(1, 1) CONSTRAINT PK_Parsel PRIMARY KEY,
    Ad         NVARCHAR(50)  NOT NULL CONSTRAINT UQ_Parsel_Ad UNIQUE,
    AlanM2     DECIMAL(10, 2) NOT NULL CONSTRAINT CK_Parsel_AlanM2 CHECK (AlanM2 > 0),
    ToprakTuru NVARCHAR(20)  NOT NULL
        CONSTRAINT CK_Parsel_ToprakTuru
        CHECK (ToprakTuru IN ('Tınlı', 'Killi', 'Kumlu', 'Humuslu')),
    SeraId     INT NULL CONSTRAINT FK_Parsel_Sera REFERENCES Sera (SeraId)
);

CREATE INDEX IX_Parsel_SeraId ON Parsel (SeraId);
