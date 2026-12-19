-- Demo script for SSMS: the views, procedures and triggers of db/03_objects.sql.
-- Select the ciftlik database first. Each block can be run on its own
-- (select it and press F5). Blocks that change data run inside a transaction
-- and roll back at the end, so the sample data stays the same.
-- init_db does not run this file: it only reads the .sql files directly in db/.
-- To see the query behind a view: EXEC sp_helptext 'vw_ParselVerim';


-- 1. Views

-- Harvest per plot and product, and yield per square metre.
SELECT ParselAdi, SeraAdi, UrunAdi, EkimSayisi, ToplamHasat, Birim, VerimM2
FROM vw_ParselVerim
ORDER BY ParselAdi, VerimM2 DESC;
GO

-- Revenue, seed and fertiliser cost, and profit per product.
SELECT UrunAdi, Cesit, Gelir, TohumMaliyeti, GubreMaliyeti, ToplamMaliyet, Kar
FROM vw_UrunGelirMaliyet
ORDER BY Kar DESC;
GO

-- Sales per customer. Customers without sales are listed with zero.
SELECT MusteriAdi, Tur, Sehir, SatisSayisi, ToplamTutar, SonSatis
FROM vw_MusteriSatis
ORDER BY ToplamTutar DESC;
GO

-- Revenue per month.
SELECT Yil, Ay, SatisSayisi, Gelir
FROM vw_AylikGelir
ORDER BY Yil, Ay;
GO

-- Water per square metre next to yield per square metre.
SELECT ParselAdi, UrunAdi, Durum, SulamaLtM2, VerimM2, Birim
FROM vw_SulamaVerim
ORDER BY UrunAdi, SulamaLtM2 DESC;
GO

-- Best sellers, ranked by revenue.
SELECT Sira, UrunAdi, Cesit, SatisSayisi, SatilanMiktar, Birim, Gelir
FROM vw_EnCokSatanUrun
ORDER BY Sira;
GO

-- Stock: everything harvested minus everything sold.
SELECT UrunAdi, Cesit, HasatMiktari, SatilanMiktar, Stok, Birim
FROM vw_UrunStok
ORDER BY UrunAdi, Cesit;
GO


-- 2. Procedures

-- Sales per product in the last three months of the sample data.
DECLARE @Bitis DATE = (SELECT MAX(Tarih) FROM Satis);
DECLARE @Baslangic DATE = DATEADD(MONTH, -3, @Bitis);
EXEC sp_TarihAraligiRaporu @Baslangic, @Bitis;
GO

-- Reversed dates are refused by the procedure.
BEGIN TRY
    EXEC sp_TarihAraligiRaporu '2025-02-01', '2025-01-01';
END TRY
BEGIN CATCH
    SELECT ERROR_NUMBER() AS HataNo, ERROR_MESSAGE() AS Mesaj;
END CATCH;
GO

-- Adds one unit to a sale at the list price; the stock goes down by one.
BEGIN TRAN;
DECLARE @UrunId INT =
    (SELECT TOP 1 UrunId FROM vw_UrunStok WHERE Stok >= 1 ORDER BY UrunId);
DECLARE @SatisId INT = (
    SELECT TOP 1 SatisId FROM Satis
    WHERE SatisId NOT IN (SELECT SatisId FROM SatisKalemi WHERE UrunId = @UrunId)
    ORDER BY SatisId
);
SELECT 'Önce' AS Durum, UrunAdi, Stok FROM vw_UrunStok WHERE UrunId = @UrunId;
EXEC sp_SatisKalemiEkle @SatisId, @UrunId, 1;
SELECT 'Sonra' AS Durum, UrunAdi, Stok FROM vw_UrunStok WHERE UrunId = @UrunId;
ROLLBACK;
GO

-- Asking for more than the stock is refused before anything is written.
BEGIN TRAN;
BEGIN TRY
    DECLARE @UrunId INT, @Stok DECIMAL(18, 2);
    SELECT TOP 1 @UrunId = UrunId, @Stok = Stok FROM vw_UrunStok ORDER BY UrunId;
    DECLARE @SatisId INT = (
        SELECT TOP 1 SatisId FROM Satis
        WHERE SatisId NOT IN (SELECT SatisId FROM SatisKalemi WHERE UrunId = @UrunId)
        ORDER BY SatisId
    );
    DECLARE @Miktar DECIMAL(10, 2) = @Stok + 1;
    EXEC sp_SatisKalemiEkle @SatisId, @UrunId, @Miktar;
