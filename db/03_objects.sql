-- Views, stored procedures and triggers. They run after the tables and the
-- sample data. CREATE OR ALTER lets this file run again without errors.
-- Views cannot use ORDER BY, so the queries that read them sort the rows.

-- Stock is not stored in a column: it is everything harvested minus
-- everything sold. Units follow Urun.Birim.
CREATE OR ALTER VIEW vw_UrunStok AS
SELECT
    u.UrunId,
    u.Ad AS UrunAdi,
    u.Cesit,
    u.Birim,
    ISNULL(hasat.Toplam, 0) AS HasatMiktari,
    ISNULL(satis.Toplam, 0) AS SatilanMiktar,
    ISNULL(hasat.Toplam, 0) - ISNULL(satis.Toplam, 0) AS Stok
FROM Urun AS u
LEFT JOIN (
    SELECT e.UrunId, SUM(h.Miktar) AS Toplam
    FROM Hasat AS h
    JOIN Ekim AS e ON e.EkimId = h.EkimId
    GROUP BY e.UrunId
) AS hasat ON hasat.UrunId = u.UrunId
LEFT JOIN (
    SELECT UrunId, SUM(Miktar) AS Toplam
    FROM SatisKalemi
    GROUP BY UrunId
) AS satis ON satis.UrunId = u.UrunId;
GO

-- Harvest per plot and product. Products use different units (kg, adet,
-- demet), so the totals are kept apart per product instead of added up.
CREATE OR ALTER VIEW vw_ParselVerim AS
SELECT
    p.ParselId,
    p.Ad AS ParselAdi,
    ISNULL(s.Ad, 'Açık alan') AS SeraAdi,
    p.AlanM2,
    u.UrunId,
    u.Ad AS UrunAdi,
    u.Birim,
    COUNT(DISTINCT e.EkimId) AS EkimSayisi,
    SUM(h.Miktar) AS ToplamHasat,
    CAST(SUM(h.Miktar) / p.AlanM2 AS DECIMAL(12, 2)) AS VerimM2
FROM Parsel AS p
LEFT JOIN Sera AS s ON s.SeraId = p.SeraId
JOIN Ekim AS e ON e.ParselId = p.ParselId
JOIN Urun AS u ON u.UrunId = e.UrunId
JOIN Hasat AS h ON h.EkimId = e.EkimId
GROUP BY p.ParselId, p.Ad, s.Ad, p.AlanM2, u.UrunId, u.Ad, u.Birim;
GO

-- Revenue, costs and profit per product. Each total is summed in its own
-- subquery: joining sales and costs directly would repeat rows and inflate
-- the sums. The sums are cast to a fixed size: SUM gives DECIMAL(38, x), and
-- subtracting two of those makes SQL Server cut the result to 2 decimals.
CREATE OR ALTER VIEW vw_UrunGelirMaliyet AS
SELECT
    u.UrunId,
    u.Ad AS UrunAdi,
    u.Cesit,
    ISNULL(gelir.Toplam, 0) AS Gelir,
    ISNULL(tohum.Toplam, 0) AS TohumMaliyeti,
    ISNULL(gubre.Toplam, 0) AS GubreMaliyeti,
    ISNULL(tohum.Toplam, 0) + ISNULL(gubre.Toplam, 0) AS ToplamMaliyet,
    ISNULL(gelir.Toplam, 0) - ISNULL(tohum.Toplam, 0) - ISNULL(gubre.Toplam, 0)
        AS Kar
FROM Urun AS u
LEFT JOIN (
    SELECT UrunId, CAST(SUM(Miktar * BirimFiyat) AS DECIMAL(18, 4)) AS Toplam
    FROM SatisKalemi
    GROUP BY UrunId
) AS gelir ON gelir.UrunId = u.UrunId
LEFT JOIN (
    SELECT UrunId, CAST(SUM(TohumMaliyeti) AS DECIMAL(18, 2)) AS Toplam
    FROM Ekim
    GROUP BY UrunId
) AS tohum ON tohum.UrunId = u.UrunId
LEFT JOIN (
    SELECT e.UrunId, CAST(SUM(g.Maliyet) AS DECIMAL(18, 2)) AS Toplam
    FROM Gubreleme AS g
    JOIN Ekim AS e ON e.EkimId = g.EkimId
    GROUP BY e.UrunId
) AS gubre ON gubre.UrunId = u.UrunId;
GO

-- Customers without sales are listed too, with zero totals.
CREATE OR ALTER VIEW vw_MusteriSatis AS
SELECT
    m.MusteriId,
    m.Ad AS MusteriAdi,
    m.Tur,
    m.Sehir,
    COUNT(DISTINCT s.SatisId) AS SatisSayisi,
    ISNULL(SUM(k.Miktar * k.BirimFiyat), 0) AS ToplamTutar,
    MAX(s.Tarih) AS SonSatis
FROM Musteri AS m
LEFT JOIN Satis AS s ON s.MusteriId = m.MusteriId
LEFT JOIN SatisKalemi AS k ON k.SatisId = s.SatisId
GROUP BY m.MusteriId, m.Ad, m.Tur, m.Sehir;
GO

