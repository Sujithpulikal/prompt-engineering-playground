"""Add a reproducible fictional catalog without replacing existing records."""

from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.database.connection import database
from app.database.models import Product

PROFILES = {
    "Laptops": ("Atlas", [37990, 46990, 52990, 57990, 59990, 64990, 72990, 89990, 109990],
                "ram_gb", [8, 8, 16, 16, 16, 16, 16, 32, 32], "storage_gb", [256, 512, 512, 512, 512, 1024, 1024, 1024, 2048]),
    "Smartphones": ("Pulse", [7990, 11990, 14990, 17990, 19990, 23990, 28990, 40990, 64990],
                    "ram_gb", [4, 6, 6, 8, 8, 8, 12, 12, 16], "battery_mah", [4500, 5000, 5000, 5200, 5500, 5000, 5100, 4800, 5500]),
    "Tablets": ("Canvas", [9990, 13990, 16990, 19990, 25990, 31990, 43990, 59990, 75990],
                "ram_gb", [4, 4, 6, 6, 8, 8, 12, 12, 16], "display_inches", [8, 9, 10.1, 10.5, 11, 11, 12.4, 12.9, 13]),
    "Headphones": ("Echo", [1190, 1990, 2590, 3490, 4990, 6990, 9990, 14990, 21990],
                   "battery_hours", [18, 22, 30, 24, 35, 40, 48, 35, 60], "noise_cancellation", [False, False, False, True, True, True, True, True, True]),
    "Smartwatches": ("Orbit", [1490, 2490, 3290, 4490, 5990, 8990, 12990, 17990, 26990],
                    "battery_days", [4, 6, 7, 5, 9, 7, 10, 12, 8], "gps", [False, False, False, True, True, True, True, True, True]),
    "Monitors": ("Vista", [6490, 7990, 9990, 11990, 15990, 20990, 27990, 34990, 49990],
                 "display_inches", [22, 24, 24, 25, 27, 27, 32, 34, 32], "refresh_hz", [60, 75, 100, 144, 165, 180, 144, 165, 240]),
    "Computer accessories": ("Link", [790, 1190, 1690, 2290, 2990, 3990, 4990, 6990, 8990],
                            "type", ["mouse", "keyboard", "usb hub", "mouse", "keyboard", "usb hub", "keyboard", "dock", "dock"],
                            "connection", ["USB", "USB", "USB-C", "Bluetooth", "Bluetooth", "USB-C", "USB", "USB-C", "Thunderbolt"]),
}
BRANDS = ["Aveniq", "Novalith", "Kintaro Labs", "Veridian Works", "Solmere"]


def seed(sessions: sessionmaker) -> int:
    rows = []
    for category_index, (category, profile) in enumerate(PROFILES.items()):
        series, prices, first_key, first_values, second_key, second_values = profile
        for index, price in enumerate(prices):
            brand = BRANDS[(category_index + index) % len(BRANDS)]
            name = f"{brand} {series} {index + 1}"
            specs = {first_key: first_values[index], second_key: second_values[index]}
            if category == "Laptops":
                specs.update(gpu="dedicated" if index >= 5 else "integrated", display_inches=15.6 if index % 2 else 14)
            rows.append(dict(
                name=name, brand=brand, category=category, price=price,
                description=f"{name} is an illustrative entry in the {category.lower()} catalog.",
                original_price=None if index % 4 == 0 else price + 500 * (index + 1),
                rating=round(3.6 + ((index * 7 + category_index) % 14) / 10, 1),
                review_count=23 + index * 53, stock_quantity=0 if index in {1, 7} else 4 + index * 3,
                specifications=specs, warranty_months=[6, 12, 24, 36][(index + category_index) % 4],
                image_url="/static/images/product-placeholder.png",
            ))
    with sessions.begin() as session:
        session.execute(insert(Product).values(rows).on_conflict_do_nothing(index_elements=[Product.name]))
    return len(rows)


if __name__ == "__main__":
    count = seed(database(Settings().database_url))
    print(f"Catalog initialized with {count} demonstration entries.")
