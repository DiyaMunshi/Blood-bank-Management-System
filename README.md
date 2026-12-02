# Blood Bank Management System — Lab Exercise 10

Interactive CRUD web application built with **Streamlit** and **Python DB-API** (`sqlite3` and `mysql.connector`), reusing the Blood Bank databases from Program 9.

## Files

- `app.py` — Single-file Streamlit CRUD application
- `blood_bank_sqlite.db` — SQLite database (`blood_donations` table)
- `requirements.txt` — Python dependencies

## Database Details & Schema

### 1. MySQL (`blood_bank_mysql_db`)
- **Host**: `localhost` | **User**: `root` | **Password**: `""` (empty)

```sql
CREATE DATABASE IF NOT EXISTS blood_bank_mysql_db;
USE blood_bank_mysql_db;

CREATE TABLE IF NOT EXISTS donors (
    donor_id INT PRIMARY KEY,
    donor_name VARCHAR(100) NOT NULL,
    blood_group VARCHAR(5) NOT NULL,
    contact_number VARCHAR(15) NOT NULL,
    city VARCHAR(50) NOT NULL
);
```

### 2. SQLite (`blood_bank_sqlite.db`)

```sql
CREATE TABLE IF NOT EXISTS blood_donations (
    donation_id INTEGER PRIMARY KEY,
    donor_ref_id INTEGER NOT NULL,
    units_ml INTEGER NOT NULL,
    donation_date TEXT NOT NULL,
    screening_status TEXT NOT NULL
);
```

## Setup & Run Instructions

1. Ensure MySQL Server is running locally with database `blood_bank_mysql_db` and table `donors`.
2. Create and activate a virtual environment, then install dependencies:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. Run the Streamlit app:
   ```bash
   streamlit run app.py
   ```
4. Open the browser URL shown in the terminal (default: `http://localhost:8501`).
