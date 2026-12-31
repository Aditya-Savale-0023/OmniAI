"""
Train Vanna Model — Independent training script
Trains the Vanna model on database schema and compound query examples
Can be run independently to re-train the model from scratch
"""

import logging
import sys
from dotenv import load_dotenv
from config import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Load environment variables early (supports .env usage)
load_dotenv()


def get_vanna_instance():
    """Create and initialize Vanna instance with proper LLM backend."""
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


def connect_database(vn):
    """Connect Vanna to the configured database."""
    db_type = settings.DB_TYPE.lower()
    
    try:
        if db_type == "mssql":
            vn.connect_to_mssql(
                odbc_conn_str=settings.mssql_odbc_conn_str,
            )
            logger.info(f"✓ Connected to MSSQL: {settings.MSSQL_SERVER}/{settings.MSSQL_DBNAME}")
            return "mssql"
        else:
            vn.connect_to_mysql(
                host=settings.MYSQL_HOST,
                dbname=settings.MYSQL_DBNAME,
                user=settings.MYSQL_USER,
                password=settings.MYSQL_PASSWORD,
                port=settings.MYSQL_PORT,
            )
            logger.info(f"✓ Connected to MySQL: {settings.MYSQL_DBNAME}")
            return "mysql"
    except Exception as e:
        logger.error(f"✗ Failed to connect to database: {e}")
        sys.exit(1)


def train_on_schema(vn, db_type):
    """
    Train Vanna on the database schema using INFORMATION_SCHEMA
    This teaches Vanna about all tables, columns, and relationships
    """
    logger.info("\n📚 Training on database schema...")
    
    try:
        if db_type == "mssql":
            schema_query = (
                f"SELECT * FROM INFORMATION_SCHEMA.COLUMNS "
                f"WHERE TABLE_CATALOG = '{settings.MSSQL_DBNAME}'"
            )
            logger.info(f"Querying INFORMATION_SCHEMA.COLUMNS for schema training...")
        else:
            schema_query = (
                f"SELECT * FROM INFORMATION_SCHEMA.COLUMNS "
                f"WHERE TABLE_SCHEMA = '{settings.MYSQL_DBNAME}'"
            )
            logger.info(f"Querying INFORMATION_SCHEMA.COLUMNS for schema training...")

        # Execute schema query to get structure
        df_schema = vn.run_sql(schema_query)
        try:
            row_count = len(df_schema)
        except Exception:
            row_count = 0

        logger.info(f"✓ Retrieved schema information ({row_count} rows)")

        # Preferred: use Vanna's generic training plan from INFORMATION_SCHEMA
        try:
            plan = vn.get_training_plan_generic(df_schema)
            vn.train(plan=plan)
            logger.info("✓ Trained on schema using generic training plan")
            return
        except Exception as e:
            logger.warning(f"Schema training via plan failed, attempting docs fallback: {e}")

        # Fallback: train on schema metadata docs
        try:
            schema_rows = df_schema.to_dict(orient="records") if hasattr(df_schema, "to_dict") else []
            schema_doc = "\n".join([
                f"Table: {row.get('TABLE_NAME', row.get('table_name', ''))} | "
                f"Column: {row.get('COLUMN_NAME', row.get('column_name', ''))} | "
                f"Type: {row.get('DATA_TYPE', row.get('data_type', ''))}"
                for row in schema_rows[:100]
            ])

            vn.train(
                docs=schema_doc,
                doc_title="Database Schema"
            )
            logger.info("✓ Trained on database schema documentation")
        except Exception as e:
            logger.warning(f"Schema training via docs failed, attempting column fallback: {e}")
            # Fallback: train on individual column information
            trained_count = 0
            for i, row in enumerate(schema_rows[:50] if schema_rows else []):
                try:
                    table_name = row.get('TABLE_NAME', row.get('table_name', ''))
                    col_name = row.get('COLUMN_NAME', row.get('column_name', ''))
                    col_type = row.get('DATA_TYPE', row.get('data_type', ''))

                    if table_name and col_name:
                        vn.train(
                            docs=f"{table_name}.{col_name} ({col_type})",
                            doc_title=f"Column: {table_name}.{col_name}"
                        )
                        trained_count += 1
                except Exception as col_e:
                    logger.warning(f"Failed to train on column {i}: {col_e}")
                    continue

            logger.info(f"✓ Trained on {trained_count} individual column definitions")

    except Exception as e:
        logger.error(f"✗ Schema training failed: {e}")


