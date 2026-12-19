"""Write db/02_seed.sql with sample data for 2025-2026.

Usage: python -m scripts.generate_seed
A fixed random seed makes the output the same on every run. A product is only
sold when enough of it was harvested before the sale date.
"""

import random
from datetime import date, timedelta

from app.db import PROJECT_ROOT

RANDOM_SEED = 42
START_DATE = date(2025, 1, 6)
END_DATE = date(2026, 11, 30)
SEED_FILE = PROJECT_ROOT / "db" / "02_seed.sql"

GREENHOUSES = [  # name, area m2, heated, built
    ("Sera 1", 1200, 1, date(2019, 3, 1)),
    ("Sera 2", 800, 1, date(2021, 5, 15)),
    ("Sera 3", 600, 0, date(2023, 2, 10)),
]
PLOTS = [  # name, area m2, soil, greenhouse id (None for open field)
    ("S1-A", 600, "Humuslu", 1),
    ("S1-B", 600, "Tınlı", 1),
    ("S2-A", 400, "Humuslu", 2),
    ("S2-B", 400, "Kumlu", 2),
    ("S3-A", 600, "Tınlı", 3),
    ("Kuzey Tarla", 1500, "Killi", None),
    ("Güney Tarla", 2000, "Tınlı", None),
    ("Dere Tarla", 1200, "Kumlu", None),
]
PRODUCTS = [  # name, variety, unit, price, grow days, yield per m2, seed cost per m2, field
    ("Domates", "Pembe", "kg", 32.50, 95, 1.5, 2.40, True),
    ("Salatalık", "Çengelköy", "kg", 24.00, 60, 1.5, 1.80, False),
    ("Biber", "Çarliston", "kg", 38.00, 85, 1.2, 2.10, False),
    ("Patlıcan", "Kemer", "kg", 29.00, 90, 1.2, 1.90, False),
    ("Marul", "Kıvırcık", "adet", 15.00, 50, 3.0, 0.90, False),
    ("Çilek", "Albion", "kg", 95.00, 110, 0.5, 4.50, False),
    ("Maydanoz", "Düz", "demet", 10.00, 45, 4.0, 0.60, False),
    ("Fasulye", "Ayşe Kadın", "kg", 48.00, 70, 0.6, 1.20, True),
    ("Kabak", "Sakız", "kg", 20.00, 55, 1.2, 0.80, True),
    ("Patates", "Agria", "kg", 16.00, 110, 1.5, 1.50, True),
]
CUSTOMERS = [  # name, type, phone, city
    ("Ege Hal Komisyon", "Toptancı", "05550100001", "İzmir"),
    ("Kardeşler Toptan Gıda", "Toptancı", "05550100002", "Manisa"),
    ("Akdeniz Sebze Toptan", "Toptancı", "05550100003", "Aydın"),
    ("Güneş Market", "Market", "05550100004", "İzmir"),
    ("Bereket Market", "Market", "05550100005", "Manisa"),
    ("Doğa Organik Market", "Market", "05550100006", "İzmir"),
    ("Köşe Market", "Market", "05550100007", "Denizli"),
    ("Ayşe Demir", "Bireysel", "05550100008", "İzmir"),
    ("Mehmet Kaya", "Bireysel", "05550100009", "Manisa"),
    ("Zeynep Çelik", "Bireysel", "05550100010", "İzmir"),
    ("Ali Şahin", "Bireysel", "05550100011", "Aydın"),
    ("Elif Arslan", "Bireysel", "05550100012", "İzmir"),
]
FERTILIZERS = [  # name, price per kg
    ("Kompoze 15-15-15", 24.0),
    ("Amonyum Sülfat", 18.0),
    ("Potasyum Nitrat", 42.0),
    ("Solucan Gübresi", 30.0),
]
# Typical quantity range of one sale item, by customer type.
SALE_RANGES = {"Toptancı": (200, 900), "Market": (40, 200), "Bireysel": (2, 15)}
PRICE_FACTORS = {"Toptancı": 0.85, "Market": 0.95, "Bireysel": 1.0}
PAYMENT_TYPES = {
    "Toptancı": ["Havale"],
    "Market": ["Havale", "Kart"],
    "Bireysel": ["Nakit", "Kart"],
}
SALE_COUNT = 60
CANCELLED_SOWING_INDEX = 6


