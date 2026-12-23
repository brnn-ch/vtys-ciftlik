# AgroKayıt

Sera ve tarla üretimini takip eden bir veri tabanı ve web arayüzü. Parsel, ekim, sulama, gübreleme, hasat ve satış kayıtları SQL Server'da tutulur, Flask arayüzünden eklenir, düzenlenir ve silinir. Veri Tabanı Yönetim Sistemleri dersi projesi.

## Gereksinimler

- Windows
- SQL Server Express (2019 ya da sonrası, `.\SQLEXPRESS` örneği)
- [ODBC Driver 18 for SQL Server](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server)
- Python 3.13
- SSMS (yalnızca sorguları göstermek için)

## Kurulum

Komutlar proje klasöründe, PowerShell'de çalıştırılır.

**1. SQL Server'da SQL girişini aç.** Uygulama ayrı ve sınırlı yetkili bir SQL kullanıcısıyla bağlanır, bunun için sunucu hem Windows hem SQL girişini kabul etmeli. SSMS'te sunucuya sağ tıkla, **Properties > Security > SQL Server and Windows Authentication mode** seç. Sonra sunucuya sağ tıklayıp **Restart** de.

**2. Python ortamı:**

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**3. Ayar dosyası:**

```powershell
Copy-Item .env.example .env
```

`.env` içinde `DB_SERVER` ve `DB_NAME` değerlerini kontrol et. Diğer değerleri sonraki adımlar doldurur.

**4. Veri tabanını kur.** Veri tabanını oluşturur, `db/` içindeki SQL dosyalarını sırayla çalıştırır: tablolar, örnek veri, view, procedure, trigger ve uygulama rolü. Windows hesabınla bağlanır. Tekrar çalıştırırsan tablolar silinip yeniden kurulur.

```powershell
python -m scripts.init_db
```

**5. Uygulamanın veri tabanı kullanıcısını oluştur.** `ciftlik_app` girişini rastgele bir parolayla oluşturur ve `.env`'i bu kullanıcıya geçirir. Parola ekrana yazılmaz.

```powershell
python -m scripts.create_app_user
```

**6. Yönetici hesabı.** Arayüze giriş için kullanıcı adı ve parola sorar, `SECRET_KEY` üretir. Ayrı bir PowerShell penceresinde çalıştır, bazı terminaller gizli parola girişini iletmiyor.

```powershell
python -m scripts.setup_env
```

**7. Uygulamayı çalıştır** ve tarayıcıda http://127.0.0.1:5000 adresini aç:

```powershell
flask --app app run
```

## Yayın (Azure)

Site App Service'in ücretsiz planında (F1, Linux, Python 3.13), veri tabanı Azure SQL'in Free sürümünde (32 MB) çalışır. İkisi ve SQL sunucusunun güvenlik duvarı Azure CLI ya da portal ile önceden kurulur. Veri tabanının harmanlaması `Turkish_CI_AS` olmalı.

**1. Ayarlar, tablolar ve veri tabanı kullanıcısı.** Ayarlar `.env.azure` dosyasına yazılır, yereldeki `.env` değişmez. İlk komut sunucu adresini ve siteye girecek iki hesabı sorar. Diğer ikisi Azure SQL yöneticisinin adını ve parolasını sorar, bunları kaydetmez.

```powershell
python -m scripts.setup_env --azure
python -m scripts.init_db --azure
python -m scripts.create_app_user --azure
```

`init_db` Azure'daki tabloları da silip yeniden kurar. Bu yüzden başlamadan önce veri tabanının adını yazdırır.

**2. App Service ayarları.** `.env.azure` içindeki değerler uygulama ayarlarına eklenir. Bunlara `DB_TRUST_CERT=no` ve `SCM_DO_BUILD_DURING_DEPLOYMENT=true` da eklenir, ikincisi paketleri sunucuda kurdurur. Başlatma komutu:

```
gunicorn --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:8000 wsgi:app
```

Giriş denemeleri bellekte sayıldığı için tek worker kullanılır.

**3. Yükleme.** `app` klasörü, `wsgi.py` ve `requirements.txt` bir zip dosyasına konur:

```powershell
az webapp deployment source config-zip -g <kaynak-grubu> -n <site-adı> --src site.zip
```

## Testler

```powershell
python -m pytest -q
```

Testler `.env`'deki veri tabanına bağlanır ve yaptıkları değişiklikleri geri alır.

## Sorgular (SSMS)

`db/demo/queries.sql` dosyasını SSMS'te aç, üstteki listeden veri tabanını seç ve blokları tek tek çalıştır (bloğu seç, F5). Dosyada her view için bir `SELECT`, procedure örnekleri ve her trigger'ın engellediği bir deneme var. Veriyi değiştiren bloklar `ROLLBACK` ile biter, örnek veri değişmez.

## Yedek

SSMS'te:

```sql
BACKUP DATABASE ciftlik TO DISK = 'C:\Yedek\ciftlik.bak' WITH INIT;
RESTORE DATABASE ciftlik FROM DISK = 'C:\Yedek\ciftlik.bak' WITH REPLACE;
```

`C:\Yedek` klasörü önceden var olmalı ve SQL Server servisinin yazma izni olmalı.

## Klasörler

- `db/`: SQL dosyaları. Kurulum bunları şu sırayla çalıştırır:
  1. `tablolar/`: her tablo ayrı dosyada. Numaralar kurulum sırasıdır, çünkü yabancı anahtarın gösterdiği tablo önceden kurulmuş olmalı. `00_sil.sql` eski tabloları siler.
  2. `veri.sql`: örnek veri.
  3. `viewlar/`, `procedurelar/`, `triggerlar/`: her biri kendi adındaki dosyada.
  4. `yetki.sql`: uygulamanın veri tabanı rolü.
- `db/demo/`: SSMS'te gösterilen sorgular, kurulumda çalışmaz.
- `app/`: Flask uygulaması. Tablo tanımları `tables.py`, sorgular `crud.py`, sayfalar `views.py`, giriş `auth.py`.
- `wsgi.py`: yayındaki sitenin başlangıç dosyası.
- `scripts/`: kurulum betikleri. `generate_seed.py` örnek veriyi üretir.
- `tests/`: pytest testleri.
- `sunum/`: sunum ve proje raporu.