def train_on_examples(vn, db_type):
    """
    Train Vanna with example question-SQL pairs
    These help the model understand how to query the specific database
    """
    logger.info("\n💡 Training on example queries...")
    
    # Define examples based on database type
    if db_type == "mssql":
        examples = [
            {
                "question": "What is the total sales revenue per store?",
                "sql": """SELECT
    sn.OrgName                          AS StoreName,
    COUNT(so.Id)                        AS TotalOrders,
    SUM(so.FinalSOAmount)               AS TotalRevenue,
    ROUND(AVG(so.FinalSOAmount), 2)     AS AvgOrderValue
FROM dbo.SalesOrder so
INNER JOIN dbo.StoreName sn ON so.StoreID = sn.Id
WHERE so.IsActive = 1
GROUP BY sn.OrgName
ORDER BY TotalRevenue DESC;""",
            },
            {
                "question": "Who are the top 10 salespersons by revenue?",
                "sql": """SELECT TOP 10
    sp.Name                                             AS SalespersonName,
    sn.OrgName                                          AS Store,
    COUNT(so.Id)                                        AS TotalOrders,
    SUM(so.FinalSOAmount)                               AS GrossSales,
    SUM(ISNULL(so.ReturnAmount, 0))                     AS TotalReturns,
    SUM(so.FinalSOAmount) - SUM(ISNULL(so.ReturnAmount, 0)) AS NetSales
FROM dbo.SalesOrder so
INNER JOIN dbo.SalesPerson sp ON so.SalesPersonId = sp.Id
INNER JOIN dbo.StoreName sn  ON so.StoreID = sn.Id
WHERE so.IsActive = 1
GROUP BY sp.Name, sn.OrgName
ORDER BY NetSales DESC;""",
            },
            {
                "question": "Show me the monthly sales trend",
                "sql": """SELECT
    YEAR(so.SODate)                         AS SaleYear,
    MONTH(so.SODate)                        AS SaleMonth,
    DATENAME(MONTH, so.SODate)              AS MonthName,
    COUNT(so.Id)                            AS TotalOrders,
    SUM(ISNULL(so.FinalSOAmount, 0))        AS TotalRevenue,
    SUM(ISNULL(so.DiscountAmount, 0))       AS TotalDiscountGiven
FROM dbo.SalesOrder so
WHERE so.IsActive = 1
  AND so.SODate IS NOT NULL
GROUP BY YEAR(so.SODate), MONTH(so.SODate), DATENAME(MONTH, so.SODate)
ORDER BY SaleYear, SaleMonth;""",
            },
            {
                "question": "What is the sales split between gold and diamond products?",
                "sql": """WITH SalesData AS (
    SELECT
        SUM(ISNULL(soi.GoldMRP, 0))  AS GoldSales,
        SUM(ISNULL(soi.DiaMRP, 0))   AS DiamondSales
    FROM dbo.SalesOrderItem1 soi
    WHERE soi.IsActive = 1
),
Totals AS (
    SELECT GoldSales, DiamondSales,
           (GoldSales + DiamondSales) AS TotalSales
    FROM SalesData
)
SELECT
    'Gold'    AS ProductType,
    GoldSales AS SalesAmount,
    CAST(ROUND((GoldSales * 100.0 / NULLIF(TotalSales, 0)), 2) AS DECIMAL(10,2)) AS Percentage
FROM Totals WHERE TotalSales > 0
UNION ALL
SELECT
    'Diamond' AS ProductType,
    DiamondSales AS SalesAmount,
    CAST(ROUND((DiamondSales * 100.0 / NULLIF(TotalSales, 0)), 2) AS DECIMAL(10,2)) AS Percentage
FROM Totals WHERE TotalSales > 0
ORDER BY SalesAmount DESC;""",
            },
            {
                "question": "Show sales share by product category",
                "sql": """WITH SalesData AS (
    SELECT
        CASE
            WHEN icm.InCmCdValue IS NULL OR icm.InCmCdValue = '' THEN 'Unknown'
            ELSE icm.InCmCdValue
        END AS Category,
        SUM(soi.InTotRs) AS TotalSales
    FROM dbo.SalesOrderItem1 soi
    LEFT JOIN dbo.InCmCdMaster icm ON soi.InCmCd = icm.InCmCdId
    WHERE soi.IsActive = 1
    GROUP BY
        CASE
            WHEN icm.InCmCdValue IS NULL OR icm.InCmCdValue = '' THEN 'Unknown'
            ELSE icm.InCmCdValue
        END
),
GrandTotal AS (
    SELECT SUM(TotalSales) AS Total FROM SalesData
),
Categorized AS (
    SELECT
        CASE WHEN (sd.TotalSales * 100.0 / gt.Total) >= 1.0
             THEN sd.Category ELSE 'Others (< 1%)'
        END AS CategoryGroup,
        sd.TotalSales
    FROM SalesData sd CROSS JOIN GrandTotal gt
)
SELECT
    CategoryGroup                                                               AS Category,
    SUM(TotalSales)                                                             AS SalesAmount,
    CAST(ROUND((SUM(TotalSales) * 100.0 / (SELECT Total FROM GrandTotal)), 2)
         AS DECIMAL(10,2))                                                      AS Percentage
FROM Categorized
GROUP BY CategoryGroup
ORDER BY SalesAmount DESC;""",
            },
            {
                "question": "What is the return rate per store?",
                "sql": """SELECT
    sn.OrgName                                              AS StoreName,
    COUNT(DISTINCT so.Id)                                   AS TotalOrders,
    COUNT(DISTINCT rso.Rso_Id)                              AS TotalReturns,
    SUM(so.FinalSOAmount)                                   AS GrossSales,
    SUM(ISNULL(rso.Total_Return_Amount, 0))                 AS TotalReturnValue,
    CAST(
        ROUND(
            COUNT(DISTINCT rso.Rso_Id) * 100.0
            / NULLIF(COUNT(DISTINCT so.Id), 0)
        , 2) AS DECIMAL(10,2))                              AS ReturnRatePct
FROM dbo.SalesOrder so
INNER JOIN dbo.StoreName sn          ON so.StoreID = sn.Id
LEFT JOIN  dbo.ReturnSaleOrder rso   ON rso.So_Id = so.Id
                                    AND rso.IsActive = 1
WHERE so.IsActive = 1
GROUP BY sn.OrgName
ORDER BY ReturnRatePct DESC;""",
            },
            {
                "question": "How many orders have insurance?",
                "sql": """SELECT
    sn.OrgName                                          AS StoreName,
    SUM(CASE WHEN ISNULL(so.IsInsurance,0) = 1
             THEN 1 ELSE 0 END)                         AS InsuredOrders,
    SUM(CASE WHEN ISNULL(so.IsInsurance,0) = 0
             THEN 1 ELSE 0 END)                         AS NonInsuredOrders,
    SUM(CASE WHEN ISNULL(so.IsInsurance,0) = 1
             THEN so.FinalSOAmount ELSE 0 END)          AS InsuredRevenue,
    SUM(CASE WHEN ISNULL(so.IsInsurance,0) = 0
             THEN so.FinalSOAmount ELSE 0 END)          AS NonInsuredRevenue
FROM dbo.SalesOrder so
INNER JOIN dbo.StoreName sn ON so.StoreID = sn.Id
WHERE so.IsActive = 1
GROUP BY sn.OrgName
ORDER BY InsuredOrders DESC;""",
            },
        ]
    else:
        logger.info("Skipping example training (MSSQL-only examples provided)")
        examples = []
    
    trained = 0
    failed = 0
    
    for ex in examples:
        try:
            vn.train(
                question=ex["question"],
                sql=ex["sql"]
            )
            logger.info(f"✓ Trained on: {ex['question']}")
            trained += 1
        except Exception as e:
            logger.warning(f"✗ Failed to train on '{ex['question']}': {e}")
            failed += 1
    
    logger.info(f"\n✓ Example training complete: {trained} trained, {failed} failed")