def sql_value(value):
    if value is None:
        return "NULL"
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    if isinstance(value, date):
        return f"'{value.isoformat()}'"
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def insert_statement(table, columns, rows):
    # IDENTITY_INSERT keeps the ids fixed, so the foreign keys below are known.
    lines = [f"SET IDENTITY_INSERT {table} ON;"]
    lines.append(f"INSERT INTO {table} ({', '.join(columns)}) VALUES")
    values = [f"    ({', '.join(sql_value(v) for v in row)})" for row in rows]
    lines.append(",\n".join(values) + ";")
    lines.append(f"SET IDENTITY_INSERT {table} OFF;")
    return "\n".join(lines)


def round_amount(amount, unit):
    return float(round(amount)) if unit in ("adet", "demet") else round(amount, 1)


def plan_sowings(rng):
    """Plant each plot one crop after another until the end date."""
    sowings = []
    for plot_id, (_, area, _, greenhouse_id) in enumerate(PLOTS, start=1):
        allowed = [
            product_id
            for product_id, product in enumerate(PRODUCTS, start=1)
            if product[7] == (greenhouse_id is None)
            or (greenhouse_id is not None and product[0] == "Domates")
        ]
        # Crop rotation: each plot goes through its products in a shuffled order.
        rotation = rng.sample(allowed, len(allowed))
        day = START_DATE + timedelta(days=rng.randint(0, 40))
        while day < END_DATE - timedelta(days=30):
            product_id = rotation[len(sowings) % len(rotation)]
            grow_days = PRODUCTS[product_id - 1][4]
            expected = day + timedelta(days=grow_days)
            sowings.append(
                {
                    "plot_id": plot_id,
                    "product_id": product_id,
                    "area": area,
                    "sown": day,
                    "expected": expected,
                    "seed_cost": round(area * PRODUCTS[product_id - 1][6], 2),
                    "water_factor": rng.uniform(0.7, 1.3),
                }
            )
            day = expected + timedelta(days=rng.randint(30, 60))
    sowings.sort(key=lambda s: (s["sown"], s["plot_id"]))
    return sowings


def plan_field_work(rng, sowings):
    irrigations, fertilizings, harvests = [], [], []
    for sowing_id, sowing in enumerate(sowings, start=1):
        product = PRODUCTS[sowing["product_id"] - 1]
        in_greenhouse = PLOTS[sowing["plot_id"] - 1][3] is not None
        cancelled = sowing_id == CANCELLED_SOWING_INDEX

        pick_count = rng.randint(1, 3)
        pick_dates = sorted(
            sowing["expected"] + timedelta(days=rng.randint(-5, 25))
            for _ in range(pick_count)
        )
        pick_dates = [d for d in pick_dates if d <= END_DATE]
        last_day = sowing["sown"] + timedelta(days=30) if cancelled else None
        last_day = last_day or (pick_dates[-1] if pick_dates else END_DATE)

        if cancelled:
            sowing["status"] = "İptal"
        elif pick_dates and sowing["expected"] + timedelta(days=25) <= END_DATE:
            sowing["status"] = "Hasat edildi"
        else:
            sowing["status"] = "Devam"

        day = sowing["sown"] + timedelta(days=3)
        while day <= min(last_day, END_DATE):
            method = "Damla" if in_greenhouse else rng.choice(["Yağmurlama", "Salma"])
            liters = sowing["area"] * rng.uniform(2.0, 4.0) * sowing["water_factor"]
            irrigations.append((sowing_id, day, round(liters, 2), method))
            day += timedelta(days=rng.randint(12, 20))

        for offset in (5, 40):
            day = sowing["sown"] + timedelta(days=offset)
            if day <= min(last_day, END_DATE):
                name, price_per_kg = rng.choice(FERTILIZERS)
                kilograms = round(sowing["area"] * rng.uniform(0.03, 0.06), 2)
                cost = round(kilograms * price_per_kg, 2)
                fertilizings.append((sowing_id, day, name, kilograms, cost))

        if cancelled:
            continue
        # More water gives a higher yield, so the irrigation/yield report shows a trend.
        total = sowing["area"] * product[5] * sowing["water_factor"]
        for day in pick_dates:
            amount = round_amount(
                total / pick_count * rng.uniform(0.85, 1.15), product[2]
            )
            quality = rng.choices("ABC", weights=[50, 35, 15])[0]
            harvests.append((sowing_id, sowing["product_id"], day, amount, quality))
    return irrigations, fertilizings, harvests


