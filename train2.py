"""
Train2 — Vanna Model Training on MySQL 'maxim' Database
Trains on DDL, INFORMATION_SCHEMA, and domain documentation only.
No custom SQL query examples — lets the model generate queries on its own.
"""

import logging
import sys
from dotenv import load_dotenv
from config import settings

# ── MySQL credentials ───────────────────────────────────────────────────
MYSQL_HOST = "localhost"
MYSQL_PORT = 3306
MYSQL_USER = "root"
MYSQL_PASSWORD = "satch"
MYSQL_DBNAME = "maxim"

# ── Logging ─────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

load_dotenv()


# ────────────────────────────────────────────────────────────────────────
# 1.  Vanna Instance
# ────────────────────────────────────────────────────────────────────────
def get_vanna_instance():
    """Create and initialize the Vanna instance (Gemini + VannaDB)."""
    try:
        from vanna.vannadb import VannaDB_VectorStore
        from vanna.google import GoogleGeminiChat

        class OmniVanna(VannaDB_VectorStore, GoogleGeminiChat):
            def __init__(self, config=None):
                VannaDB_VectorStore.__init__(
                    self,
                    vanna_model=settings.VANNA_MODEL,
                    vanna_api_key=settings.VANNA_API_KEY,
                    config=config,
                )
                GoogleGeminiChat.__init__(
                    self,
                    config={
                        "api_key": settings.GEMINI_API_KEY,
                        "model_name": settings.GEMINI_MODEL,
                    },
                )

        vn = OmniVanna()
        logger.info("✓ Vanna instance created with GoogleGeminiChat backend")
        return vn
    except Exception as e:
        logger.error(f"✗ Failed to create Vanna instance: {e}")
        sys.exit(1)


# ────────────────────────────────────────────────────────────────────────
# 2.  Connect to MySQL
# ────────────────────────────────────────────────────────────────────────
def connect_database(vn):
    """Connect Vanna to the MySQL database."""
    try:
        vn.connect_to_mysql(
            host=MYSQL_HOST,
            dbname=MYSQL_DBNAME,
            user=MYSQL_USER,
            password=MYSQL_PASSWORD,
            port=MYSQL_PORT,
        )
        logger.info(f"✓ Connected Vanna to MySQL: {MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DBNAME}")
    except Exception as e:
        logger.error(f"✗ Failed to connect Vanna to MySQL: {e}")
        sys.exit(1)


# ────────────────────────────────────────────────────────────────────────
# 3.  Train on DDL
# ────────────────────────────────────────────────────────────────────────
DDL_STATEMENTS = [
    """CREATE TABLE batches (
    batch_id VARCHAR(50) PRIMARY KEY,
    manufacturing_date VARCHAR(50),
    quantity_released VARCHAR(100)
);""",
    """CREATE TABLE hardness_observations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    batch_id VARCHAR(50),
    observation_number INT,
    stage_time VARCHAR(100),
    hardness_value DECIMAL(5,2),
    FOREIGN KEY (batch_id) REFERENCES batches(batch_id) ON DELETE CASCADE
);""",
    """CREATE TABLE thickness_observations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    batch_id VARCHAR(50),
    observation_number INT,
    stage_time VARCHAR(100),
    thickness_value DECIMAL(5,2),
    FOREIGN KEY (batch_id) REFERENCES batches(batch_id) ON DELETE CASCADE
);""",
]


def train_on_ddl(vn):
    """Train Vanna on the DDL (CREATE TABLE) statements."""
    logger.info("\n📚 Training on DDL statements...")
    trained = 0
    for ddl in DDL_STATEMENTS:
        try:
            vn.train(ddl=ddl)
            trained += 1
        except Exception as e:
            logger.warning(f"  ✗ DDL training failed: {e}")
    logger.info(f"✓ DDL training complete: {trained}/{len(DDL_STATEMENTS)}")


# ────────────────────────────────────────────────────────────────────────
# 4.  Train on schema via INFORMATION_SCHEMA
# ────────────────────────────────────────────────────────────────────────
def train_on_schema(vn):
    """Use Vanna's generic training plan from INFORMATION_SCHEMA."""
    logger.info("\n📚 Training on INFORMATION_SCHEMA columns...")
    try:
        schema_query = (
            f"SELECT * FROM INFORMATION_SCHEMA.COLUMNS "
            f"WHERE TABLE_SCHEMA = '{MYSQL_DBNAME}'"
        )
        df_schema = vn.run_sql(schema_query)
        row_count = len(df_schema) if df_schema is not None else 0
        logger.info(f"  Retrieved {row_count} column rows")

        plan = vn.get_training_plan_generic(df_schema)
        vn.train(plan=plan)
        logger.info("✓ Trained on schema via generic training plan")
    except Exception as e:
        logger.warning(f"Schema plan training failed, falling back to docs: {e}")
        try:
            rows = df_schema.to_dict(orient="records") if df_schema is not None else []
            doc = "\n".join(
                f"Table: {r.get('TABLE_NAME','')} | "
                f"Column: {r.get('COLUMN_NAME','')} | "
                f"Type: {r.get('DATA_TYPE','')}"
                for r in rows[:200]
            )
            vn.train(documentation=doc)
            logger.info("✓ Trained on schema as documentation (fallback)")
        except Exception as e2:
            logger.error(f"✗ Schema training totally failed: {e2}")


