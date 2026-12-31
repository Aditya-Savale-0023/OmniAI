# Training & Reset Guide

This guide explains how to manage Vanna model training using the training scripts.

## Files Overview

### `train.py` — Rebuild Training Data
**Purpose**: Re-train the Vanna model from scratch with fresh data
**What it does**:
1. Creates fresh Vanna instance with GoogleGemini backend
2. Connects to configured database (MSSQL or MySQL)
3. Trains on INFORMATION_SCHEMA (all tables, columns, relationships)
4. Trains on example question-SQL pairs
5. Trains on complex compound queries (MSSQL)
6. Displays final training status

### `tets.py` — Clear Training Data
**Purpose**: Wipe out all training data from Vanna model
**What it does**:
1. Fetches all training entries from previous training
2. Removes each training entry by ID
3. Leaves model clean for fresh training

---

## Usage Workflow

### Scenario 1: Clean Restart (After Mistakes)
```bash
# Step 1: Remove all old training data
python tets.py

# Step 2: Train fresh
python train.py

# Step 3: Start application
python main.py
```

### Scenario 2: Re-train Without Clearing
```bash
# Re-train the model (adds to existing training)
python train.py

# Start application
python main.py
```

### Scenario 3: Total Reset
```bash
# Clear old training
python tets.py

# Wait a moment for records to clear
# (Optional) Check that training is cleared

# Train fresh
python train.py

# Start application
python main.py
```

---

## What Each Script Trains On

### `train.py` Training Content

#### 1. **Schema Training**
- Queries INFORMATION_SCHEMA.COLUMNS
- Learns about all tables and their column types
- Helps model understand data structure

#### 2. **Example Queries** (Database-specific)
**For MSSQL**:
- Total sales by salesperson
- Top 5 salespersons
- Bottom 5 salespersons
- Sales by year
- Orders by month
- Customer order summaries

**For MySQL**:
- Similar examples adapted for MySQL syntax
- Uses lowercase table/column names
- Uses LIMIT instead of TOP

#### 3. **Compound Queries** (MSSQL only)
- Top 5 AND Bottom 5 salespersons (UNION query)
- Teaches model to handle complex multi-part questions

---

## Troubleshooting

### Issue: Model gives wrong SQL
**Solution**: Re-train
```bash
python tets.py
python train.py
```

### Issue: Model doesn't understand table names
**Solution**: Schema training didn't work. Check:
1. Database connection in config.py is correct
2. Database credentials are valid
3. Run train.py again with verbose output:
   ```bash
   python train.py  # Shows detailed logs
   ```

### Issue: Training takes too long
**Solution**: Expected behavior, first time training can take 2-5 minutes
- Schema query on INFORMATION_SCHEMA returns many rows
- Gemini API processes each training example
- Vanna VectorDB stores embeddings

---

## Configuration

Edit `config.py` to change:
- **VANNA_MODEL**: Model name (default: "ingres_model")
- **VANNA_API_KEY**: Vanna.ai API key
- **GEMINI_API_KEY**: Google Gemini API key
- **GEMINI_MODEL**: Gemini model to use (default: "gemini-2.5-flash")
- **DB_TYPE**: "mssql" or "mysql"
- **MSSQL_SERVER, MSSQL_DBNAME**: Database credentials
- **MYSQL_HOST, MYSQL_DBNAME**: MySQL credentials

---

## Training Process Flow

```
train.py executed
    ↓
Create Vanna instance (GoogleGeminiChat backend)
    ↓
Connect to database (MSSQL or MySQL)
    ↓
Train on INFORMATION_SCHEMA
    ↓
Train on example question-SQL pairs
    ↓
Train on compound queries (MSSQL only)
    ↓
Fetch and display training status
    ↓
Ready for use!
```

---

## Expected Output

```
==============================================================
🚀 Starting Vanna Model Training
==============================================================

1️⃣ Initializing Vanna instance...
✓ Vanna instance created with GoogleGeminiChat backend

2️⃣ Connecting to database...
✓ Connected to MSSQL: 103.185.74.188/KisnaPOS

3️⃣ Training on database schema...
✓ Retrieved schema information (50 columns)
✓ Trained on database schema documentation

4️⃣ Training on example queries...
✓ Trained on: What are the total sales by salesperson?
✓ Trained on: Who are the top 5 salespersons by sales?
... (more examples)
✓ Example training complete: 6 trained, 0 failed

5️⃣ Training on compound queries...
✓ Trained on: Who are the top 5 and bottom 5 salespersons by sales?
✓ Compound training complete: 1 queries trained

6️⃣ Fetching training information...
✓ Total training entries: 45

==============================================================
✅ Training Complete!
==============================================================
```

---

## Common Commands

```bash
# Train the model
python train.py

# Clear all training
python tets.py

# Clear and retrain (full reset)
python tets.py && python train.py

# Start application (after training)
python main.py
```

---

## Notes

- **First Training**: Takes ~2-5 minutes due to API calls and embeddings
- **Subsequent Training**: Adds to existing knowledge base
- **Database Connection**: Required to fetch schema and execute examples
- **API Keys**: Must have valid Vanna API key and Gemini API key in config.py
- **No Breaking Changes**: Training doesn't affect the database, only Vanna's knowledge

---

## Questions?

If training fails:
1. Check database connection credentials in config.py
2. Verify API keys are valid
3. Check internet connection (needs Vanna and Gemini APIs)
4. Review logs for specific error messages
5. Try clearing with tets.py and retraining from scratch
