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
