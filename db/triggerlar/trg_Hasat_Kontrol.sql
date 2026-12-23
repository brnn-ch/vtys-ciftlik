CREATE OR ALTER TRIGGER trg_Hasat_Kontrol
ON Hasat
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1
        FROM inserted AS i
        JOIN Ekim AS e ON e.EkimId = i.EkimId
        WHERE e.Durum = 'İptal'
    )
        THROW 50002, 'IPTAL_EKIM: İptal edilmiş ekime hasat girilemez.', 1;

    IF EXISTS (
        SELECT 1
        FROM inserted AS i
        JOIN Ekim AS e ON e.EkimId = i.EkimId
        WHERE i.Tarih < e.EkimTarihi
    )
        THROW 50003, 'HASAT_TARIHI: Hasat tarihi ekim tarihinden önce olamaz.', 1;

    IF EXISTS (
        SELECT 1
        FROM vw_UrunStok AS s
        WHERE s.Stok < 0
          AND s.UrunId IN (
              SELECT e.UrunId
              FROM Ekim AS e
              WHERE e.EkimId IN (SELECT EkimId FROM deleted
                                 UNION SELECT EkimId FROM inserted)
          )
    )
        THROW 50005, 'STOK_EKSI: Bu değişiklik stoğu eksiye düşürür.', 1;
END;
