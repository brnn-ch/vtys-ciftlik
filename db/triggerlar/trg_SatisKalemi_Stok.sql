CREATE OR ALTER TRIGGER trg_SatisKalemi_Stok
ON SatisKalemi
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1
        FROM vw_UrunStok AS s
        WHERE s.Stok < 0
          AND s.UrunId IN (SELECT UrunId FROM inserted)
    )
        THROW 50001, 'STOK_YETERSIZ: Satılan miktar stoktan fazla.', 1;
END;
