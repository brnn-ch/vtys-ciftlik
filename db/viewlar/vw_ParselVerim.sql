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
