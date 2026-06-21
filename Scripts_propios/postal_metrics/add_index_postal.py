#!/usr/bin/env python3
import pymysql
import logging

POSTAL_DB = {
    "host": "186.64.112.40",
    "user": "etl_admin",
    "password": "DevPostalDB123",
    "port": 3306,
    "cursorclass": pymysql.cursors.DictCursor,
}

INDEXES = [
    ("messages", "idx_etl_messages_open_loads", "status, timestamp, tag"),
    ("loads", "idx_etl_loads", "message_id, timestamp"),
    ("clicks", "idx_etl_msg_clicks", "message_id, link_id"),
    ("links", "idx_etl_msg_links", "message_id"),
]

WHMCS_INDEXES = [
    ("messages", "idx_etl_messages_open_loads", "status, timestamp, subject"),
    ("loads", "idx_etl_loads", "message_id, timestamp"),
    ("clicks", "idx_etl_msg_clicks", "message_id, link_id"),
    ("links", "idx_etl_msg_links", "message_id"),
]

whmcs_dbs = ["postal-server-8","postal-server-10","postal-server-11","postal-server-13","postal-server-14","postal-server-15","postal-server-16","postal-server-17","postal-server-18"]


logging.basicConfig(
    filename="/var/log/postal_index_ensure.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

def get_postal_dbs(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT schema_name
            FROM information_schema.schemata
            WHERE schema_name LIKE 'postal-server-%'
        """)
        return [r["schema_name"] for r in cur.fetchall()]

def add_permissions(conn, dbs):
    with conn.cursor() as cur:
        for db in dbs:

            grant_sql = f"""
                GRANT SELECT, INDEX, ALTER ON `{db}`.*
                TO 'etl_user'@'186.64.112.80';
            """
            cur.execute(grant_sql)
    conn.commit()

def index_exists(conn, db, table, index):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT COUNT(*) c
            FROM information_schema.statistics
            WHERE table_schema=%s
                AND table_name=%s
                AND index_name=%s
        """, (db, table, index))
        return cur.fetchone()["c"] > 0

def ensure_indexes():
    conn = pymysql.connect(**POSTAL_DB)
    try:
        dbs = get_postal_dbs(conn)
        add_permissions(conn, dbs)
        for db in dbs:
            if db in WHMCS_INDEXES:
                for table, idx, cols in WHMCS_INDEXES:
                    if not index_exists(conn, db, table, idx):
                        sql = f"ALTER TABLE `{db}`.`{table}` ADD INDEX {idx} ({cols})"
                        logging.info(f"Creating index {idx} on {db}.{table}")
                        with conn.cursor() as cur:
                            cur.execute(sql)
            else:
                pass    
                #for table, idx, cols in INDEXES:
                #    if not index_exists(conn, db, table, idx):
                #        sql = f"ALTER TABLE `{db}`.`{table}` ADD INDEX {idx} ({cols})"
                #        logging.info(f"Creating index {idx} on {db}.{table}")
                #        with conn.cursor() as cur:
                #            cur.execute(sql)
            conn.commit()
    finally:
        conn.close()

if __name__ == "__main__":
    ensure_indexes()

#Crear user no root para manejar cambios de index
#CREATE USER 'etl_admin'@'45.236.131.45' IDENTIFIED BY 'DevPostalDB123';
#GRANT SELECT, ALTER ON `postal-server-%`.* TO 'etl_admin'@'45.236.131.45';
#FLUSH PRIVILEGES;