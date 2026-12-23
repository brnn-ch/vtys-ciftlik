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
