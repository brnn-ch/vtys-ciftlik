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
