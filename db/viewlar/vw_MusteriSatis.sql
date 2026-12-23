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