def train_on_business_rules(vn):
    """
    Train on business rules and schema tips to guide SQL generation.
    """
    logger.info("\n📌 Training on business rules and tips...")

    tips = """Vanna AI Training Tips
Always use SalesOrderItem1 for line-item level data, not SalesOrder1.
Category join: SalesOrderItem1.InCmCd -> InCmCdMaster.InCmCdId.
Gold/Diamond values: use GoldMRP and DiaMRP on SalesOrderItem1.
Active records: always filter IsActive = 1 on both header and detail tables.
Store name: SalesOrder.StoreID -> StoreName.Id -> StoreName.OrgName.
Avoid: SalesOrder1.Dmctg joined to Category (wrong relationship)."""

    try:
        vn.train(docs=tips, doc_title="Business Rules and Training Tips")
        logger.info("✓ Trained on business rules and tips")
    except Exception as e:
        logger.warning(f"Business rules training issue: {e}")


def train_on_compound_examples(vn, db_type):
    """
    Train on compound queries (UNION, multiple sub-questions)
    These are more complex patterns that the model might struggle with
    """
    logger.info("\n🔄 Training on compound query examples...")
    
    if db_type != "mssql":
        logger.info("Skipping compound training (MSSQL-specific)")
        return
    
    examples = [
        {
            "question": "Who are the top 5 and bottom 5 salespersons by sales?",
            "sql": """SELECT * FROM (
    SELECT TOP 5 sp.Name AS SalesPersonName, SUM(so.TotalSOAmount) AS TotalSales, 'Top 5' AS Category
    FROM SalesOrder so JOIN SalesPerson sp ON so.SalesPersonId = sp.Id
    GROUP BY sp.Name ORDER BY TotalSales DESC
) top5
UNION ALL
SELECT * FROM (
    SELECT TOP 5 sp.Name AS SalesPersonName, SUM(so.TotalSOAmount) AS TotalSales, 'Bottom 5' AS Category
    FROM SalesOrder so JOIN SalesPerson sp ON so.SalesPersonId = sp.Id
    GROUP BY sp.Name ORDER BY TotalSales ASC
) bottom5""",
        },
    ]
    
    trained = 0
    for ex in examples:
        try:
            vn.train(question=ex["question"], sql=ex["sql"])
            logger.info(f"✓ Trained on: {ex['question']}")
            trained += 1
        except Exception as e:
            logger.warning(f"✗ Failed to train on compound query: {e}")
    
    logger.info(f"✓ Compound training complete: {trained} queries trained")


