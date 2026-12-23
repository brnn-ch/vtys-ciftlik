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
