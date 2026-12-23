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
