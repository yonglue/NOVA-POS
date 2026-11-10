import os
import sys
import psycopg

def main():
    pg_pass = os.environ.get("PG_PASS")
    db_pass = os.environ.get("DB_PWD")
    if not pg_pass or not db_pass:
        print("[ERROR] Missing env vars for DB init.")
        sys.exit(1)

    try:
        # 连 postgres 库执行建用户和建库
        conn = psycopg.connect(host="localhost", port=5432, user="postgres", password=pg_pass, autocommit=True)
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname='tos_erp'")
            if not cur.fetchone():
                cur.execute(f"CREATE USER tos_erp WITH PASSWORD '{db_pass}';")
            else:
                cur.execute(f"ALTER USER tos_erp WITH PASSWORD '{db_pass}';")
            
            cur.execute("SELECT 1 FROM pg_database WHERE datname='tos_erp'")
            if not cur.fetchone():
                cur.execute(f"CREATE DATABASE tos_erp OWNER tos_erp ENCODING 'UTF8';")
            
            cur.execute("GRANT ALL PRIVILEGES ON DATABASE tos_erp TO tos_erp;")
        print("[OK] Database initialized successfully.")
    except Exception as e:
        print(f"[ERROR] DB init failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