# ────────────────────────────────────────────────────────────────────────
# 5.  Train on domain documentation
# ────────────────────────────────────────────────────────────────────────
DOMAIN_DOCS = [
    """Database: maxim
This is a pharmaceutical / tablet manufacturing quality-control database.
It tracks tablet batches and their in-process quality observations for
hardness and thickness at different manufacturing stages.

Tables:
  batches              — One row per manufacturing batch (PK: batch_id).
  hardness_observations — Multiple hardness readings per batch (FK → batches).
  thickness_observations — Multiple thickness readings per batch (FK → batches).

Batch IDs follow the pattern 'ELEAF240XX' (e.g. ELEAF24003, ELEAF24011).
manufacturing_date is stored as a VARCHAR like 'DIC-2024', 'FEB-2024', 'DIC 2024'.
quantity_released is a VARCHAR like '2400x10T', '2405X10T', '2355X10T'.""",

    """Foreign-key relationships:
  hardness_observations.batch_id  → batches.batch_id  (ON DELETE CASCADE)
  thickness_observations.batch_id → batches.batch_id  (ON DELETE CASCADE)

To join hardness or thickness data with batch information, always join on batch_id.""",

    """stage_time column conventions in hardness_observations and thickness_observations:
  - 'Start Up' / 'Start Up Check' = first readings when the machine starts
  - 'IPQC' = In-Process Quality Check (can have multiple rounds)
  - 'Composite' / 'Composite Sample' = final composite sample check
  - 'Speed-Hardness-Thickness' = machine speed-related check
  The stage can be extracted with keywords: 'Start Up', 'IPQC', 'Composite', 'Speed'.""",

    """Typical value ranges:
  - hardness_value: 12.00 – 19.00. Some values may be NULL (missing reading).
  - thickness_value: 6.41 – 6.69 (units: mm).
  - observation_number: sequential integer per batch (1, 2, 3, …).""",

    """Business rules / tips:
  - Always reference the 'batches' table for batch metadata (manufacturing_date, quantity_released).
  - To get hardness data join: hardness_observations ho JOIN batches b ON ho.batch_id = b.batch_id.
  - To get thickness data join: thickness_observations tho JOIN batches b ON tho.batch_id = b.batch_id.
  - batch_id is always a VARCHAR — never treat it as a number.
  - manufacturing_date has inconsistent formats ('DIC-2024' vs 'DIC 2024' vs 'FEB-2024') — use LIKE for filtering.""",
]


def train_on_documentation(vn):
    """Train Vanna on domain-specific documentation."""
    logger.info("\n📖 Training on domain documentation...")
    trained = 0
    for doc in DOMAIN_DOCS:
        try:
            vn.train(documentation=doc)
            trained += 1
        except Exception as e:
            logger.warning(f"  ✗ Doc training failed: {e}")
    logger.info(f"✓ Documentation training complete: {trained}/{len(DOMAIN_DOCS)}")


# ────────────────────────────────────────────────────────────────────────
# 6.  Training status
# ────────────────────────────────────────────────────────────────────────
def get_training_info(vn):
    """Retrieve and display current training data summary."""
    logger.info("\n📊 Training Status...")
    try:
        training_data = vn.get_training_data()
        count = len(training_data) if training_data is not None else 0
        logger.info(f"✓ Total training entries: {count}")
        if training_data is not None and count > 0:
            logger.info(
                f"  First entry: "
                f"{training_data.iloc[0] if hasattr(training_data, 'iloc') else training_data[0]}"
            )
    except Exception as e:
        logger.warning(f"Could not retrieve training data: {e}")


# ────────────────────────────────────────────────────────────────────────
# MAIN
# ────────────────────────────────────────────────────────────────────────
def main():
    logger.info("=" * 60)
    logger.info("🚀 Starting MySQL Schema Training (maxim)")
    logger.info("=" * 60)

    # 1 — Vanna instance
    logger.info("\n1️⃣  Initializing Vanna instance...")
    vn = get_vanna_instance()

    # 2 — Connect Vanna to MySQL
    logger.info("\n2️⃣  Connecting Vanna to MySQL...")
    connect_database(vn)

    # 3 — Train on DDL
    logger.info("\n3️⃣  Training on DDL...")
    train_on_ddl(vn)

    # 4 — Train on INFORMATION_SCHEMA
    logger.info("\n4️⃣  Training on INFORMATION_SCHEMA...")
    train_on_schema(vn)

    # 5 — Train on domain documentation
    logger.info("\n5️⃣  Training on domain documentation...")
    train_on_documentation(vn)

    # 6 — Training summary
    logger.info("\n6️⃣  Fetching training summary...")
    get_training_info(vn)

    logger.info("\n" + "=" * 60)
    logger.info("✅ MySQL Schema Training Complete (maxim)!")
    logger.info("=" * 60)
    logger.info("\n📝 Next steps:")
    logger.info("  - Run main.py to start the application")
    logger.info("  - Run tets.py to clear training data if needed")
    logger.info("  - Run train2.py again to re-train at any time")


if __name__ == "__main__":
    main()
