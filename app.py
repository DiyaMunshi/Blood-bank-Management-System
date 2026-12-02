from datetime import date
from pathlib import Path
import os
import sqlite3
import mysql.connector
import pandas as pd
import streamlit as st

SQLITE_DB = Path(__file__).resolve().parent / "blood_bank_sqlite.db"
BLOOD_GROUPS = ["O+", "O-", "A+", "A-", "B+", "B-", "AB+", "AB-"]
STATUSES = ["Available", "Tested", "Quarantine", "Issued"]

TABLES = {
    "MySQL": {
        "table": "donors",
        "pk": "donor_id",
        "cols": ["donor_id", "donor_name", "blood_group", "contact_number", "city"],
        "filter_col": "blood_group",
        "filter_opts": BLOOD_GROUPS,
    },
    "SQLite": {
        "table": "blood_donations",
        "pk": "donation_id",
        "cols": ["donation_id", "donor_ref_id", "units_ml", "donation_date", "screening_status"],
        "filter_col": "screening_status",
        "filter_opts": STATUSES,
    },
}


# --- DB-API Helper Functions ---
def get_mysql_cfg():
    try:
        sec = st.secrets.get("mysql", {})
    except Exception:
        sec = {}
    return {
        "host": sec.get("host", os.getenv("MYSQL_HOST", "localhost")),
        "port": int(sec.get("port", os.getenv("MYSQL_PORT", 3306))),
        "user": sec.get("user", os.getenv("MYSQL_USER", "root")),
        "password": sec.get("password", os.getenv("MYSQL_PASSWORD", "")),
        "database": sec.get("database", os.getenv("MYSQL_DATABASE", "blood_bank_mysql_db")),
    }


def get_conn(db):
    if db == "SQLite":
        return sqlite3.connect(str(SQLITE_DB))
    return mysql.connector.connect(**get_mysql_cfg())


def placeholder(db):
    return "?" if db == "SQLite" else "%s"


def run_query(db, sql, params=()):
    conn = cur = None
    try:
        conn = get_conn(db)
        cur = conn.cursor()
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        if cur: cur.close()
        if conn: conn.close()


def run_write(db, sql, params=()):
    conn = cur = None
    try:
        conn = get_conn(db)
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()
        return cur.rowcount
    except Exception:
        if conn: conn.rollback()
        raise
    finally:
        if cur: cur.close()
        if conn: conn.close()


def insert_record(db, meta, values):
    ph = ", ".join([placeholder(db)] * len(meta["cols"]))
    sql = f"INSERT INTO {meta['table']} ({', '.join(meta['cols'])}) VALUES ({ph})"
    run_write(db, sql, tuple(values))


def fetch_records(db, meta, filter_val="All", search=""):
    ph = placeholder(db)
    clauses, params = [], []
    if filter_val != "All":
        clauses.append(f"{meta['filter_col']} = {ph}")
        params.append(filter_val)
    if search.strip():
        like = f"%{search.strip()}%"
        cast = "TEXT" if db == "SQLite" else "CHAR"
        or_parts = [f"CAST({c} AS {cast}) LIKE {ph}" for c in meta["cols"]]
        clauses.append("(" + " OR ".join(or_parts) + ")")
        params.extend([like] * len(meta["cols"]))
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"SELECT {', '.join(meta['cols'])} FROM {meta['table']}{where} ORDER BY {meta['pk']}"
    rows = run_query(db, sql, tuple(params))
    return [dict(zip(meta["cols"], r)) for r in rows]


def update_record(db, meta, pk_val, values):
    ph = placeholder(db)
    non_pk = meta["cols"][1:]
    sets = ", ".join(f"{c} = {ph}" for c in non_pk)
    sql = f"UPDATE {meta['table']} SET {sets} WHERE {meta['pk']} = {ph}"
    return run_write(db, sql, tuple(values) + (pk_val,))


def delete_record(db, meta, pk_val):
    ph = placeholder(db)
    return run_write(db, f"DELETE FROM {meta['table']} WHERE {meta['pk']} = {ph}", (pk_val,))


# --- Form Inputs & Validation ---
def record_inputs(db, current=None, key_prefix="c"):
    if db == "MySQL":
        name = st.text_input("Donor Name", value=current["donor_name"] if current else "", key=f"{key_prefix}_name")
        bg_idx = BLOOD_GROUPS.index(current["blood_group"]) if current and current["blood_group"] in BLOOD_GROUPS else 0
        bg = st.selectbox("Blood Group", BLOOD_GROUPS, index=bg_idx, key=f"{key_prefix}_bg")
        phone = st.text_input("Contact Number", value=current["contact_number"] if current else "", key=f"{key_prefix}_phone")
        city = st.text_input("City", value=current["city"] if current else "", key=f"{key_prefix}_city")
        return [name.strip(), bg, phone.strip(), city.strip()]
    donor_ref = st.number_input("Donor Ref ID", min_value=1, step=1, value=int(current["donor_ref_id"]) if current else 101, key=f"{key_prefix}_ref")
    units = st.number_input("Units (ml)", min_value=100, max_value=600, step=50, value=int(current["units_ml"]) if current else 450, key=f"{key_prefix}_units")
    d_val = date.fromisoformat(current["donation_date"]) if current else date.today()
    don_date = st.date_input("Donation Date", value=d_val, key=f"{key_prefix}_date")
    st_idx = STATUSES.index(current["screening_status"]) if current and current["screening_status"] in STATUSES else 0
    status = st.selectbox("Screening Status", STATUSES, index=st_idx, key=f"{key_prefix}_status")
    return [int(donor_ref), int(units), don_date.isoformat(), status]


