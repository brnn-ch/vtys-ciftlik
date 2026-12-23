CREATE OR ALTER TRIGGER trg_Ekim_Stok
ON Ekim
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    IF UPDATE(UrunId) AND EXISTS (
        SELECT 1
        FROM vw_UrunStok AS s
        WHERE s.Stok < 0
          AND s.UrunId IN (SELECT UrunId FROM deleted)
    )
        THROW 50005, 'STOK_EKSI: Bu değişiklik stoğu eksiye düşürür.', 1;
END;
