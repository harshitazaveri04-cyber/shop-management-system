import sqlite3
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional, Sequence

from utils.calculations import calculate_line_total_paise
from utils.validators import validate_money_paise, validate_quantity


DEFAULT_DATABASE_PATH = Path(__file__).resolve().parent / "data" / "kadaimate.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL COLLATE NOCASE,
    category TEXT NOT NULL,
    quantity REAL NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    unit TEXT NOT NULL,
    price_paise INTEGER NOT NULL CHECK (price_paise >= 0),
    minimum_stock REAL NOT NULL DEFAULT 0 CHECK (minimum_stock >= 0),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_products_active_name
    ON products(name COLLATE NOCASE) WHERE is_active = 1;
CREATE INDEX IF NOT EXISTS idx_products_active ON products(is_active);

CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL COLLATE NOCASE,
    phone TEXT,
    created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_customers_phone
    ON customers(phone) WHERE phone IS NOT NULL AND phone != '';

CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_id TEXT NOT NULL UNIQUE,
    idempotency_key TEXT UNIQUE,
    customer_id INTEGER REFERENCES customers(id) ON DELETE SET NULL,
    customer_name TEXT,
    payment_method TEXT NOT NULL CHECK (payment_method IN ('Cash', 'UPI', 'Credit')),
    total_paise INTEGER NOT NULL CHECK (total_paise >= 0),
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sales_created_at ON sales(created_at);

CREATE TABLE IF NOT EXISTS sale_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id INTEGER NOT NULL REFERENCES sales(id) ON DELETE CASCADE,
    product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
    product_name TEXT NOT NULL,
    quantity REAL NOT NULL CHECK (quantity > 0),
    unit TEXT NOT NULL,
    unit_price_paise INTEGER NOT NULL CHECK (unit_price_paise >= 0),
    line_total_paise INTEGER NOT NULL CHECK (line_total_paise >= 0)
);
CREATE INDEX IF NOT EXISTS idx_sale_items_sale_id ON sale_items(sale_id);

CREATE TABLE IF NOT EXISTS ledger_transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE RESTRICT,
    transaction_type TEXT NOT NULL CHECK (transaction_type IN ('CREDIT', 'PAYMENT')),
    amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
    note TEXT NOT NULL DEFAULT '',
    sale_id INTEGER REFERENCES sales(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ledger_customer_created
    ON ledger_transactions(customer_id, created_at);
"""


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class _ClosingConnection(sqlite3.Connection):
    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


def connect(db_path: Optional[Path] = None) -> sqlite3.Connection:
    path = Path(db_path or DEFAULT_DATABASE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path), timeout=10, factory=_ClosingConnection)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


def initialize_database(
    db_path: Optional[Path] = None, seed_demo: bool = True
) -> None:
    with connect(db_path) as connection:
        connection.executescript(SCHEMA)
        if seed_demo and connection.execute(
            "SELECT COUNT(*) FROM products"
        ).fetchone()[0] == 0:
            _seed_demo_data(connection)


def _seed_demo_data(connection: sqlite3.Connection) -> None:
    now = _now()
    products = [
        ("Ponni Rice", "Grains", 48, "kg", 6250, 10),
        ("Toor Dal", "Pulses", 18, "kg", 14200, 5),
        ("Cooking Oil", "Oils", 22, "litre", 16800, 5),
        ("Bath Soap", "Household", 7, "pieces", 3200, 12),
        ("Wheat Flour", "Grains", 16, "kg", 5200, 6),
        ("Tea Powder", "Beverages", 9, "packets", 8500, 4),
        ("Sugar", "Essentials", 26, "kg", 4600, 8),
        ("Milk", "Dairy", 30, "litre", 5800, 10),
    ]
    connection.executemany(
        """INSERT INTO products
           (name, category, quantity, unit, price_paise, minimum_stock, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        [(*product, now, now) for product in products],
    )
    connection.execute(
        "INSERT INTO customers (name, phone, created_at) VALUES (?, ?, ?)",
        ("Meena Stores", "9876543210", now),
    )
    customer_id = connection.execute(
        "SELECT id FROM customers WHERE phone = ?", ("9876543210",)
    ).fetchone()["id"]

    sample_sales = [
        (date.today() - timedelta(days=6), "Ponni Rice", 2, 12500),
        (date.today() - timedelta(days=3), "Cooking Oil", 1, 16800),
        (date.today() - timedelta(days=1), "Toor Dal", 1, 14200),
        (date.today(), "Ponni Rice", 3, 18750),
        (date.today(), "Bath Soap", 2, 6400),
    ]
    for sale_date, product_name, quantity, total_paise in sample_sales:
        product = connection.execute(
            "SELECT id, unit, price_paise FROM products WHERE name = ?",
            (product_name,),
        ).fetchone()
        if product is None:
            continue
        transaction_id = f"DEMO-{uuid.uuid4().hex[:10].upper()}"
        created_at = datetime.combine(sale_date, datetime.min.time()).replace(
            hour=10, minute=30
        ).isoformat(timespec="seconds")
        sale_cursor = connection.execute(
            """INSERT INTO sales
               (transaction_id, customer_name, payment_method, total_paise, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (transaction_id, "Demo customer", "Cash", total_paise, created_at),
        )
        unit_price = product["price_paise"]
        connection.execute(
            """INSERT INTO sale_items
               (sale_id, product_id, product_name, quantity, unit,
                unit_price_paise, line_total_paise)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                sale_cursor.lastrowid,
                product["id"],
                product_name,
                quantity,
                product["unit"],
                unit_price,
                total_paise,
            ),
        )
        connection.execute(
            "UPDATE products SET quantity = quantity - ? WHERE id = ?",
            (quantity, product["id"]),
        )

    connection.execute(
        """INSERT INTO ledger_transactions
           (customer_id, transaction_type, amount_paise, note, created_at)
           VALUES (?, 'CREDIT', ?, ?, ?)""",
        (customer_id, 185000, "Opening demo credit", now),
    )
    connection.execute(
        """INSERT INTO ledger_transactions
           (customer_id, transaction_type, amount_paise, note, created_at)
           VALUES (?, 'PAYMENT', ?, ?, ?)""",
        (customer_id, 50000, "Demo payment received", now),
    )


