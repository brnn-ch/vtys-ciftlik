CREATE TABLE Musteri (
    MusteriId INT IDENTITY(1, 1) CONSTRAINT PK_Musteri PRIMARY KEY,
    Ad        NVARCHAR(100) NOT NULL,
    Tur       NVARCHAR(20)  NOT NULL
        CONSTRAINT CK_Musteri_Tur CHECK (Tur IN ('Bireysel', 'Market', 'Toptancı')),
    Telefon   VARCHAR(15)   NOT NULL CONSTRAINT UQ_Musteri_Telefon UNIQUE,
    Sehir     NVARCHAR(50)  NOT NULL
);