def validate(db, vals):
    if db == "MySQL":
        name, _, phone, city = vals
        if not name or not city:
            return "Donor Name and City are required."
        if not (phone.isdigit() and 10 <= len(phone) <= 15):
            return "Contact Number must be 10-15 digits."
    return None


# --- Streamlit UI ---
st.set_page_config(page_title="Blood Bank CRUD", page_icon="🩸", layout="centered")
st.title("🩸 Blood Bank Management System")

db = st.sidebar.radio("Select Database", ["SQLite", "MySQL"])
action = st.sidebar.radio("Navigation", ["Create", "Read", "Update", "Delete"])
meta = TABLES[db]

def ensure_mysql_table():
    run_write("MySQL", """
        CREATE TABLE IF NOT EXISTS donors (
            donor_id INT PRIMARY KEY,
            donor_name VARCHAR(100) NOT NULL,
            blood_group VARCHAR(5) NOT NULL,
            contact_number VARCHAR(15) NOT NULL,
            city VARCHAR(50) NOT NULL
        )
    """)
    if run_query("MySQL", "SELECT COUNT(*) FROM donors")[0][0] == 0:
        for row in [
            (101, "Ananya Rao", "O+", "9845011223", "Bengaluru"),
            (102, "Rohan Kulkarni", "A+", "9880122334", "Pune"),
            (104, "Vikram Sharma", "B-", "9811044556", "Delhi"),
            (105, "Karthik Iyer", "AB+", "9900155667", "Dehradun"),
        ]:
            insert_record("MySQL", TABLES["MySQL"], row)


try:
    if db == "MySQL":
        ensure_mysql_table()
    all_rows = fetch_records(db, meta)
    st.caption(f"Connected to **{db}** (`{meta['table']}`) · {len(all_rows)} record(s)")
except Exception as e:
    st.error(f"Database connection failed: {e}")
    if db == "MySQL":
        st.info("Tip: Streamlit Cloud has no local MySQL server. Use SQLite on Cloud, run locally for local MySQL, or add [mysql] credentials in Streamlit Secrets.")
    st.stop()

if action == "Create":
    st.subheader(f"Add New Record ({meta['table']})")
    with st.form("create_form", clear_on_submit=True):
        pk_val = st.number_input(meta["pk"], min_value=1, step=1, value=106 if db == "MySQL" else 5006)
        vals = record_inputs(db, key_prefix="create")
        if st.form_submit_button("Insert Record"):
            err = validate(db, vals)
            if err:
                st.error(err)
            else:
                try:
                    insert_record(db, meta, [int(pk_val)] + vals)
                    st.success(f"Record #{int(pk_val)} inserted successfully.")
                except Exception as e:
                    st.error(f"Insert failed: {e}")

elif action == "Read":
    st.subheader(f"View & Search Records ({meta['table']})")
    c1, c2 = st.columns(2)
    flt = c1.selectbox(f"Filter by {meta['filter_col']}", ["All"] + meta["filter_opts"])
    q = c2.text_input("Search", placeholder="Enter keyword...")
    rows = fetch_records(db, meta, flt, q)
    if rows:
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    else:
        st.info("No records found.")

elif action == "Update":
    st.subheader(f"Update Record ({meta['table']})")
    if not all_rows:
        st.info("No records available.")
    else:
        by_id = {r[meta["pk"]]: r for r in all_rows}
        sel_id = st.selectbox(f"Select {meta['pk']}", list(by_id.keys()))
        with st.form(f"upd_form_{sel_id}"):
            vals = record_inputs(db, current=by_id[sel_id], key_prefix=f"upd_{sel_id}")
            if st.form_submit_button("Update Record"):
                err = validate(db, vals)
                if err:
                    st.error(err)
                else:
                    try:
                        update_record(db, meta, sel_id, vals)
                        st.success(f"Record #{sel_id} updated successfully.")
                    except Exception as e:
                        st.error(f"Update failed: {e}")

elif action == "Delete":
    st.subheader(f"Delete Record ({meta['table']})")
    if not all_rows:
        st.info("No records available.")
    else:
        by_id = {r[meta["pk"]]: r for r in all_rows}
        sel_id = st.selectbox(f"Select {meta['pk']}", list(by_id.keys()))
        st.dataframe(pd.DataFrame([by_id[sel_id]]), width="stretch", hide_index=True)
        if st.checkbox("Confirm permanent deletion", key=f"chk_{sel_id}"):
            if st.button("Delete Record", type="primary"):
                try:
                    delete_record(db, meta, sel_id)
                    st.success(f"Record #{sel_id} deleted.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Delete failed: {e}")