def list_products(
    db_path: Optional[Path] = None, include_inactive: bool = False
) -> list[sqlite3.Row]:
    condition = "" if include_inactive else "WHERE is_active = 1"
    with connect(db_path) as connection:
        return connection.execute(
            f"""SELECT id, name, category, quantity, unit, price_paise,
                       minimum_stock, is_active, created_at, updated_at
                FROM products {condition} ORDER BY name COLLATE NOCASE"""
        ).fetchall()


def list_low_stock_products(db_path: Optional[Path] = None) -> list[sqlite3.Row]:
    with connect(db_path) as connection:
        return connection.execute(
            """SELECT id, name, category, quantity, unit, minimum_stock
               FROM products WHERE is_active = 1 AND quantity <= minimum_stock
               ORDER BY (minimum_stock - quantity) DESC, name COLLATE NOCASE"""
        ).fetchall()


def add_product(
    name: str,
    category: str,
    quantity: float,
    unit: str,
    price_paise: int,
    minimum_stock: float,
    db_path: Optional[Path] = None,
) -> int:
    name, category = name.strip(), category.strip()
    if not name or not category:
        raise ValueError("Product name and category are required.")
    validate_quantity(quantity, "Available quantity", allow_zero=True)
    validate_quantity(minimum_stock, "Minimum stock", allow_zero=True)
    validate_money_paise(price_paise, "Selling price", allow_zero=True)
    now = _now()
    try:
        with connect(db_path) as connection:
            cursor = connection.execute(
                """INSERT INTO products
                   (name, category, quantity, unit, price_paise, minimum_stock,
                    created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    name,
                    category,
                    quantity,
                    unit,
                    price_paise,
                    minimum_stock,
                    now,
                    now,
                ),
            )
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        if "products.name" in str(exc) or "UNIQUE constraint failed: products.name" in str(exc):
            raise ValueError("An active product with that name already exists.") from exc
        raise


def update_product(
    product_id: int,
    name: str,
    category: str,
    quantity: float,
    unit: str,
    price_paise: int,
    minimum_stock: float,
    db_path: Optional[Path] = None,
) -> None:
    if not name.strip() or not category.strip():
        raise ValueError("Product name and category are required.")
    validate_quantity(quantity, "Available quantity", allow_zero=True)
    validate_quantity(minimum_stock, "Minimum stock", allow_zero=True)
    validate_money_paise(price_paise, "Selling price", allow_zero=True)
    try:
        with connect(db_path) as connection:
            cursor = connection.execute(
                """UPDATE products SET name = ?, category = ?, quantity = ?,
                   unit = ?, price_paise = ?, minimum_stock = ?, updated_at = ?
                   WHERE id = ? AND is_active = 1""",
                (
                    name.strip(),
                    category.strip(),
                    quantity,
                    unit,
                    price_paise,
                    minimum_stock,
                    _now(),
                    product_id,
                ),
            )
            if cursor.rowcount == 0:
                raise ValueError("Product not found or no longer active.")
    except sqlite3.IntegrityError as exc:
        if "products.name" in str(exc) or "UNIQUE constraint failed: products.name" in str(exc):
            raise ValueError("An active product with that name already exists.") from exc
        raise


def deactivate_product(product_id: int, db_path: Optional[Path] = None) -> None:
    with connect(db_path) as connection:
        cursor = connection.execute(
            """UPDATE products SET is_active = 0, updated_at = ?
               WHERE id = ? AND is_active = 1""",
            (_now(), product_id),
        )
        if cursor.rowcount == 0:
            raise ValueError("Product not found or already deleted.")


def list_customers(
    search: str = "", db_path: Optional[Path] = None
) -> list[sqlite3.Row]:
    with connect(db_path) as connection:
        return connection.execute(
            """SELECT c.id, c.name, c.phone, c.created_at,
                      COALESCE(SUM(CASE
                          WHEN l.transaction_type = 'CREDIT' THEN l.amount_paise
                          ELSE -l.amount_paise END), 0) AS balance_paise
               FROM customers c
               LEFT JOIN ledger_transactions l ON l.customer_id = c.id
               WHERE c.name LIKE ? OR COALESCE(c.phone, '') LIKE ?
               GROUP BY c.id ORDER BY c.name COLLATE NOCASE""",
            (f"%{search.strip()}%", f"%{search.strip()}%"),
        ).fetchall()


def add_customer(name: str, phone: str = "", db_path: Optional[Path] = None) -> int:
    name = name.strip()
    phone = phone.strip() or None
    if not name:
        raise ValueError("Customer name is required.")
    if phone and not phone.isdigit():
        raise ValueError("Phone number must contain digits only.")
    try:
        with connect(db_path) as connection:
            cursor = connection.execute(
                "INSERT INTO customers (name, phone, created_at) VALUES (?, ?, ?)",
                (name, phone, _now()),
            )
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        if "customers.phone" in str(exc):
            raise ValueError("That phone number is already on another customer.") from exc
        raise


def get_customer_balance(
    customer_id: int, db_path: Optional[Path] = None
) -> int:
    with connect(db_path) as connection:
        row = connection.execute(
            """SELECT COALESCE(SUM(CASE
                       WHEN transaction_type = 'CREDIT' THEN amount_paise
                       ELSE -amount_paise END), 0) AS balance
               FROM ledger_transactions WHERE customer_id = ?""",
            (customer_id,),
        ).fetchone()
        return int(row["balance"])


def record_ledger_transaction(
    customer_id: int,
    transaction_type: str,
    amount_paise: int,
    note: str = "",
    db_path: Optional[Path] = None,
) -> int:
    kind = transaction_type.strip().upper()
    if kind not in {"CREDIT", "PAYMENT"}:
        raise ValueError("Transaction type must be Credit or Payment.")
    validate_money_paise(amount_paise, "Amount")
    with connect(db_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        customer = connection.execute(
            "SELECT id FROM customers WHERE id = ?", (customer_id,)
        ).fetchone()
        if customer is None:
            raise ValueError("Customer was not found.")
        if kind == "PAYMENT":
            balance = connection.execute(
                """SELECT COALESCE(SUM(CASE
                           WHEN transaction_type = 'CREDIT' THEN amount_paise
                           ELSE -amount_paise END), 0) AS balance
                   FROM ledger_transactions WHERE customer_id = ?""",
                (customer_id,),
            ).fetchone()["balance"]
            if amount_paise > balance:
                raise ValueError("Payment cannot exceed the customer's outstanding balance.")
        cursor = connection.execute(
            """INSERT INTO ledger_transactions
               (customer_id, transaction_type, amount_paise, note, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (customer_id, kind, amount_paise, note.strip(), _now()),
        )
        return int(cursor.lastrowid)


def get_customer_history(
    customer_id: int, db_path: Optional[Path] = None
) -> list[sqlite3.Row]:
    with connect(db_path) as connection:
        return connection.execute(
            """SELECT id, transaction_type, amount_paise, note, sale_id, created_at
               FROM ledger_transactions WHERE customer_id = ?
               ORDER BY created_at DESC, id DESC""",
            (customer_id,),
        ).fetchall()


def create_sale(
    items: Sequence[dict],
    payment_method: str = "Cash",
    customer_id: Optional[int] = None,
    customer_name: str = "",
    idempotency_key: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> tuple[str, bool]:
    if not items:
        raise ValueError("Add at least one product to the sale.")
    if payment_method not in {"Cash", "UPI", "Credit"}:
        raise ValueError("Choose Cash, UPI or Credit as the payment method.")
    if payment_method == "Credit" and customer_id is None:
        raise ValueError("Select a customer before recording a credit sale.")
    quantity_by_product = {}
    for item in items:
        product_id = int(item["product_id"])
        quantity = validate_quantity(item["quantity"], "Sale quantity")
        quantity_by_product[product_id] = quantity_by_product.get(product_id, 0.0) + quantity
    normalized_items = list(quantity_by_product.items())
    with connect(db_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        if idempotency_key:
            existing = connection.execute(
                "SELECT transaction_id FROM sales WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if existing:
                return existing["transaction_id"], True

        product_data = []
        total_paise = 0
        for product_id, quantity in normalized_items:
            product = connection.execute(
                """SELECT id, name, quantity, unit, price_paise FROM products
                   WHERE id = ? AND is_active = 1""",
                (product_id,),
            ).fetchone()
            if product is None:
                raise ValueError("A selected product is no longer available.")
            if quantity > product["quantity"] + 1e-9:
                raise ValueError(
                    f"Insufficient stock for {product['name']}: "
                    f"{product['quantity']:g} {product['unit']} available."
                )
            line_total = calculate_line_total_paise(
                product["price_paise"], quantity
            )
            total_paise += line_total
            product_data.append((product, quantity, line_total))

        if customer_id is not None:
            customer = connection.execute(
                "SELECT id, name FROM customers WHERE id = ?", (customer_id,)
            ).fetchone()
            if customer is None:
                raise ValueError("Selected customer was not found.")
            customer_name = customer["name"]
        transaction_id = f"KM-{datetime.now():%y%m%d}-{uuid.uuid4().hex[:8].upper()}"
        sale_cursor = connection.execute(
            """INSERT INTO sales
               (transaction_id, idempotency_key, customer_id, customer_name,
                payment_method, total_paise, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                transaction_id,
                idempotency_key,
                customer_id,
                customer_name.strip() or None,
                payment_method,
                total_paise,
                _now(),
            ),
        )
        sale_id = int(sale_cursor.lastrowid)
        for product, quantity, line_total in product_data:
            cursor = connection.execute(
                """UPDATE products SET quantity = quantity - ?, updated_at = ?
                   WHERE id = ? AND is_active = 1 AND quantity >= ?""",
                (quantity, _now(), product["id"], quantity),
            )
            if cursor.rowcount != 1:
                raise ValueError(
                    f"Insufficient stock for {product['name']}; sale was not recorded."
                )
            connection.execute(
                """INSERT INTO sale_items
                   (sale_id, product_id, product_name, quantity, unit,
                    unit_price_paise, line_total_paise)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    sale_id,
                    product["id"],
                    product["name"],
                    quantity,
                    product["unit"],
                    product["price_paise"],
                    line_total,
                ),
            )
        if payment_method == "Credit":
            connection.execute(
                """INSERT INTO ledger_transactions
                   (customer_id, transaction_type, amount_paise, note, sale_id, created_at)
                   VALUES (?, 'CREDIT', ?, ?, ?, ?)""",
                (
                    customer_id,
                    total_paise,
                    f"Credit sale {transaction_id}",
                    sale_id,
                    _now(),
                ),
            )
        return transaction_id, False


def list_sales(
    limit: int = 20, db_path: Optional[Path] = None
) -> list[sqlite3.Row]:
    with connect(db_path) as connection:
        return connection.execute(
            """SELECT s.id, s.transaction_id, s.customer_name, s.payment_method,
                      s.total_paise, s.created_at,
                      GROUP_CONCAT(si.product_name || ' × ' || si.quantity, ', ') AS items
               FROM sales s LEFT JOIN sale_items si ON si.sale_id = s.id
               GROUP BY s.id ORDER BY s.created_at DESC, s.id DESC LIMIT ?""",
            (limit,),
        ).fetchall()


def get_sales_report_data(
    start_date: date, end_date: date, db_path: Optional[Path] = None
) -> dict:
    if start_date > end_date:
        raise ValueError("The start date must be on or before the end date.")
    start = start_date.isoformat()
    end = (end_date + timedelta(days=1)).isoformat()
    with connect(db_path) as connection:
        sales = connection.execute(
            """SELECT s.transaction_id, s.customer_name, s.payment_method,
                      s.total_paise, s.created_at,
                      GROUP_CONCAT(si.product_name || ' × ' || si.quantity, ', ') AS items
               FROM sales s LEFT JOIN sale_items si ON si.sale_id = s.id
               WHERE s.created_at >= ? AND s.created_at < ?
               GROUP BY s.id ORDER BY s.created_at DESC, s.id DESC""",
            (start, end),
        ).fetchall()
        payment_summary = connection.execute(
            """SELECT payment_method, COUNT(*) AS sale_count,
                      SUM(total_paise) AS total_paise
               FROM sales WHERE created_at >= ? AND created_at < ?
               GROUP BY payment_method ORDER BY payment_method""",
            (start, end),
        ).fetchall()
        best_sellers = connection.execute(
            """SELECT si.product_name, si.unit, SUM(si.quantity) AS quantity,
                      SUM(si.line_total_paise) AS total_paise
               FROM sale_items si JOIN sales s ON s.id = si.sale_id
               WHERE s.created_at >= ? AND s.created_at < ?
               GROUP BY si.product_name, si.unit
               ORDER BY quantity DESC, si.product_name COLLATE NOCASE""",
            (start, end),
        ).fetchall()
        daily_sales = connection.execute(
            """SELECT substr(created_at, 1, 10) AS period,
                      SUM(total_paise) AS total_paise
               FROM sales WHERE created_at >= ? AND created_at < ?
               GROUP BY period ORDER BY period""",
            (start, end),
        ).fetchall()

    total_paise = sum(int(sale["total_paise"]) for sale in sales)
    sale_count = len(sales)
    return {
        "sales": sales,
        "payment_summary": payment_summary,
        "best_sellers": best_sellers,
        "daily_sales": daily_sales,
        "total_paise": total_paise,
        "sale_count": sale_count,
        "average_paise": (
            (total_paise + sale_count // 2) // sale_count if sale_count else 0
        ),
    }


def create_database_backup(db_path: Optional[Path] = None) -> bytes:
    backup = sqlite3.connect(":memory:")
    try:
        with connect(db_path) as source:
            source.backup(backup)
        return backup.serialize()
    finally:
        backup.close()


def get_dashboard_data(db_path: Optional[Path] = None) -> dict:
    today = date.today().isoformat()
    month = today[:7]
    with connect(db_path) as connection:
        today_sales = connection.execute(
            "SELECT COALESCE(SUM(total_paise), 0) FROM sales WHERE substr(created_at, 1, 10) = ?",
            (today,),
        ).fetchone()[0]
        month_sales = connection.execute(
            "SELECT COALESCE(SUM(total_paise), 0) FROM sales WHERE substr(created_at, 1, 7) = ?",
            (month,),
        ).fetchone()[0]
        product_count = connection.execute(
            "SELECT COUNT(*) FROM products WHERE is_active = 1"
        ).fetchone()[0]
        low_stock_count = connection.execute(
            """SELECT COUNT(*) FROM products WHERE is_active = 1
               AND quantity <= minimum_stock"""
        ).fetchone()[0]
        outstanding = connection.execute(
            """SELECT COALESCE(SUM(CASE
                       WHEN transaction_type = 'CREDIT' THEN amount_paise
                       ELSE -amount_paise END), 0)
               FROM ledger_transactions"""
        ).fetchone()[0]
        recent_sales = connection.execute(
            """SELECT s.transaction_id, s.customer_name, s.payment_method,
                      s.total_paise, s.created_at,
                      GROUP_CONCAT(si.product_name || ' × ' || si.quantity, ', ') AS items
               FROM sales s LEFT JOIN sale_items si ON si.sale_id = s.id
               GROUP BY s.id ORDER BY s.created_at DESC, s.id DESC LIMIT 6"""
        ).fetchall()
        low_stock = connection.execute(
            """SELECT id, name, quantity, unit, minimum_stock
               FROM products WHERE is_active = 1 AND quantity <= minimum_stock
               ORDER BY (minimum_stock - quantity) DESC LIMIT 6"""
        ).fetchall()
        daily = connection.execute(
            """SELECT substr(created_at, 1, 10) AS period,
                      SUM(total_paise) AS total_paise
               FROM sales WHERE created_at >= ?
               GROUP BY period ORDER BY period""",
            ((date.today() - timedelta(days=6)).isoformat(),),
        ).fetchall()
        monthly = connection.execute(
            """SELECT substr(created_at, 1, 7) AS period,
                      SUM(total_paise) AS total_paise
               FROM sales WHERE created_at >= ?
               GROUP BY period ORDER BY period""",
            ((date.today().replace(day=1) - timedelta(days=150)).isoformat(),),
        ).fetchall()
    return {
        "today_sales_paise": int(today_sales),
        "month_sales_paise": int(month_sales),
        "product_count": int(product_count),
        "low_stock_count": int(low_stock_count),
        "outstanding_paise": int(outstanding),
        "recent_sales": recent_sales,
        "low_stock": low_stock,
        "daily_sales": daily,
        "monthly_sales": monthly,
    }
