"""One-time migration: add dashboards table and dashboard_id to pins."""
import sqlite3

conn = sqlite3.connect("omniai.db")
c = conn.cursor()

# Create dashboards table
c.execute("""CREATE TABLE IF NOT EXISTS dashboards (
    id VARCHAR(36) PRIMARY KEY,
    name VARCHAR(255) NOT NULL UNIQUE,
    description TEXT,
    icon VARCHAR(10) DEFAULT '📊',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
)""")

# Insert default General dashboard
c.execute("INSERT OR IGNORE INTO dashboards (id, name, description, icon) VALUES ('general', 'General', 'Default dashboard', '📊')")

# Add dashboard_id column to pins
try:
    c.execute("ALTER TABLE pins ADD COLUMN dashboard_id VARCHAR(36) DEFAULT 'general' REFERENCES dashboards(id)")
    print("Added dashboard_id column to pins")
except Exception as e:
    print(f"Column may already exist: {e}")

# Backfill existing pins
c.execute("UPDATE pins SET dashboard_id = 'general' WHERE dashboard_id IS NULL")

conn.commit()
print("Migration complete!")
print("Dashboards:", c.execute("SELECT * FROM dashboards").fetchall())
print("Pins columns:", [r[1] for r in c.execute("PRAGMA table_info(pins)").fetchall()])
conn.close()