def plan_sales(rng, harvests):
    first_harvest = min(h[2] for h in harvests)
    span = (END_DATE - first_harvest).days
    sale_dates = sorted(
        first_harvest + timedelta(days=rng.randint(3, span)) for _ in range(SALE_COUNT)
    )
    sold = {}
    sales, items = [], []
    for sale_date in sale_dates:
        stock = {}
        for _, product_id, day, amount, _ in harvests:
            if day <= sale_date:
                stock[product_id] = stock.get(product_id, 0) + amount
        for product_id, amount in sold.items():
            stock[product_id] -= amount

        customer_id = rng.randint(1, len(CUSTOMERS))
        customer_type = CUSTOMERS[customer_id - 1][1]
        low, high = SALE_RANGES[customer_type]
        available = [p for p, amount in sorted(stock.items()) if amount >= low]
        if not available:
            continue
        sale_id = len(sales) + 1
        payment = rng.choice(PAYMENT_TYPES[customer_type])
        sales.append((sale_id, customer_id, sale_date, payment))
        chosen = rng.sample(available, k=min(len(available), rng.randint(1, 4)))
        for product_id in sorted(chosen):
            unit = PRODUCTS[product_id - 1][2]
            amount = round_amount(min(rng.uniform(low, high), stock[product_id]), unit)
            if amount > stock[product_id]:
                amount -= 1
            price = round(PRODUCTS[product_id - 1][3] * PRICE_FACTORS[customer_type], 2)
            items.append((sale_id, product_id, amount, price))
            sold[product_id] = sold.get(product_id, 0) + amount
    return sales, items


def build_seed_sql():
    rng = random.Random(RANDOM_SEED)
    sowings = plan_sowings(rng)
    irrigations, fertilizings, harvests = plan_field_work(rng, sowings)
    sales, items = plan_sales(rng, harvests)

    def numbered(rows):
        return [(i, *row) for i, row in enumerate(rows, start=1)]

    parts = [
        "-- Generated by scripts/generate_seed.py. Edit that script, not this file.",
        "SET NOCOUNT ON;",
        insert_statement(
            "Sera",
            ["SeraId", "Ad", "AlanM2", "IsitmaVar", "KurulusTarihi"],
            numbered(GREENHOUSES),
        ),
        insert_statement(
            "Parsel",
            ["ParselId", "Ad", "AlanM2", "ToprakTuru", "SeraId"],
            numbered(PLOTS),
        ),
        insert_statement(
            "Urun",
            ["UrunId", "Ad", "Cesit", "Birim", "BirimFiyat"],
            numbered([p[:4] for p in PRODUCTS]),
        ),
        insert_statement(
            "Ekim",
            [
                "EkimId",
                "ParselId",
                "UrunId",
                "EkimTarihi",
                "TahminiHasatTarihi",
                "TohumMaliyeti",
                "Durum",
            ],
            numbered(
                (
                    s["plot_id"],
                    s["product_id"],
                    s["sown"],
                    s["expected"],
                    s["seed_cost"],
                    s["status"],
                )
                for s in sowings
            ),
        ),
        insert_statement(
            "Sulama",
            ["SulamaId", "EkimId", "Tarih", "MiktarLt", "Yontem"],
            numbered(irrigations),
        ),
        insert_statement(
            "Gubreleme",
            ["GubrelemeId", "EkimId", "Tarih", "GubreAdi", "MiktarKg", "Maliyet"],
            numbered(fertilizings),
        ),
        insert_statement(
            "Hasat",
            ["HasatId", "EkimId", "Tarih", "Miktar", "Kalite"],
            numbered((h[0], h[2], h[3], h[4]) for h in harvests),
        ),
        insert_statement(
            "Musteri",
            ["MusteriId", "Ad", "Tur", "Telefon", "Sehir"],
            numbered(CUSTOMERS),
        ),
        insert_statement(
            "Satis", ["SatisId", "MusteriId", "Tarih", "OdemeTuru"], sales
        ),
        insert_statement(
            "SatisKalemi",
            ["SatisKalemiId", "SatisId", "UrunId", "Miktar", "BirimFiyat"],
            numbered(items),
        ),
    ]
    return "\n\n".join(parts) + "\n"


def main():
    SEED_FILE.write_text(build_seed_sql(), encoding="utf-8")
    print(f"{SEED_FILE.name} yazıldı.")


if __name__ == "__main__":
    main()