CREATE OR ALTER VIEW vw_AylikGelir AS
SELECT
    YEAR(s.Tarih) AS Yil,
    MONTH(s.Tarih) AS Ay,
    COUNT(DISTINCT s.SatisId) AS SatisSayisi,
    SUM(k.Miktar * k.BirimFiyat) AS Gelir
FROM Satis AS s
JOIN SatisKalemi AS k ON k.SatisId = s.SatisId
GROUP BY YEAR(s.Tarih), MONTH(s.Tarih);
GO

-- Water used and harvest per plot area, for every sowing that has a harvest.
CREATE OR ALTER VIEW vw_SulamaVerim AS
SELECT
    e.EkimId,
    p.Ad AS ParselAdi,
    u.Ad AS UrunAdi,
    u.Birim,
    e.Durum,
    p.AlanM2,
    ISNULL(su.Toplam, 0) AS SulamaLt,
    CAST(ISNULL(su.Toplam, 0) / p.AlanM2 AS DECIMAL(12, 2)) AS SulamaLtM2,
    h.Toplam AS HasatMiktari,
    CAST(h.Toplam / p.AlanM2 AS DECIMAL(12, 2)) AS VerimM2
FROM Ekim AS e
JOIN Parsel AS p ON p.ParselId = e.ParselId
JOIN Urun AS u ON u.UrunId = e.UrunId
JOIN (
    SELECT EkimId, SUM(Miktar) AS Toplam FROM Hasat GROUP BY EkimId
) AS h ON h.EkimId = e.EkimId
LEFT JOIN (
    SELECT EkimId, SUM(MiktarLt) AS Toplam FROM Sulama GROUP BY EkimId
) AS su ON su.EkimId = e.EkimId;
GO

-- Products ranked by revenue. Ranking by quantity would compare kg with adet.
CREATE OR ALTER VIEW vw_EnCokSatanUrun AS
SELECT
    u.UrunId,
    u.Ad AS UrunAdi,
    u.Cesit,
    u.Birim,
    COUNT(DISTINCT k.SatisId) AS SatisSayisi,
    SUM(k.Miktar) AS SatilanMiktar,
    SUM(k.Miktar * k.BirimFiyat) AS Gelir,
    RANK() OVER (ORDER BY SUM(k.Miktar * k.BirimFiyat) DESC) AS Sira
FROM Urun AS u
JOIN SatisKalemi AS k ON k.UrunId = u.UrunId
GROUP BY u.UrunId, u.Ad, u.Cesit, u.Birim;
GO

-- Error numbers 50001-50099 are this project's own. Each message starts with
-- a code that the app turns into a Turkish message (app/crud.py).

-- Adds an item to a sale after checking the stock. The price is the product's
-- list price unless one is given. The stock trigger below checks again, so
-- two sales that run at the same time cannot both use the last stock.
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

    -- OUTPUT INSERTED is not allowed on a table with triggers. SCOPE_IDENTITY
    -- gives the id made by this procedure, not one made inside a trigger.
    SELECT CAST(SCOPE_IDENTITY() AS INT) AS SatisKalemiId;
END;
GO

-- Sales per product between two dates, both days included.
CREATE OR ALTER PROCEDURE sp_TarihAraligiRaporu
    @Baslangic DATE,
    @Bitis     DATE
AS
BEGIN
    SET NOCOUNT ON;

    IF @Bitis < @Baslangic
        THROW 50004, 'TARIH_ARALIGI: Bitiş tarihi başlangıçtan önce.', 1;

    SELECT
        u.UrunId,
        u.Ad AS UrunAdi,
        u.Cesit,
        u.Birim,
        COUNT(DISTINCT s.SatisId) AS SatisSayisi,
        SUM(k.Miktar) AS SatilanMiktar,
        SUM(k.Miktar * k.BirimFiyat) AS Gelir
    FROM Satis AS s
    JOIN SatisKalemi AS k ON k.SatisId = s.SatisId
    JOIN Urun AS u ON u.UrunId = k.UrunId
    WHERE s.Tarih BETWEEN @Baslangic AND @Bitis
    GROUP BY u.UrunId, u.Ad, u.Cesit, u.Birim
    ORDER BY Gelir DESC;
END;
GO

-- Stops any sale that would take a product's stock below zero, whether the
-- item is added by the procedure, by the edit form or by hand. An error in a
-- trigger rolls back the whole transaction, so the item is not saved.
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
GO

-- A harvest must belong to a sowing that was not cancelled and cannot be
-- dated before the sowing. A CHECK constraint cannot look at another table,
-- so a trigger does this. Deleting or lowering a harvest must not leave less
-- stock than what was already sold.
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

    -- deleted holds the old rows of an UPDATE or DELETE. An UPDATE can also
    -- move a harvest to another sowing, so both old and new rows count.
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
GO

-- Changing the product of a sowing moves its harvest to the other product,
-- which can leave the old product with less stock than it sold.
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
GO
