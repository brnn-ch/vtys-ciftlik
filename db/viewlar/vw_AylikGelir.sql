CREATE OR ALTER VIEW vw_AylikGelir AS
SELECT
    YEAR(s.Tarih) AS Yil,
    MONTH(s.Tarih) AS Ay,
    COUNT(DISTINCT s.SatisId) AS SatisSayisi,
    SUM(k.Miktar * k.BirimFiyat) AS Gelir
FROM Satis AS s
JOIN SatisKalemi AS k ON k.SatisId = s.SatisId
GROUP BY YEAR(s.Tarih), MONTH(s.Tarih);
