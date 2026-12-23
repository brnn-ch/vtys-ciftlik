CREATE OR ALTER PROCEDURE sp_SatisKalemiEkle
    @SatisId    INT,
    @UrunId     INT,
    @Miktar     DECIMAL(10, 2),
    @BirimFiyat DECIMAL(10, 2) = NULL
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @Stok DECIMAL(18, 2) =
        (SELECT Stok FROM vw_UrunStok WHERE UrunId = @UrunId);

    IF @Miktar > @Stok
    BEGIN
        DECLARE @Mesaj NVARCHAR(200) =
            CONCAT('STOK_YETERSIZ: Stokta yalnızca ', @Stok, ' var.');
        THROW 50001, @Mesaj, 1;
    END;

    INSERT INTO SatisKalemi (SatisId, UrunId, Miktar, BirimFiyat)
    VALUES (
        @SatisId,
        @UrunId,
        @Miktar,
        ISNULL(@BirimFiyat, (SELECT BirimFiyat FROM Urun WHERE UrunId = @UrunId))
    );

    SELECT CAST(SCOPE_IDENTITY() AS INT) AS SatisKalemiId;
END;