def get_training_info(vn):
    """
    Retrieve current training data to verify what's been trained
    """
    logger.info("\n📊 Training Status...")
    try:
        training_data = vn.get_training_data()
        logger.info(f"✓ Total training entries: {len(training_data) if training_data is not None else 0}")
        
        if training_data is not None and len(training_data) > 0:
            logger.info(f"  - First entry: {training_data.iloc[0] if hasattr(training_data, 'iloc') else training_data[0]}")
    except Exception as e:
        logger.warning(f"Could not retrieve training data: {e}")


def main():
    """Main training orchestration"""
    logger.info("=" * 60)
    logger.info("🚀 Starting Vanna Model Training")
    logger.info("=" * 60)
    
    # Step 1: Get Vanna instance
    logger.info("\n1️⃣ Initializing Vanna instance...")
    vn = get_vanna_instance()
    
    # Step 2: Connect to database
    logger.info("\n2️⃣ Connecting to database...")
    db_type = connect_database(vn)
    
    # Step 3: Train on schema
    logger.info("\n3️⃣ Training on database schema...")
    train_on_schema(vn, db_type)
    
    # Step 4: Train on example queries
    logger.info("\n4️⃣ Training on example queries...")
    train_on_examples(vn, db_type)
    
    # Step 5: Train on compound queries (MSSQL only)
    logger.info("\n5️⃣ Training on compound queries...")
    train_on_compound_examples(vn, db_type)

    # Step 6: Train on business rules
    logger.info("\n6️⃣ Training on business rules...")
    train_on_business_rules(vn)

    # Step 7: Display training info
    logger.info("\n7️⃣ Fetching training information...")
    get_training_info(vn)
    
    logger.info("\n" + "=" * 60)
    logger.info("✅ Training Complete!")
    logger.info("=" * 60)
    logger.info("\n📝 Next steps:")
    logger.info("  - Run main.py to start the application")
    logger.info("  - Run tets.py to clear training data if needed")
    logger.info("  - Run train.py again to re-train at any time")


if __name__ == "__main__":
    main()
