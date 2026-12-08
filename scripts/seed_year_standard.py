#!/usr/bin/env python3
"""Genera un año de operación realista para MUNDO REPUESTOS.

Perfil estándar:
- 600 SKU, 25 proveedores, 80 clientes, 5 operadores
- ~4.500 órdenes POS, ~10.000 líneas, ~150 órdenes de compra
- 1 año móvil：END = 今天（VE 时区），START = END - 365 天
- Conserva: adminuser, staffuser existentes, system_settings, categories y units.
- Reconstruye únicamente las tablas de negocio.

Uso:
    .venv/bin/python -m scripts.seed_year_standard --apply

Sin --apply solo muestra el plan y no toca la base.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import string
import time as timer
from itertools import accumulate
import sys
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlmodel import Session, select, text

from app.database import engine
from scripts.db_table_scope import (
    BUSINESS_TABLES,
    CONFIG_TABLES,
    FISCAL_TABLES,
    assert_seed_safe,
    clear_model_rows,
    fiscal_retention_rows,
)
from app.models import (
    AdminUser,
    AuditLog,
    CashRegisterSession,
    Category,
    Client,
    ClientPaymentAllocation,
    ClientPaymentRecord,
    Expense,
    HeldOrder,
    InventoryTransaction,
    Order,
    OrderItem,
    OrderRefundLine,
    OrderRefundRecord,
    PriceAdjustmentLog,
    Product,
    PurchaseOrder,
    QuotationRecord,
    StaffUser,
    Supplier,
    SupplierPaymentAllocation,
    SupplierPaymentRecord,
    SystemSettings,
    Unit,
)
from app.plugins.fmcg.models import ProductPrice, ProductUnit, Wallet, WalletLedger
from app.security import hash_password

VE_TZ = timezone(timedelta(hours=-4))
START = datetime.now(VE_TZ).date() - timedelta(days=365)
END = datetime.now(VE_TZ).date()
SEED = 20261118
TARGET_ORDERS = 4500
TARGET_POS = 150
PRODUCTS_PER_CATEGORY = 50
CLIENTS_TARGET = 80
RATE_END = 900.0
RATE_START = 60.0

rng = random.Random(SEED)
PROGRESS_CALLBACK = None  # dev console: (label, done, total, pct) -> None

CATEGORY_CODES = {
    "Motor": "MOT",
    "Frenos": "FRE",
    "Suspensión": "SUS",
    "Transmisión": "TRA",
    "Eléctrico": "ELE",
    "Filtros": "FIL",
    "Lubricantes": "LUB",
    "Carrocería": "CAR",
    "Accesorios": "ACC",
    "Neumáticos": "NEU",
    "Herramientas": "HER",
    "Refrigeración": "REF",
}

CATEGORY_PARTS = {
    "Motor": ["Filtro de aceite", "Bomba de agua", "Bujía", "Termostato", "Correa de distribución",
              "Múltiple de admisión", "Junta de culata", "Sensor de oxígeno", "Válvula PCV", "Tapa de válvulas"],
    "Frenos": ["Pastillas de freno", "Disco de freno", "Tambor de freno", "Líquido de frenos", "Manguera de freno",
               "Cilindro maestro", "Caliper", "Filtro de aire de freno", "Kit de frenos", "Sensor ABS"],
    "Suspensión": ["Amortiguador", "Muelle helicoidal", "Rótula", "Buje", "Barra estabilizadora",
                   "Brazo de suspensión", "Silenciador", "Soporte de motor", "Kit de suspensión", "Tornillo de ajuste"],
    "Transmisión": ["Aceite de transmisión", "Filtro de transmisión", "Kit de embrague", "Correa de accesorios",
                    "Polea", "Cardán", "Cruceta", "Sello de transmisión", "Bomba de dirección", "Kit de cadena"],
    "Eléctrico": ["Batería", "Alternador", "Motor de arranque", "Sensor de temperatura", "Relé",
                  "Fusible", "Cable de bujía", "Bobina de encendido", "Faros LED", "Bocina"],
    "Filtros": ["Filtro de aire", "Filtro de combustible", "Filtro de cabina", "Filtro de aceite",
                "Filtro hidráulico", "Filtro de transmisión", "Filtro de agua", "Filtro de partículas"],
    "Lubricantes": ["Aceite 5W-30", "Aceite 10W-40", "Aceite 20W-50", "Grasa multipropósito", "Aditivo de motor",
                    "Líquido refrigerante", "Aceite hidráulico", "Limpiador de inyectores"],
    "Carrocería": ["Espejo retrovisor", "Faro delantero", "Parrilla", "Capó", "Parachoques",
                   "Puerta", "Vidrio lateral", "Manija de puerta", "Guardabarros", "Emblema"],
    "Accesorios": ["Alfombrilla", "Cubierta de asiento", "Organizador", "Cargador USB", "Soporte de teléfono",
                   "Limpiador de vidrios", "Aromatizante", "Kit de herramientas", "Cable de carga", "Llavero"],
    "Neumáticos": ["Llanta 185/60 R14", "Llanta 195/65 R15", "Llanta 205/55 R16", "Llanta 215/60 R17",
                   "Neumático 175/70 R13", "Neumático 185/65 R15", "Neumático 205/65 R16", "Válvula de neumático"],
    "Herramientas": ["Juego de llaves", "Gato hidráulico", "Llave de impacto", "Destornillador", "Alicate",
                     "Martillo", "Compresor portátil", "Medidor de presión", "Llave inglesa", "Caja de herramientas"],
    "Refrigeración": ["Radiador", "Ventilador de radiador", "Bomba de agua", "Termostato", "Manguera de radiador",
                      "Refrigerante", "Condensador", "Compresor A/C", "Filtro de A/C", "Válvula de expansión"],
}

BRANDS = ["Bosch", "Denso", "NGK", "Monroe", "Gates", "Valeo", "TRW", "Mobil", "Shell", "Valvoline",
          "Michelin", "Goodyear", "Pirelli", "Toyota", "Chevrolet", "Ford", "Hyundai", "Nissan",
          "Honda", "Kia", "Mitsubishi", "General Motors", "Continental", "SKF", "Febi", "Mann-Filter",
          "Fram", "Wix", "ACDelco", "Motorcraft"]

VEHICLES = ["Toyota Corolla", "Chevrolet Aveo", "Ford Fiesta", "Hyundai Accent", "Nissan Sentra",
            "Mitsubishi Lancer", "Honda Civic", "Kia Rio", "Toyota Hilux", "Chevrolet Silverado",
            "Ford Explorer", "Hyundai Tucson"]

COST_RANGES = {
    "Motor": (5.5, 54), "Frenos": (2.3, 25), "Suspensión": (3.6, 31), "Transmisión": (4.5, 45),
    "Eléctrico": (1.8, 36), "Filtros": (0.5, 6.8), "Lubricantes": (0.9, 4.5), "Carrocería": (1.4, 20),
    "Accesorios": (0.5, 13.5), "Neumáticos": (11, 58), "Herramientas": (2.3, 27), "Refrigeración": (3.6, 31),
}

SUPPLIER_NAMES = [
    "Distribuidora Central, C.A.", "Importadora del Este", "Repuestos Valera, C.A.", "Auto Partes Los Andes",
    "Suministros Trujillo", "Comercial El Vigía", "Importadora Caribe", "Grupo Repuestos Venezuela",
    "Repuestos del Sur", "Distribuidora Andina", "Casa del Repuesto", "Auto Servicio La Florida",
    "Importadora Omega", "Repuestos San Cristóbal", "Comercial Betijoque", "Distribuidora Monay",
    "Repuestos La Concepción", "Importadora Márquez", "Auto Partes Boconó", "Comercial Timoncito",
    "Distribuidora Motora", "Repuestos El Pinar", "Importadora Zulia", "Casa Automotriz Caracas",
    "Suministros Automotrices Lara",
]

FIRST_NAMES = ["José", "María", "Carlos", "Ana", "Luis", "Carmen", "Pedro", "Rosa", "Miguel", "Yohana",
               "Jesús", "Elena", "Rafael", "Daniela", "Omar", "Patricia", "Andrés", "Gabriela", "Manuel", "Sofía"]
LAST_NAMES = ["González", "Pérez", "Rodríguez", "Fernández", "López", "Martínez", "Hernández", "García",
              "Rojas", "Torres", "Mendoza", "Castillo", "Ramírez", "Vargas", "Silva", "Contreras"]

BUSINESS_CLIENTS = [
    "Taller Los Andes", "Auto Repuestos Valera", "Servicio Automotriz El Vigía", "Taller La Florida",
    "Repuestos San Rafael", "Taller Betijoque", "Auto Servicio Monay", "Taller La Concepción",
    "Repuestos El Pinar", "Taller Timoncito", "Auto Partes Trujillo", "Taller Caracas",
    "Servicio Márquez", "Taller Omega", "Repuestos Andinos", "Taller Los Sauces",
    "Auto Servicio Valera", "Taller El Country", "Repuestos La Vega", "Taller San Luis",
]

EXPENSE_CATEGORIES = ["Alquiler", "Nómina", "Servicios", "Transporte", "Publicidad",
                      "Mantenimiento", "Suministros", "Impuestos", "Seguridad", "Comunicaciones"]

PRICE_ADJUSTMENTS = [
    (date(2025, 12, 1), "Motor", 0.05),
    (date(2026, 1, 15), "Frenos", 0.04),
    (date(2026, 3, 1), "Lubricantes", 0.06),
    (date(2026, 4, 15), "Suspensión", 0.05),
    (date(2026, 6, 1), "Eléctrico", 0.04),
    (date(2026, 7, 15), "Filtros", 0.03),
    (date(2026, 9, 1), "Neumáticos", 0.07),
    (date(2026, 10, 15), "Accesorios", 0.05),
]

def q2(value) -> float:
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def q4(value) -> float:
    return float(Decimal(str(value)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))


def utc_from_ve(ve_dt: datetime) -> datetime:
    """Modelos con default UTC reciben UTC naive; la operación se piensa en VE."""
    return ve_dt + timedelta(hours=4)


def ve_date_from_utc(utc_dt: datetime) -> date:
    return (utc_dt - timedelta(hours=4)).date()


def rate_for(day: date) -> float:
    if day >= END:
        return RATE_END
    progress = max(0.0, min(1.0, (day - START).days / (END - START).days))
    rate = RATE_START * ((RATE_END / RATE_START) ** progress)
    return round(rate + rng.uniform(-1.2, 1.2), 2)


def money_text(value: float) -> str:
    return f"${q2(value):,.2f}"


def open_dates() -> list[date]:
    holidays = {date(2025, 12, 25), date(2026, 1, 1), date(2026, 5, 1)}
    half_days = {date(2025, 12, 24), date(2025, 12, 31)}
    result = []
    day = START
    while day <= END:
        if day.weekday() != 6 and day not in holidays:
            result.append(day)
        day += timedelta(days=1)
    return result


def daily_order_counts(days: list[date]) -> dict[date, int]:
    month_factor = {
        (2025, 11): 0.95, (2025, 12): 1.35, (2026, 1): 1.0, (2026, 2): 0.92,
        (2026, 3): 1.05, (2026, 4): 1.0, (2026, 5): 0.95, (2026, 6): 1.02,
        (2026, 7): 1.08, (2026, 8): 1.1, (2026, 9): 1.0, (2026, 10): 1.08,
        (2026, 11): 1.12,
    }
    half_days = {date(2025, 12, 24), date(2025, 12, 31)}
    weights = {}
    for day in days:
        weight = month_factor.get((day.year, day.month), 1.0)
        weight *= 1.18 if day.weekday() in (4, 5) else 1.0
        weight *= 0.45 if day in half_days else 1.0
        weight *= rng.uniform(0.82, 1.18)
        weights[day] = weight
    total_weight = sum(weights.values())
    # Sin este mínimo dinámico, TARGET_ORDERS < 5 * días hábiles entra en
    # un bucle infinito: todos los días quedan en 5 y ya no pueden bajar.
    if TARGET_ORDERS >= 5 * len(days):
        min_per_day = 5
    elif TARGET_ORDERS >= len(days):
        min_per_day = 1
    else:
        min_per_day = 0
    counts = {
        day: max(min_per_day, int(round(TARGET_ORDERS * weights[day] / total_weight)))
        for day in days
    }
    diff = TARGET_ORDERS - sum(counts.values())
    while diff != 0:
        day = rng.choice(days)
        if diff > 0:
            counts[day] += 1
            diff -= 1
        elif counts[day] > min_per_day:
            counts[day] -= 1
            diff += 1
    return counts


class ProgressBar:
    """Progreso compacto para cargas largas, sin dependencias externas."""

    def __init__(self, total: int, label: str, *, width: int = 26, stream=None):
        self.total = max(0, int(total))
        self.label = label
        self.width = max(10, int(width))
        self.stream = stream or sys.stderr
        self.tty = bool(getattr(self.stream, "isatty", lambda: False)())
        self.started = timer.monotonic()
        self.last_render = 0.0
        self.last_bucket = -1
        self.done = 0
        self.last_notify_pct = -1.0

    def _notify(self) -> None:
        callback = globals().get("PROGRESS_CALLBACK")
        if callback is None or self.total <= 0:
            return
        pct = min(100.0, self.done * 100.0 / self.total)
        # No inundar la consola: como máximo un evento cada 0,5%.
        if pct < 100.0 and self.last_notify_pct >= 0 and pct - self.last_notify_pct < 0.5:
            return
        self.last_notify_pct = pct
        try:
            callback(self.label, self.done, self.total, pct)
        except Exception:
            pass

    @staticmethod
    def _eta(seconds: float) -> str:
        seconds = max(0, int(seconds))
        hours, rem = divmod(seconds, 3600)
        minutes, secs = divmod(rem, 60)
        return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"

    def _line(self, done: int, suffix: str = "") -> str:
        pct = 100.0 if self.total == 0 else min(100.0, done * 100.0 / self.total)
        elapsed = max(0.001, timer.monotonic() - self.started)
        rate = done / elapsed
        remaining = max(0, self.total - done)
        eta = self._eta(remaining / rate) if rate > 0 else "--:--"
        filled = int(pct / 100.0 * self.width)
        bar = "#" * filled + "-" * (self.width - filled)
        tail = f" | {suffix}" if suffix else ""
        return (
            f"{self.label:<12} {pct:5.1f}% [{bar}] "
            f"{done:>9,}/{self.total:<9,} {rate:>7,.0f}/s ETA {eta}{tail}"
        )

    def update(self, done: int, suffix: str = "") -> None:
        self.done = max(0, int(done))
        if self.total <= 0 or self.done >= self.total:
            return
        self._notify()
        now = timer.monotonic()
        if now - self.last_render < 0.5 and self.done < self.total:
            return
        self.last_render = now
        line = self._line(self.done, suffix)
        if self.tty:
            self.stream.write("\r" + line)
            self.stream.flush()
        else:
            bucket = int(self.done * 10 / self.total)
            if bucket != self.last_bucket:
                self.last_bucket = bucket
                self.stream.write(line + "\n")
                self.stream.flush()

    def close(self, suffix: str = "") -> None:
        if self.total <= 0:
            return
        self.done = self.total
        self._notify()
        line = self._line(self.total, suffix)
        if self.tty:
            self.stream.write("\r" + line + "\n")
        else:
            self.stream.write(line + "\n")
        self.stream.flush()


def ensure_catalogs(session: Session) -> None:
    for name in CATEGORY_CODES:
        if not session.exec(select(Category).where(Category.name == name)).first():
            session.add(Category(name=name))
    for name in ("Litro", "Galón", "Kit"):
        if not session.exec(select(Unit).where(Unit.name == name)).first():
            session.add(Unit(name=name))
    session.commit()


def ensure_staff(session: Session) -> list[str]:
    existing = {row[0] for row in session.exec(text("SELECT username FROM staffuser")).all()}
    existing |= {row[0] for row in session.exec(text("SELECT username FROM adminuser")).all()}
    cashiers = ["Yohana", "Carlos", "María"]
    permissions = json.dumps([
        "pos:access", "pos:checkout", "pos:refund", "pos:hold", "shift:report",
        "parts:view", "clients:view", "clients:manage", "financial:view",
    ])
    for username in cashiers:
        if username not in existing:
            session.add(StaffUser(
                username=username,
                password_hash=hash_password("Ventas2026!"),
                role="cashier",
                permissions_json=permissions,
                created_at=datetime(2025, 11, 18, 9, 0).strftime("%Y-%m-%d %H:%M"),
            ))
    session.commit()
    return ["admin", "elias", *cashiers]


def seed_products(session: Session) -> tuple[list[Product], dict[int, list[dict]], dict[int, list[ProductPrice]], list[str]]:
    products: list[Product] = []
    used_oem = set()
    used_barcode = set()
    unit_names = [row[0] for row in session.exec(text("SELECT name FROM units")).all()]
    base_unit = "Unidad" if "Unidad" in unit_names else (unit_names[0] if unit_names else "Unidad")

    for cat_index, category in enumerate(CATEGORY_CODES):
        cat_code = CATEGORY_CODES[category]
        parts = CATEGORY_PARTS[category]
        for i in range(PRODUCTS_PER_CATEGORY):
            part = parts[i % len(parts)]
            brand = BRANDS[(cat_index * 7 + i * 3) % len(BRANDS)]
            vehicle = VEHICLES[(cat_index + i) % len(VEHICLES)]
            cost_range = COST_RANGES[category]
            cost = round(rng.uniform(*cost_range), 2)
            markup = rng.uniform(1.34, 1.78)
            price = round(cost * markup, 2)
            oem = f"MDR-{cat_code}-{i + 1:04d}"
            while oem in used_oem:
                oem = f"MDR-{cat_code}-{i + 1:04d}-{rng.randint(1, 99)}"
            used_oem.add(oem)
            barcode = f"759{cat_index + 1:02d}{i + 1:04d}{rng.randint(0, 9999):04d}"
            while barcode in used_barcode:
                barcode = f"759{cat_index + 1:02d}{i + 1:04d}{rng.randint(0, 9999):04d}"
            used_barcode.add(barcode)
            package = (i % 8 == 0) or (rng.random() < 0.12)
            package_qty = rng.choice([6, 8, 12, 24]) if package else 1
            products.append(Product(
                oem=oem,
                name=f"{brand} {part} {vehicle}",
                brand=brand,
                category=category,
                stock=rng.randint(8, 80),
                base_unit=base_unit,
                packaging_unit=f"Caja x {package_qty}" if package else base_unit,
                packaging_qty=package_qty,
                price=price,
                cost_price=cost,
                bin_location=f"{chr(65 + cat_index)}-{i // 10 + 1:02d}-{i % 10 + 1:02d}",
                image_url="",
                cross_references="",
                tax_rate=0.16,
                min_stock=rng.randint(4, 16),
                max_stock=rng.randint(80, 280),
                taller_price=round(price * 0.92, 2),
                mayorista_price=round(price * 0.85, 2),
                barcode=barcode,
                is_active=(i not in (47, 48) and rng.random() > 0.025),
            ))
    session.add_all(products)
    session.commit()

    # Unidades FMCG y precios
    units_by_product: dict[int, list[dict]] = {}
    price_rows_by_product: dict[int, list[ProductPrice]] = {}
    for product in products:
        rows = []
        base = ProductUnit(
            product_id=product.id, code="UND", name="Unidad", is_base=True,
            qty_per_base=Decimal("1"), barcode=f"{product.barcode}-U",
            created_at=utc_from_ve(datetime.combine(START, time(9, 0))),
        )
        session.add(base)
        rows.append({"code": "UND", "name": "Unidad", "qty": 1, "is_base": True, "obj": base})
        if product.packaging_qty > 1:
            pkg = ProductUnit(
                product_id=product.id, code=f"CAJA{product.packaging_qty}",
                name=f"Caja x {product.packaging_qty}", is_base=False,
                qty_per_base=Decimal(str(product.packaging_qty)),
                barcode=f"{product.barcode}-C{product.packaging_qty}",
                created_at=utc_from_ve(datetime.combine(START, time(9, 0))),
            )
            session.add(pkg)
            rows.append({"code": f"CAJA{product.packaging_qty}", "name": f"Caja x {product.packaging_qty}",
                         "qty": product.packaging_qty, "is_base": False, "obj": pkg})
        units_by_product[product.id] = rows
    session.flush()

    for product in products:
        price_rows = []
        for unit in units_by_product[product.id]:
            if unit["is_base"]:
                retail = product.price
                wholesale = product.mayorista_price
                taller = product.taller_price
            else:
                retail = q2(product.price * unit["qty"] * 0.94)
                wholesale = q2(retail * 0.90)
                taller = q2(retail * 0.86)
            unit["prices"] = {"retail": retail, "mayorista": wholesale, "taller": taller}
            for tier, value in (("retail", retail), ("mayorista", wholesale), ("taller", taller)):
                row = ProductPrice(
                    product_id=product.id, unit_id=unit["obj"].id, price_tier=tier,
                    price_usd=Decimal(str(value)).quantize(Decimal("0.0001")),
                    updated_at=utc_from_ve(datetime.combine(START, time(9, 0))),
                )
                session.add(row)
                price_rows.append(row)
        price_rows_by_product[product.id] = price_rows
    session.commit()
    return products, units_by_product, price_rows_by_product, unit_names


def seed_suppliers_and_clients(session: Session) -> tuple[list[Supplier], list[Client]]:
    suppliers = [
        Supplier(
            name=name,
            contact_person=f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}",
            phone=f"04{rng.choice(['12', '14', '24', '26'])}-{rng.randint(1000000, 9999999)}",
            address=f"Valera, Estado Trujillo, Venezuela",
            debt_usd=0.0,
            payment_terms=rng.choice([15, 30, 30, 45]),
            credit_limit=float(rng.choice([5000, 8000, 12000, 20000])),
            updated_at=utc_from_ve(datetime.combine(START, time(9, 0))),
        )
        for name in SUPPLIER_NAMES
    ]
    session.add_all(suppliers)

    clients: list[Client] = []
    used_names = set()
    for i in range(CLIENTS_TARGET):
        if i < len(BUSINESS_CLIENTS):
            name = BUSINESS_CLIENTS[i]
        else:
            name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)} {i + 1}"
        while name in used_names:
            name = f"{name} {i + 1}"
        used_names.add(name)
        if i < 20:
            client_type = "Taller" if i % 2 == 0 else "Mayorista"
        elif i < 30:
            client_type = "Mayorista"
        elif i % 9 == 0:
            client_type = "Especial"
        else:
            client_type = "Regular"
        credit = i < 24
        limit = float(rng.choice([1200, 1800, 2500, 3500])) if credit else float(rng.choice([300, 500]))
        clients.append(Client(
            client_code=f"CLI-{i + 1:04d}",
            name=name,
            store_name=name if i < len(BUSINESS_CLIENTS) else None,
            phone=f"04{rng.choice(['12', '14', '24', '26'])}-{rng.randint(1000000, 9999999)}",
            address=f"{rng.choice(['Valera', 'Betijoque', 'La Concepción', 'El Vigía', 'Trujillo'])}, Trujillo",
            rif_or_cedula=("J-" if i < len(BUSINESS_CLIENTS) else "V-") + f"{rng.randint(10000000, 29999999)}-{rng.randint(0, 9)}",
            client_type=client_type,
            debt=0.0,
            credit_limit=limit,
            notes="Cliente de taller" if client_type == "Taller" else "",
            is_special_taxpayer=(rng.random() < 0.10),
            payment_terms=rng.choice([15, 30, 30, 45]) if credit else 0,
        ))
    session.add_all(clients)
    session.commit()
    return suppliers, clients


def apply_price_adjustment(
    session: Session, products: list[Product], rows_by_product: dict[int, list[ProductPrice]],
    day: date, category: str, factor: float, operator: str,
) -> None:
    affected = [p for p in products if p.category == category and p.is_active]
    details = []
    for product in affected:
        old_price = product.price
        product.price = q2(old_price * (1 + factor))
        product.taller_price = q2(product.taller_price * (1 + factor))
        product.mayorista_price = q2(product.mayorista_price * (1 + factor))
        for row in rows_by_product.get(product.id, []):
            row.price_usd = Decimal(str(q2(float(row.price_usd) * (1 + factor)))).quantize(Decimal("0.0001"))
            row.updated_at = utc_from_ve(datetime.combine(day, time(8, 30)))
        details.append({"oem": product.oem, "name": product.name, "old_price": old_price,
                        "new_price": product.price})
    session.add(PriceAdjustmentLog(
        operator=operator,
        timestamp=datetime.combine(day, time(8, 30)).strftime("%Y-%m-%d %H:%M:%S"),
        adjustment_type="percent",
        adjustment_value=round(factor * 100, 2),
        affected_count=len(affected),
        filter_summary=f"Categoría: {category}",
        details=json.dumps(details, ensure_ascii=False),
    ))
    session.commit()


def choose_products_for_po(
    stock: dict[int, int], products: list[Product], count: int,
) -> list[Product]:
    low = [p for p in products if p.is_active and stock[p.id] < max(1, p.min_stock * 2)]
    pool = low or [p for p in products if p.is_active]
    chosen = rng.sample(pool, k=min(count, len(pool)))
    if len(chosen) < count:
        extra = [p for p in products if p.is_active and p not in chosen]
        chosen.extend(rng.sample(extra, k=min(count - len(chosen), len(extra))))
    return chosen


def create_purchase(
    session: Session, day: date, suppliers: list[Supplier], products: list[Product],
    stock: dict[int, int], operators: list[str], status: str, receipt_sequence: int,
    base_costs: dict[str, float],
) -> PurchaseOrder:
    supplier = rng.choice(suppliers)
    line_count = rng.randint(10, 18)
    chosen = choose_products_for_po(stock, products, line_count)
    items = []
    for product in chosen:
        qty = rng.randint(8, 24)
        unit_price = q2(base_costs[product.oem] * rng.uniform(0.95, 1.06))
        items.append({
            "oem": product.oem, "name": product.name, "brand": product.brand,
            "quantity": qty, "unit_price": unit_price, "line_total": q2(unit_price * qty),
        })
    total = q2(sum(item["line_total"] for item in items))
    created_day = day - timedelta(days=rng.randint(2, 5))
    created_at = utc_from_ve(datetime.combine(created_day, time(10, 30)))
    po_no = f"PO-{created_day:%Y%m%d}-{receipt_sequence:03d}"
    po = PurchaseOrder(
        po_no=po_no,
        supplier_id=supplier.id,
        status=status,
        total_amount_usd=total,
        received_amount_usd=0.0,
        paid_amount_usd=0.0,
        payment_status="UNPAID",
        expected_date=day,
        payment_terms_days=int(supplier.payment_terms or 30),
        supplier_invoice_no=f"FAC-{day:%y%m%d}-{receipt_sequence:03d}" if status != "CANCELLED" else None,
        notes="Reposición de inventario" if status != "CANCELLED" else "Orden anulada por el proveedor",
        items_json=json.dumps(items, ensure_ascii=False),
        created_at=created_at,
    )
    session.add(po)
    session.flush()

    if status in ("PENDING", "CANCELLED"):
        return po

    received_rows = []
    received_amount = 0.0
    for item in items:
        received_qty = int(item["quantity"])
        if status == "PARTIALLY_RECEIVED":
            received_qty = max(1, int(received_qty * rng.uniform(0.55, 0.82)))
        if received_qty <= 0:
            continue
        received_total = q2(received_qty * item["unit_price"])
        product = next(p for p in products if p.oem == item["oem"] and p.brand == item["brand"])
        old_stock = stock[product.id]
        old_cost = product.cost_price
        new_stock = old_stock + received_qty
        new_cost = q4((old_stock * old_cost + received_qty * item["unit_price"]) / new_stock) if new_stock else item["unit_price"]
        stock[product.id] = new_stock
        product.stock = new_stock
        product.cost_price = new_cost
        received_amount += received_total
        received_rows.append({
            **item, "received_quantity": received_qty, "received_line_total": received_total,
        })
        session.add(InventoryTransaction(
            part_id=product.id, part_oem=product.oem, part_name=product.name,
            type="PURCHASE_RECEIVE", quantity=received_qty, balance_after=new_stock,
            unit_price=item["unit_price"], total_amount=received_total,
            customer_or_supplier=supplier.name, operator=rng.choice(operators),
            timestamp=utc_from_ve(datetime.combine(day, time(8, 20))),
            batch_no=f"LOTE-{day:%y%m%d}-{receipt_sequence:03d}",
            reason="Recepción de compra",
        ))
    received_amount = q2(received_amount)
    if received_amount > 0:
        supplier.debt_usd = q2(float(supplier.debt_usd or 0.0) + received_amount)
        po.received_amount_usd = received_amount
        po.received_items_json = json.dumps(received_rows, ensure_ascii=False)
        po.received_at = utc_from_ve(datetime.combine(day, time(8, 25)))
        po.due_date = po.received_at + timedelta(days=int(po.payment_terms_days or 30))
        if status == "PARTIALLY_RECEIVED":
            po.status = "PARTIALLY_RECEIVED"
        else:
            po.status = "RECEIVED"
    return po


def create_order(
    session: Session, day: date, sequence: int, products: list[Product],
    units_by_product: dict[int, list[dict]], stock: dict[int, int], clients: list[Client],
    operators: list[str], rate: float, cum_weights: list[float],
) -> tuple[Order, list[dict], dict, dict] | None:
    operator = rng.choice(operators)
    registered = rng.random() < 0.34
    client = rng.choice(clients) if registered and clients else None
    use_credit = bool(client and client.credit_limit > 0 and rng.random() < 0.42)

    line_count = rng.choices([1, 2, 3, 4], weights=[27, 40, 22, 11], k=1)[0]
    if client and client.client_type in ("Mayorista", "Taller"):
        line_count = min(7, line_count + 2)
    items: list[dict] = []
    used_products: set[int] = set()
    item_payloads: list[dict] = []
    for _ in range(line_count):
        product = None
        unit = None
        qty = 1
        base_qty = 1
        price = 0.0
        for _attempt in range(22):
            candidate = rng.choices(products, cum_weights=cum_weights, k=1)[0]
            if candidate.id in used_products or not candidate.is_active:
                continue
            pkg_options = [u for u in units_by_product.get(candidate.id, []) if not u["is_base"]]
            use_pkg = bool(pkg_options and rng.random() < 0.12)
            if use_pkg:
                unit = rng.choice(pkg_options)
                qty = rng.randint(1, 3)
                base_qty = qty * int(unit["qty"])
                price = unit["prices"]["retail"]
            else:
                unit = None
                qty = rng.randint(1, 4)
                base_qty = qty
                price = candidate.price
            if stock[candidate.id] >= base_qty:
                product = candidate
                break
        if product is None:
            in_stock = [p for p in products if p.is_active and p.id not in used_products and stock[p.id] > 0]
            if not in_stock:
                return None
            product = rng.choice(in_stock)
            unit = None
            qty = 1
            base_qty = 1
            price = product.price
        used_products.add(product.id)

        discount = 0.0
        if client and client.client_type == "Mayorista":
            discount = rng.uniform(0.07, 0.12)
        elif client and client.client_type == "Taller":
            discount = rng.uniform(0.04, 0.09)
        elif rng.random() < 0.10:
            discount = rng.uniform(0.01, 0.04)
        unit_price = q2(price * (1 - discount))
        line_total = q2(unit_price * qty)
        tax_rate = float(product.tax_rate or 0.16)
        base_subtotal = q2(line_total / (1 + tax_rate)) if tax_rate > 0 else line_total
        tax_subtotal = q2(line_total - base_subtotal)
        items.append({
            "product": product,
            "unit_code": unit["code"] if unit else None,
            "quantity": qty,
            "base_quantity": base_qty,
            "price_usd": unit_price,
            "line_total": line_total,
            "base_subtotal": base_subtotal,
            "tax_subtotal": tax_subtotal,
            "tax_rate": tax_rate,
            "unit_label": unit["name"] if unit else product.base_unit,
        })
        item_payloads.append({"quantity": qty, "base_quantity": base_qty})

    total_base = q2(sum(item["base_subtotal"] for item in items))
    total_tax = q2(sum(item["tax_subtotal"] for item in items))
    goods_total = q2(total_base + total_tax)

    if use_credit and client:
        if client.debt + goods_total > client.credit_limit:
            use_credit = False
    if use_credit and client:
        method = "Fiado"
        paid_ratio = rng.choice([0.0, 0.0, 0.0, 0.20, 0.30])
        paid = q2(goods_total * paid_ratio)
        igtf = 0.0
        splits = {"cashUsd": paid} if paid > 0 else None
        total = q2(goods_total + igtf)
        debt_amount = q2(total - paid)
        client.debt = q2(client.debt + debt_amount)
        payment_status = "UNPAID" if paid <= 0 else "PARTIAL"
    else:
        method = rng.choices(
            ["CASH_USD", "CASH_BS", "PAGO_MOVIL", "CARD_POS", "ZELLE", "USDT", "MIXTO", "TRANSFER_BS"],
            weights=[27, 12, 26, 11, 7, 4, 6, 5], k=1,
        )[0]
        igtf = q2(goods_total * 0.03) if method in ("CASH_USD", "ZELLE", "USDT") else 0.0
        total = q2(goods_total + igtf)
        paid = total
        debt_amount = 0.0
        payment_status = "PAID"
        if method == "CASH_USD":
            splits = {"cashUsd": total}
        elif method == "CASH_BS":
            splits = {"cashBs": q2(total * rate)}
        elif method == "PAGO_MOVIL":
            splits = {"pagoMovil": q2(total * rate)}
        elif method == "CARD_POS":
            splits = {"cardPos": q2(total * rate)}
        elif method == "TRANSFER_BS":
            splits = {"cashBs": q2(total * rate)}
        elif method == "ZELLE":
            splits = {"zelle": total}
        elif method == "USDT":
            splits = {"usdt": total}
        else:
            cash_usd = q2(total * 0.28)
            bss = q2((total - cash_usd) * rate)
            splits = {"cashUsd": cash_usd, "pagoMovil": bss}
        client = None if not registered else client

    client_name = client.name if client else "Cliente General"
    client_id = client.id if client else None
    created_at = datetime.combine(day, time(rng.randint(8, 19), rng.randint(0, 59), rng.randint(0, 59)))
    if day in (date(2025, 12, 24), date(2025, 12, 31)):
        created_at = datetime.combine(day, time(rng.randint(8, 12), rng.randint(0, 59), rng.randint(0, 59)))
    order_no = f"TK-{day:%y%m%d}-{sequence:04d}"
    order = Order(
        order_no=order_no,
        client_name=client_name,
        client_id=client_id,
        request_id=f"seed-{day.isoformat()}-{sequence}",
        operator=operator,
        base_amount_usd=total_base,
        tax_amount_usd=total_tax,
        igtf_amount_usd=igtf,
        total_usd=total,
        total_bs=q2(total * rate),
        bcv_rate=rate,
        payment_method=method,
        payment_reference=f"SEED-{day:%y%m%d}-{sequence:04d}" if method in ("ZELLE", "USDT", "PAGO_MOVIL", "TRANSFER_BS") else None,
        payment_splits=json.dumps(splits, ensure_ascii=False) if splits else None,
        status="COMPLETED",
        paid_at_sale_usd=paid,
        paid_amount_usd=paid,
        change_usd=0.0,
        payment_status=payment_status,
        due_date=(created_at + timedelta(days=int(client.payment_terms or 30))) if (client and debt_amount > 0) else None,
        created_at=created_at,
    )
    session.add(order)
    session.flush()
    for item in items:
        product = item["product"]
        session.add(OrderItem(
            order_id=order.id,
            part_id=product.id,
            oem=product.oem,
            name=product.name,
            quantity=item["quantity"],
            price_usd=item["price_usd"],
            subtotal_usd=item["line_total"],
            cost_price_usd=product.cost_price,
            tax_rate=item["tax_rate"],
            base_subtotal_usd=item["base_subtotal"],
            tax_subtotal_usd=item["tax_subtotal"],
            unit_code=item["unit_code"],
            base_quantity=item["base_quantity"],
        ))
        stock[product.id] = stock[product.id] - item["base_quantity"]
        product.stock = stock[product.id]
        session.add(InventoryTransaction(
            part_id=product.id, part_oem=product.oem, part_name=product.name,
            type="OUT", quantity=item["base_quantity"], balance_after=stock[product.id],
            unit_price=q2(item["line_total"] / item["base_quantity"]) if item["base_quantity"] else item["price_usd"],
            total_amount=item["line_total"], customer_or_supplier=client_name,
            operator=operator, timestamp=utc_from_ve(created_at),
            reason=f"POS: {item['quantity']} {item['unit_label']}",
        ))
    record = {
        "order": order,
        "items": items,
        "splits": splits or {},
        "day": day,
        "client_name": client_name,
    }
    return order, items, record, {"base": total_base, "tax": total_tax, "igtf": igtf, "total": total}


def seed_refunds(
    session: Session, records: list[dict], stock: dict[int, int], rng_local: random.Random,
) -> list[dict]:
    refund_records: list[dict] = []
    candidates = [r for r in records if r["day"] <= END - timedelta(days=25)]
    # 100 devoluciones es razonable para 4.500 ventas, pero absurdo para el
    # perfil small (120 ventas). Escalar por volumen y dejar al menos 3.
    target_refunds = max(3, min(100, len(records) // 45))
    if len(candidates) < target_refunds:
        candidates = records
    selected = rng_local.sample(candidates, k=min(target_refunds, len(candidates)))
    for rec in selected:
        order: Order = rec["order"]
        if order.status != "COMPLETED":
            continue
        refund_day = rec["day"] + timedelta(days=rng_local.randint(3, 22))
        if refund_day > END:
            refund_day = END
        holidays = {date(2025, 12, 25), date(2026, 1, 1), date(2026, 5, 1)}
        while refund_day.weekday() == 6 or refund_day in holidays:
            refund_day += timedelta(days=1)
        if refund_day > END:
            refund_day = END
        refund_dt = datetime.combine(refund_day, time(rng_local.randint(9, 17), rng_local.randint(0, 59)))
        returned_paid = q2(order.paid_at_sale_usd or 0.0)
        reversed_debt = q2(float(order.total_usd) - returned_paid)
        if reversed_debt > 0 and order.client_id:
            client = session.get(Client, order.client_id)
            if client:
                client.debt = q2(max(0.0, float(client.debt) - reversed_debt))
        for item in rec["items"]:
            product = item["product"]
            stock[product.id] = stock[product.id] + item["base_quantity"]
            product.stock = stock[product.id]
            session.add(InventoryTransaction(
                part_id=product.id, part_oem=product.oem, part_name=product.name,
                type="REFUND", quantity=item["base_quantity"], balance_after=stock[product.id],
                unit_price=q2(item["line_total"] / item["base_quantity"]) if item["base_quantity"] else item["price_usd"],
                total_amount=item["line_total"], customer_or_supplier=f"Devolución {order.client_name}",
                operator=rng_local.choice(["admin", "Yohana", "Carlos", "María"]),
                timestamp=utc_from_ve(refund_dt), reason=f"POS refund: {item['quantity']} {item['unit_label']}",
            ))
        order.status = "REFUNDED"
        refund = OrderRefundRecord(
            order_id=order.id, client_id=order.client_id, refund_amount_usd=float(order.total_usd),
            returned_paid_usd=returned_paid, reversed_debt_usd=reversed_debt,
            created_at=refund_dt, created_by=rng_local.choice(["admin", "Yohana", "María"]),
        )
        session.add(refund)
        session.flush()
        for item in order.items:
            base_qty = float(item.base_quantity or item.quantity)
            item.refunded_quantity = item.quantity
            item.refunded_base_quantity = base_qty
            item.refunded_amount_usd = item.subtotal_usd
            session.add(item)
            session.add(OrderRefundLine(
                refund_id=refund.id,
                order_item_id=item.id,
                oem=item.oem,
                name=item.name,
                quantity=item.quantity,
                base_quantity=base_qty,
                amount_usd=item.subtotal_usd,
            ))
        refund_records.append({
            "day": refund_day,
            "order": order,
            "returned_paid": returned_paid,
            "splits": rec["splits"],
            "refund_amount": float(order.total_usd),
        })
    return refund_records


def create_client_payments(
    session: Session, clients: list[Client], records: list[dict], dates: list[date],
) -> list[dict]:
    payments: list[dict] = []
    by_client: dict[int, list[Order]] = defaultdict(list)
    for rec in records:
        order: Order = rec["order"]
        if order.client_id and order.status not in ("REFUNDED", "CANCELLED"):
            by_client[order.client_id].append(order)
    for client in clients:
        orders = by_client.get(client.id, [])
        if not orders or client.debt <= 0.01:
            continue
        first = min(order.created_at for order in orders).date()
        candidates = [d for d in dates if d >= first]
        if not candidates:
            continue
        n_payments = min(5, max(1, len(orders) // 6 + 1))
        payment_days = sorted(rng.sample(candidates, k=min(n_payments, len(candidates))))
        for index, pay_day in enumerate(payment_days):
            debt = float(client.debt)
            if debt <= 0.01:
                break
            # La última cuota tiende a liquidar; las demás dejan saldo para probar mora.
            if index == len(payment_days) - 1 and rng.random() < 0.25:
                amount = debt
            else:
                amount = q2(min(debt, max(8.0, debt * rng.uniform(0.18, 0.52))))
            if amount <= 0:
                continue
            method = rng.choices(
                ["Cash_USD", "Pago_Movil", "Zelle", "Transferencia"],
                weights=[40, 35, 12, 13], k=1,
            )[0]
            pay_dt = datetime.combine(pay_day, time(rng.randint(9, 17), rng.randint(0, 59)))
            utc_dt = utc_from_ve(pay_dt)
            payment = ClientPaymentRecord(
                client_id=client.id, client_name=client.name, amount_usd=amount,
                payment_method=method,
                reference_no=f"COB-{pay_day:%y%m%d}-{index:02d}",
                request_id=f"seed-pay-{client.id}-{pay_day.isoformat()}-{index}",
                notes="Abono de cliente (seed)",
                timestamp=utc_dt,
            )
            session.add(payment)
            session.flush()
            remaining = amount
            unpaid_orders = [o for o in orders if o.status not in ("REFUNDED", "CANCELLED") and o.payment_status != "PAID"]
            unpaid_orders.sort(key=lambda o: (o.due_date or o.created_at, o.id))
            for order in unpaid_orders:
                if remaining <= 0.01:
                    break
                order_total = float(order.total_usd)
                order_paid = float(order.paid_amount_usd or 0.0)
                order_unpaid = q2(order_total - order_paid)
                if order_unpaid <= 0.01:
                    continue
                allocated = q2(min(remaining, order_unpaid))
                order.paid_amount_usd = q2(order_paid + allocated)
                if order.paid_amount_usd >= order_total - 0.01:
                    order.payment_status = "PAID"
                    order.paid_amount_usd = order.total_usd
                else:
                    order.payment_status = "PARTIAL"
                remaining = q2(remaining - allocated)
                session.add(ClientPaymentAllocation(
                    payment_id=payment.id, order_id=order.id, amount_usd=allocated,
                    effective_date=pay_day, allocation_type="FIFO", reconstructed=False,
                    created_at=utc_dt,
                ))
            client.debt = q2(max(0.0, float(client.debt) - amount))
            payments.append({
                "day": pay_day, "amount": amount, "method": method, "client": client.name,
            })
    return payments


def create_supplier_payments(
    session: Session, suppliers: list[Supplier], pos: list[PurchaseOrder],
) -> list[dict]:
    payments: list[dict] = []
    by_supplier: dict[int, list[PurchaseOrder]] = defaultdict(list)
    for po in pos:
        by_supplier[po.supplier_id].append(po)
    for supplier in suppliers:
        supplier_pos = by_supplier.get(supplier.id, [])
        if not supplier_pos or supplier.debt_usd <= 0.01:
            continue
        for po in sorted(supplier_pos, key=lambda x: x.created_at or datetime.min):
            if po.status not in ("RECEIVED", "PARTIALLY_RECEIVED"):
                continue
            if rng.random() > 0.72:
                continue
            base_day = (po.received_at + timedelta(hours=4)).date() if po.received_at else (po.created_at.date() if po.created_at else START)
            pay_day = base_day + timedelta(days=rng.randint(8, 35))
            if pay_day > END:
                pay_day = END
            debt = float(supplier.debt_usd)
            if debt <= 0.01:
                break
            amount = q2(min(debt, max(40.0, float(po.received_amount_usd) * rng.uniform(0.55, 1.0))))
            if rng.random() < 0.22:
                amount = q2(min(debt, debt))
            method = rng.choices(["Transferencia", "Pago_Movil", "Cash_USD"], weights=[55, 30, 15], k=1)[0]
            pay_dt = utc_from_ve(datetime.combine(pay_day, time(10, 0)))
            payment = SupplierPaymentRecord(
                supplier_id=supplier.id, supplier_name=supplier.name, amount_usd=amount,
                currency="USD", original_amount=amount, exchange_rate=1.0,
                payment_method=method, reference_no=f"PAG-{pay_day:%y%m%d}-{len(payments):03d}",
                notes="Pago a proveedor (seed)", created_at=pay_dt,
            )
            session.add(payment)
            session.flush()
            remaining = amount
            unpaid = [p for p in supplier_pos if p.status in ("RECEIVED", "PARTIALLY_RECEIVED") and p.payment_status != "PAID"]
            unpaid.sort(key=lambda p: p.created_at or datetime.min)
            for po_item in unpaid:
                if remaining <= 0.01:
                    break
                payable = q2(po_item.payable_amount_usd)
                paid = float(po_item.paid_amount_usd or 0.0)
                unpaid_amount = q2(payable - paid)
                if unpaid_amount <= 0.01:
                    continue
                allocated = q2(min(remaining, unpaid_amount))
                po_item.paid_amount_usd = q2(paid + allocated)
                if po_item.paid_amount_usd >= payable - 0.009:
                    po_item.payment_status = "PAID"
                    po_item.paid_amount_usd = payable
                else:
                    po_item.payment_status = "PARTIAL"
                remaining = q2(remaining - allocated)
                session.add(SupplierPaymentAllocation(
                    payment_id=payment.id, purchase_order_id=po_item.id, amount_usd=allocated,
                    effective_date=pay_day, allocation_type="FIFO", reconstructed=False,
                    created_at=pay_dt,
                ))
            supplier.debt_usd = q2(max(0.0, float(supplier.debt_usd) - amount))
            payments.append({"day": pay_day, "amount": amount, "supplier": supplier.name})
    return payments


def create_quotes(session: Session, records: list[dict], clients: list[Client], operators: list[str]) -> None:
    all_days = [r["day"] for r in records]
    # 72 convertidas: la cotización precede la orden y queda enlazada.
    converted = rng.sample(records, k=min(72, len(records)))
    for index, rec in enumerate(converted, 1):
        order: Order = rec["order"]
        quote_day = rec["day"] - timedelta(days=rng.randint(1, 5))
        quote_dt = datetime.combine(quote_day, time(rng.randint(9, 17), rng.randint(0, 59)))
        items = []
        for item in rec["items"]:
            product = item["product"]
            items.append({
                "oem": product.oem, "name": product.name, "brand": product.brand,
                "quantity": item["quantity"], "price": item["price_usd"],
            })
        session.add(QuotationRecord(
            quotation_no=f"QT-{quote_day:%y%m%d}-{index:04d}",
            client_id=order.client_id,
            client_name=order.client_name,
            operator=rng.choice(operators),
            total_usd=float(order.total_usd),
            total_bs=float(order.total_bs),
            bcv_rate=float(order.bcv_rate),
            lang=rng.choice(["es", "es", "es", "en", "zh"]),
            items_json=json.dumps(items, ensure_ascii=False),
            timestamp=utc_from_ve(quote_dt),
            converted_order_id=order.id,
            converted_at=utc_from_ve(order.created_at),
        ))
    # Cotizaciones no convertidas
    for index in range(72, 180):
        quote_day = rng.choice(all_days)
        quote_dt = datetime.combine(quote_day, time(rng.randint(8, 18), rng.randint(0, 59)))
        client = rng.choice(clients)
        count = rng.randint(1, 5)
        items = []
        total = 0.0
        for _ in range(count):
            product = rng.choice([r["items"][0]["product"] for r in records if r["items"]])
            qty = rng.randint(1, 6)
            price = q2(product.price * rng.uniform(0.96, 1.0))
            total += q2(price * qty)
            items.append({"oem": product.oem, "name": product.name, "brand": product.brand,
                          "quantity": qty, "price": price})
        rate = rate_for(quote_day)
        session.add(QuotationRecord(
            quotation_no=f"QT-{quote_day:%y%m%d}-{index + 1:04d}",
            client_id=client.id, client_name=client.name,
            operator=rng.choice(operators), total_usd=q2(total),
            total_bs=q2(total * rate), bcv_rate=rate,
            lang=rng.choice(["es", "es", "es", "en", "zh"]),
            items_json=json.dumps(items, ensure_ascii=False),
            timestamp=utc_from_ve(quote_dt),
        ))


def create_expenses(session: Session, days: list[date], operators: list[str]) -> None:
    # Recurrentes mensuales + gastos variables.
    for month in range(12):
        y = START.year + (START.month - 1 + month) // 12
        m = (START.month - 1 + month) % 12 + 1
        for cat, amount, day_num, desc in [
            ("Alquiler", 350.0, 1, "Alquiler del local comercial"),
            ("Nómina", 1250.0, 28, "Pago de nómina mensual"),
            ("Servicios", 130.0, 10, "Electricidad y agua"),
            ("Comunicaciones", 65.0, 12, "Internet y telefonía"),
            ("Publicidad", 110.0, 15, "Publicidad en redes sociales"),
            ("Mantenimiento", 80.0, 20, "Mantenimiento de equipos"),
        ]:
            try:
                expense_day = date(y, m, min(day_num, 28))
            except ValueError:
                continue
            if expense_day < START or expense_day > END:
                continue
            rate = rate_for(expense_day)
            cur = "USD"
            amount_value = amount
            session.add(Expense(
                category=cat, description=desc, amount=amount_value, currency=cur,
                exchange_rate=rate,
                payment_method="Cash_BS" if cur != "USD" else rng.choice(["Cash_USD", "Transferencia"]),
                receipt_url="", created_by=rng.choice(operators),
                expense_date=expense_day.isoformat(),
                created_at=utc_from_ve(datetime.combine(expense_day, time(10, 0))),
            ))
    # 178 gastos variables: combustible, fletes, insumos, reparaciones.
    variable_desc = [
        ("Transporte", "Flete de mercancía", (15, 80)),
        ("Suministros", "Compra de bolsas y etiquetas", (5, 30)),
        ("Mantenimiento", "Reparación de equipos", (20, 120)),
        ("Servicios", "Recarga de gasolina", (10, 45)),
        ("Seguridad", "Monitoreo y vigilancia", (25, 70)),
        ("Impuestos", "Tasa municipal", (10, 60)),
        ("Comunicaciones", "Recarga de teléfono", (3, 18)),
        ("Publicidad", "Impresión de volantes", (8, 35)),
    ]
    for _ in range(178):
        expense_day = rng.choice(days)
        cat, desc, (lo, hi) = rng.choice(variable_desc)
        rate = rate_for(expense_day)
        if rng.random() < 0.22:
            cur = "VES"
            amount_value = q2(rng.uniform(lo, hi) * rate)
        else:
            cur = "USD"
            amount_value = q2(rng.uniform(lo, hi))
        session.add(Expense(
            category=cat, description=desc, amount=amount_value, currency=cur,
            exchange_rate=rate,
            payment_method=(
                rng.choice(["Cash_BS", "Pago_Movil", "Transferencia"])
                if cur != "USD"
                else rng.choice(["Cash_USD", "Zelle", "Transferencia"])
            ),
            receipt_url="", created_by=rng.choice(operators),
            expense_date=expense_day.isoformat(),
            created_at=utc_from_ve(datetime.combine(expense_day, time(rng.randint(9, 18), rng.randint(0, 59)))),
        ))


def create_wallets(session: Session, clients: list[Client]) -> None:
    wallet_clients = clients[:20]
    for index, client in enumerate(wallet_clients, 1):
        wallet = Wallet(
            customer_phone=client.phone, customer_id=client.id, currency="USD",
            balance=Decimal("0"), created_at=utc_from_ve(datetime.combine(START, time(9, 0))),
            updated_at=utc_from_ve(datetime.combine(START, time(9, 0))),
        )
        session.add(wallet)
        session.flush()
        balance = Decimal("0")
        entries = rng.randint(2, 5)
        for n in range(entries):
            day = rng.choice([d for d in open_dates() if d <= END])
            amount = Decimal(str(q2(rng.uniform(3, 35))))
            if n == 0:
                tx_type = "credit"
                balance += amount
            else:
                tx_type = "debit" if rng.random() < 0.55 else "credit"
                balance += -amount if tx_type == "debit" else amount
                if balance < 0:
                    tx_type = "credit"
                    balance += amount * 2
            if tx_type == "debit":
                signed = -amount
            else:
                signed = amount
            session.add(WalletLedger(
                wallet_id=wallet.id, tx_type=tx_type, amount=signed, balance_after=balance,
                ref_type="SEED", ref_id=f"W{index}-{n}-{day.isoformat()}",
                note="Saldo inicial / ajuste de prueba",
                created_at=utc_from_ve(datetime.combine(day, time(rng.randint(9, 17), rng.randint(0, 59)))),
            ))
        wallet.balance = balance
        wallet.updated_at = utc_from_ve(datetime.combine(END, time(18, 0)))
        session.add(wallet)


def create_held_orders(session: Session, records: list[dict]) -> None:
    for index in range(15):
        rec = rng.choice(records)
        items = [
            {"oem": item["product"].oem, "name": item["product"].name, "brand": item["product"].brand,
             "quantity": item["quantity"], "price": item["price_usd"]}
            for item in rec["items"]
        ]
        day = END - timedelta(days=rng.randint(0, 20))
        session.add(HeldOrder(
            hold_no=f"HOLD-{day:%Y%m%d}-{index:03d}",
            client_name=rec["client_name"],
            payment_method=rng.choice(["CASH_USD", "PAGO_MOVIL", "ZELLE"]),
            items_json=json.dumps(items, ensure_ascii=False),
            total_amount=q2(sum(item["price"] * item["quantity"] for item in items)),
            timestamp=datetime.combine(day, time(rng.randint(9, 17), rng.randint(0, 59))).strftime("%Y-%m-%d %H:%M:%S"),
        ))


def create_audit_logs(session: Session, days: list[date], operators: list[str]) -> None:
    actions = [
        ("POS_ORDER", "Venta POS completada"),
        ("CLIENT_PAYMENT", "Cobro de cliente registrado"),
        ("SUPPLIER_PAYMENT", "Pago a proveedor registrado"),
        ("EXPENSE_CREATE", "Gasto registrado"),
        ("REFUND", "Devolución procesada"),
        ("SHIFT_HANDOVER", "Cierre de caja archivado"),
        ("CREATE_PURCHASE_ORDER", "Orden de compra creada"),
        ("RECEIVE_PURCHASE_ORDER", "Recepción de compra registrada"),
        ("PRICE_ADJUST", "Ajuste de precios aplicado"),
    ]
    for _ in range(1250):
        day = rng.choice(days)
        action, desc = rng.choice(actions)
        session.add(AuditLog(
            username=rng.choice(operators), role="cashier" if rng.random() > 0.25 else "manager",
            action=action, details=desc,
            ip_address=f"192.168.1.{rng.randint(2, 60)}",
            created_at=datetime.combine(day, time(rng.randint(8, 19), rng.randint(0, 59), rng.randint(0, 59))).strftime("%Y-%m-%d %H:%M:%S"),
        ))



def recompute_inventory_balances(session: Session, products: list[Product]) -> None:
    """Recalcula balance_after en orden cronológico real.

    Las devoluciones se crean al final del proceso, pero pertenecen a fechas
    pasadas. Sin este paso, el balance_after de la devolución queda calculado
    con el stock final y el historial deja de cuadrar contra products.stock.
    """
    transactions = session.exec(
        select(InventoryTransaction).order_by(
            InventoryTransaction.timestamp.asc(), InventoryTransaction.id.asc()
        )
    ).all()
    running: dict[int, int] = defaultdict(int)
    progress = ProgressBar(len(transactions), "库存")
    for index, tx in enumerate(transactions, 1):
        if tx.part_id is None:
            progress.update(index)
            continue
        signed = tx.quantity if tx.type in ("IN", "PURCHASE_RECEIVE", "REFUND") else -tx.quantity
        running[tx.part_id] += signed
        tx.balance_after = running[tx.part_id]
        session.add(tx)
        progress.update(index)
    for product in products:
        product.stock = running.get(product.id, 0)
        session.add(product)
    session.commit()
    progress.close(f"movimientos={len(transactions):,}")

def seed() -> None:
    days = open_dates()
    counts = daily_order_counts(days)
    planned_orders = sum(counts.values())
    with Session(engine, expire_on_commit=False) as session:
        retained_rows = fiscal_retention_rows(session)
        assert_seed_safe(retained_rows)
        print("正在清理未关联税控记录的业务行...")
        clear_model_rows(session, BUSINESS_TABLES, retained_rows)
        session.commit()

        ensure_catalogs(session)
        operators = ensure_staff(session)
        settings = session.get(SystemSettings, 1)
        if settings:
            print(f"保留公司配置：{settings.company_name} / BCV {settings.bcv_rate}")

        total_products = PRODUCTS_PER_CATEGORY * len(CATEGORY_CODES)
        print(f"正在创建 {total_products:,} 个商品、单位和价格...")
        products, units_by_product, price_rows, _unit_names = seed_products(session)
        suppliers, clients = seed_suppliers_and_clients(session)

        # 采购单价围绕“初始成本”波动，不能用已被加权平均抬高的当前成本，
        # 否则多次入库会复利式推高成本，最终让毛利变成负数。
        base_costs = {p.oem: float(p.cost_price) for p in products}
        stock = {p.id: int(p.stock) for p in products}
        for product in products:
            session.add(InventoryTransaction(
                part_id=product.id, part_oem=product.oem, part_name=product.name,
                type="IN", quantity=product.stock, balance_after=product.stock,
                unit_price=product.cost_price, total_amount=q2(product.cost_price * product.stock),
                customer_or_supplier="Inventario inicial", operator="admin",
                timestamp=utc_from_ve(datetime.combine(START, time(0, 5))),
                reason="Inventario inicial",
            ))
        session.commit()

        # Popularidad: Pareto + productos estrella.
        weights = [
            rng.paretovariate(1.28) / ((1.0 + max(1.0, product.price)) ** 0.52)
            for product in products
        ]
        for _ in range(80):
            weights[rng.randrange(len(weights))] *= rng.uniform(1.8, 3.2)
        for index, product in enumerate(products):
            if not product.is_active:
                weights[index] = 0.0001
        product_cum_weights = list(accumulate(weights))

        # Fechas de compra: TARGET_POS programadas + últimas 5 pendientes.
        # Se permite más de una compra por día cuando el objetivo supera los
        # días hábiles disponibles, para que el perfil huge no quede truncado.
        available_po_days = days[7:-6]
        pending_pos = min(5, max(1, TARGET_POS))
        planned_pos = max(0, TARGET_POS - pending_pos)
        pending_days = days[-pending_pos:]

        def po_status() -> str:
            if rng.random() < 0.05:
                return "CANCELLED"
            if rng.random() < 0.08:
                return "PARTIALLY_RECEIVED"
            return "RECEIVED"

        po_plan: dict[date, list[str]] = defaultdict(list)
        if planned_pos and not available_po_days:
            raise ValueError("No hay días hábiles para programar compras.")
        if available_po_days:
            base, extra = divmod(planned_pos, len(available_po_days))
            for day in available_po_days:
                po_plan[day].extend(po_status() for _ in range(base))
            for day in rng.sample(available_po_days, k=extra):
                po_plan[day].append(po_status())
        for day in pending_days:
            po_plan[day].append("PENDING")
        planned_purchases = sum(len(items) for items in po_plan.values())

        # Ajustes de precios al inicio de la fecha hábil correspondiente.
        adjustment_at: dict[date, list[tuple[str, float]]] = defaultdict(list)
        for adj_day, category, factor in PRICE_ADJUSTMENTS:
            target = next((d for d in days if d >= adj_day), None)
            if target:
                adjustment_at[target].append((category, factor))

        records: list[dict] = []
        pos: list[PurchaseOrder] = []
        po_seq = 0
        total_work = planned_purchases + planned_orders
        progress = ProgressBar(total_work, "销售")
        work_done = 0
        print(
            f"正在生成每日流水（{len(days)} 天，"
            f"{planned_orders:,} 销售，{planned_purchases:,} 采购）..."
        )
        for day in days:
            for category, factor in adjustment_at.get(day, []):
                apply_price_adjustment(session, products, price_rows, day, category, factor, "admin")

            for purchase_status in po_plan.get(day, []):
                po_seq += 1
                pos.append(create_purchase(
                    session, day, suppliers, products, stock, operators,
                    purchase_status, po_seq, base_costs,
                ))
                work_done += 1
                progress.update(work_done, f"{day.isoformat()} 采购")

            rate = rate_for(day)
            for sequence in range(1, counts[day] + 1):
                result = create_order(
                    session, day, sequence, products, units_by_product, stock, clients,
                    operators, rate, product_cum_weights,
                )
                if result:
                    records.append(result[2])
                work_done += 1
                progress.update(work_done, f"{day.isoformat()} 销售")
                if work_done % 500 == 0:
                    session.commit()

        session.commit()
        progress.close(f"采购={len(pos):,} 销售={len(records):,}")
        print(f"销售已创建：{len(records)} / 目标 {TARGET_ORDERS}")

        refunds = seed_refunds(session, records, stock, rng)
        session.commit()
        print(f"退款：{len(refunds)}")

        client_payments = create_client_payments(session, clients, records, days)
        session.commit()
        print(f"客户收款：{len(client_payments)}")

        supplier_payments = create_supplier_payments(session, suppliers, pos)
        session.commit()
        print(f"供应商付款：{len(supplier_payments)}")

        create_quotes(session, records, clients, operators)
        create_expenses(session, days, operators)
        create_wallets(session, clients)
        create_held_orders(session, records)
        create_audit_logs(session, days, operators)
        session.commit()

        # Cierres de caja: ventas del día + cobros - devoluciones, con diferencias reales.
        day_channels: dict[date, dict[str, float]] = defaultdict(lambda: {
            "cash_usd": 0.0, "cash_bs": 0.0, "card_pos": 0.0, "pago_movil": 0.0,
            "transfer_bs": 0.0, "zelle": 0.0, "usdt": 0.0,
            "base": 0.0, "tax": 0.0, "igtf": 0.0, "total": 0.0,
        })
        for rec in records:
            order: Order = rec["order"]
            day = rec["day"]
            bucket = day_channels[day]
            bucket["base"] += float(order.base_amount_usd or 0)
            bucket["tax"] += float(order.tax_amount_usd or 0)
            bucket["igtf"] += float(order.igtf_amount_usd or 0)
            bucket["total"] += float(order.total_usd or 0)
            splits = rec["splits"]
            for key, channel in (("cashUsd", "cash_usd"), ("cashBs", "cash_bs"), ("cardPos", "card_pos"),
                                 ("pagoMovil", "pago_movil"), ("transferBs", "transfer_bs"),
                                 ("zelle", "zelle"), ("usdt", "usdt")):
                bucket[channel] += float(splits.get(key) or 0)

        for refund in refunds:
            day = refund["day"]
            bucket = day_channels[day]
            splits = refund["splits"] or {}
            returned = refund["returned_paid"]
            total_paid = sum(float(v or 0) for v in splits.values())
            if total_paid <= 0:
                continue
            for key, channel in (("cashUsd", "cash_usd"), ("cashBs", "cash_bs"), ("cardPos", "card_pos"),
                                 ("pagoMovil", "pago_movil"), ("transferBs", "transfer_bs"),
                                 ("zelle", "zelle"), ("usdt", "usdt")):
                amount = float(splits.get(key) or 0)
                if amount > 0:
                    bucket[channel] -= amount * (returned / total_paid)

        for payment in client_payments:
            day = payment["day"]
            bucket = day_channels[day]
            amount = float(payment["amount"])
            method = payment["method"]
            if method == "Cash_USD":
                bucket["cash_usd"] += amount
            elif method == "Zelle":
                bucket["zelle"] += amount
            elif method == "Pago_Movil":
                bucket["pago_movil"] += amount * rate_for(day)
            else:
                bucket["transfer_bs"] += amount * rate_for(day)

        for day in days:
            bucket = day_channels.get(day)
            if not bucket or bucket["total"] <= 0:
                continue
            rate = rate_for(day)
            system_cash = q2(bucket["cash_usd"])
            system_zelle = q2(bucket["zelle"])
            system_pm = q2(bucket["pago_movil"])
            system_transfer = q2(bucket["transfer_bs"])
            system_usdt = q2(bucket["usdt"])
            system_card = q2(bucket["card_pos"])
            system_cash_bs = q2(bucket["cash_bs"])
            actual_cash = q2(max(0.0, system_cash + rng.uniform(-3.5, 3.5)))
            actual_zelle = q2(max(0.0, system_zelle + rng.uniform(-0.3, 0.3)))
            actual_pm = q2(max(0.0, system_pm * rng.uniform(0.997, 1.003)))
            actual_transfer = q2(max(0.0, system_transfer * rng.uniform(0.997, 1.003)))
            actual_usdt = q2(max(0.0, system_usdt + rng.uniform(-0.2, 0.2)))
            actual_card = q2(max(0.0, system_card * rng.uniform(0.997, 1.003)))
            actual_cash_bs = q2(max(0.0, system_cash_bs * rng.uniform(0.997, 1.003)))
            close_time = time(13, 30) if day in (date(2025, 12, 24), date(2025, 12, 31)) else time(19, 45)
            notes = ""
            diff_cash = actual_cash - system_cash
            if abs(diff_cash) > 2.0:
                notes = "Faltante de caja" if diff_cash < 0 else "Sobrante de caja"
            session.add(CashRegisterSession(
                closed_at=datetime.combine(day, close_time).strftime("%Y-%m-%d %H:%M"),
                operator=rng.choice(operators), bcv_rate_snapshot=rate,
                total_base_amount_usd=q2(bucket["base"]), total_iva_amount_usd=q2(bucket["tax"]),
                total_igtf_amount_usd=q2(bucket["igtf"]),
                system_cash_usd=system_cash, system_zelle=system_zelle,
                system_pago_movil=system_pm, system_transfer_bs=system_transfer,
                system_usdt=system_usdt, system_card_pos=system_card, system_cash_bs=system_cash_bs,
                actual_cash_usd=actual_cash, actual_zelle=actual_zelle,
                actual_pago_movil=actual_pm, actual_transfer_bs=actual_transfer,
                actual_usdt=actual_usdt, actual_card_pos=actual_card, actual_cash_bs=actual_cash_bs,
                total_revenue_usd=q2(bucket["total"]), notes=notes,
            ))
        session.commit()

        # Recalcular el kardex completo y reflejar stock final.
        recompute_inventory_balances(session, products)
        print("库存流水已按时间顺序重算。")

        print("\n数据表汇总：")
        for table in BUSINESS_TABLES + sorted(CONFIG_TABLES) + sorted(FISCAL_TABLES):
            count = session.exec(text(f'SELECT COUNT(*) FROM "{table}"')).one()[0]
            print(f"  {table}: {count}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Ejecutar la carga (sin esto es solo dry-run)")
    parser.add_argument("--orders", type=int, help="Número de ventas (default: 4500)")
    parser.add_argument("--purchase-orders", type=int, help="Número de compras (default: 150)")
    parser.add_argument(
        "--products-per-category", type=int, help="SKU por categoría (default: 50; 12 categorías)"
    )
    parser.add_argument("--clients", type=int, help="Número de clientes (default: 80)")
    args = parser.parse_args()

    if args.orders is not None:
        TARGET_ORDERS = args.orders
    if args.purchase_orders is not None:
        TARGET_POS = args.purchase_orders
    if args.products_per_category is not None:
        PRODUCTS_PER_CATEGORY = args.products_per_category
    if args.clients is not None:
        CLIENTS_TARGET = args.clients

    for label, value in (
        ("ventas", TARGET_ORDERS),
        ("compras", TARGET_POS),
        ("SKU por categoría", PRODUCTS_PER_CATEGORY),
        ("clientes", CLIENTS_TARGET),
    ):
        if value < 1:
            parser.error(f"{label} debe ser >= 1")

    if not args.apply:
        print(
            f"PERFIL: {PRODUCTS_PER_CATEGORY * 12} SKU / 25 proveedores / "
            f"{CLIENTS_TARGET} clientes / 5 operadores"
        )
        print(f"PERIODO: {START} .. {END}")
        print(f"OBJETIVO: {TARGET_ORDERS} ventas / {TARGET_POS} compras / 1 año")
        print("No se modificó la base. Ejecute con --apply para cargar.")
        sys.exit(0)
    seed()