END TRY
BEGIN CATCH
    SELECT ERROR_NUMBER() AS HataNo, ERROR_MESSAGE() AS Mesaj;
END CATCH;
IF @@TRANCOUNT > 0 ROLLBACK;
GO


-- 3. Triggers
-- Each block tries a change that breaks a rule and shows the error.

-- trg_SatisKalemi_Stok: a plain INSERT (without the procedure) beyond stock.
BEGIN TRAN;
BEGIN TRY
    DECLARE @UrunId INT, @Stok DECIMAL(18, 2);
    SELECT TOP 1 @UrunId = UrunId, @Stok = Stok FROM vw_UrunStok ORDER BY UrunId;
    DECLARE @SatisId INT = (
        SELECT TOP 1 SatisId FROM Satis
        WHERE SatisId NOT IN (SELECT SatisId FROM SatisKalemi WHERE UrunId = @UrunId)
        ORDER BY SatisId
    );
    INSERT INTO SatisKalemi (SatisId, UrunId, Miktar, BirimFiyat)
    VALUES (@SatisId, @UrunId, @Stok + 1, 10);
END TRY
BEGIN CATCH
    SELECT ERROR_NUMBER() AS HataNo, ERROR_MESSAGE() AS Mesaj;
END CATCH;
IF @@TRANCOUNT > 0 ROLLBACK;
GO

-- trg_Hasat_Kontrol: a harvest for a cancelled sowing.
BEGIN TRAN;
BEGIN TRY
    DECLARE @EkimId INT =
        (SELECT TOP 1 EkimId FROM Ekim WHERE Durum = 'İptal' ORDER BY EkimId);
    INSERT INTO Hasat (EkimId, Tarih, Miktar, Kalite)
    VALUES (@EkimId, GETDATE(), 5, 'A');
END TRY
BEGIN CATCH
    SELECT ERROR_NUMBER() AS HataNo, ERROR_MESSAGE() AS Mesaj;
END CATCH;
IF @@TRANCOUNT > 0 ROLLBACK;
GO

-- trg_Hasat_Kontrol: a harvest dated before its sowing.
BEGIN TRAN;
BEGIN TRY
    DECLARE @EkimId INT, @EkimTarihi DATE;
    SELECT TOP 1 @EkimId = EkimId, @EkimTarihi = EkimTarihi
    FROM Ekim WHERE Durum = 'Devam' ORDER BY EkimId;
    INSERT INTO Hasat (EkimId, Tarih, Miktar, Kalite)
    VALUES (@EkimId, DATEADD(DAY, -1, @EkimTarihi), 5, 'A');
END TRY
BEGIN CATCH
    SELECT ERROR_NUMBER() AS HataNo, ERROR_MESSAGE() AS Mesaj;
END CATCH;
IF @@TRANCOUNT > 0 ROLLBACK;
GO

-- trg_Hasat_Kontrol: deleting a harvest that has already been sold.
BEGIN TRAN;
BEGIN TRY
    DECLARE @HasatId INT = (
        SELECT TOP 1 h.HasatId
        FROM Hasat AS h
        JOIN Ekim AS e ON e.EkimId = h.EkimId
        JOIN vw_UrunStok AS s ON s.UrunId = e.UrunId
        WHERE s.Stok < h.Miktar
        ORDER BY h.HasatId
    );
    DELETE FROM Hasat WHERE HasatId = @HasatId;
END TRY
BEGIN CATCH
    SELECT ERROR_NUMBER() AS HataNo, ERROR_MESSAGE() AS Mesaj;
END CATCH;
IF @@TRANCOUNT > 0 ROLLBACK;
GO

-- trg_Ekim_Stok: moving a sold harvest to another product.
BEGIN TRAN;
BEGIN TRY
    DECLARE @EkimId INT = (
        SELECT TOP 1 e.EkimId
        FROM Hasat AS h
        JOIN Ekim AS e ON e.EkimId = h.EkimId
        JOIN vw_UrunStok AS s ON s.UrunId = e.UrunId
        WHERE s.Stok < h.Miktar
        ORDER BY h.HasatId
    );
    UPDATE Ekim
    SET UrunId = (SELECT TOP 1 UrunId FROM Urun
                  WHERE UrunId <> (SELECT UrunId FROM Ekim WHERE EkimId = @EkimId))
    WHERE EkimId = @EkimId;
END TRY
BEGIN CATCH
    SELECT ERROR_NUMBER() AS HataNo, ERROR_MESSAGE() AS Mesaj;
END CATCH;
IF @@TRANCOUNT > 0 ROLLBACK;
GO
