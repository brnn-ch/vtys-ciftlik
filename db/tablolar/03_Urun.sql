CREATE TABLE Urun (
    UrunId     INT IDENTITY(1, 1) CONSTRAINT PK_Urun PRIMARY KEY,
    Ad         NVARCHAR(50) NOT NULL,
    Cesit      NVARCHAR(50) NOT NULL,
    Birim      VARCHAR(10)  NOT NULL
        CONSTRAINT CK_Urun_Birim CHECK (Birim IN ('kg', 'adet', 'demet')),
    BirimFiyat DECIMAL(10, 2) NOT NULL CONSTRAINT CK_Urun_BirimFiyat CHECK (BirimFiyat >= 0),
    CONSTRAINT UQ_Urun_Ad_Cesit UNIQUE (Ad, Cesit)
);
