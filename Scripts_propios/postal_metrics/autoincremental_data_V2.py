#!/root/venv_postal_metrics/bin/python3
import pymysql
import logging
import argparse
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone

POSTAL = {
    "host": "40.90.241.25",
    "user": "etl_user",
    "password": "4HTg&7JeiqHn&6D7",
    "port": 3306,
    "cursorclass": pymysql.cursors.DictCursor,
}

ANALYTICS = {
    "host": "127.0.0.1",
    "user": "review_data_user",
    "password": "(GoVo&LzrmNdXx5YPn",
    "database": "postal_metrics",
    "port": 3306,
    "cursorclass": pymysql.cursors.DictCursor,
}

whmcs_dbs = {
    "postal-server-8":"Hosty","postal-server-10":"BoxHosting","postal-server-11":"LiveHost",
    "postal-server-13":"SolucionHost","postal-server-14":"SitioHost","postal-server-15":"Rackeo",
    "postal-server-16":"BlueHosting","postal-server-17":"MyHaulmer","postal-server-18":"Opencloud"
}

SUBJECT_CLEAN_SQL = """
    LOWER(
        TRIM(
            REGEXP_REPLACE(
                REGEXP_REPLACE(
                    REGEXP_REPLACE(
                        REGEXP_REPLACE(
                            REGEXP_REPLACE(
                                REGEXP_REPLACE(
                                    subject,
                                    '\\\\[Ticket ID: [0-9]+\\\\]', ''
                                ),
                                '#[0-9]+', ''
                            ),
                            '[0-9]{1,3}(\\\\.[0-9]{1,3}){3}', ''
                        ),
                        '[a-zA-Z0-9.-]+\\\\.[a-zA-Z]{2,}', ''
                    ),
                    '[0-9]{4}-[0-9]{2}-[0-9]{2}', ''
                ),
                '# [0-9]+', ''
            )
        )
    )
    """

TYPE_TABLE_CONFIG = {
    "messages_opens": {
        "source": "stats_messages_opens_daily_whmcs",
        "target": "stats_messages_opens_daily_whmcs_normalized",
        "metrics": [
            "SUM(total_sent) AS total_sent",
            "SUM(total_opened) AS total_opened"
        ],
        "fields": ["total_sent", "total_opened"]
    },
    "opens_time": {
        "source": "stats_opens_time_daily_whmcs",
        "target": "stats_opens_time_daily_whmcs_normalized",
        "metrics": [
            "SUM(total_opened) AS total_opened",
            "SUM(avg_open_seconds * total_opened) / NULLIF(SUM(total_opened), 0) AS avg_open_seconds",
            "MIN(min_open_seconds) AS min_open_seconds",
            "MAX(max_open_seconds) AS max_open_seconds"
        ],
        "fields": [
            "total_opened",
            "avg_open_seconds",
            "min_open_seconds",
            "max_open_seconds"
        ]
    },
    "clicks": {
        "source": "stats_clicks_daily_whmcs",
        "target": "stats_clicks_daily_whmcs_normalized",
        "extra_trim": "TRIM(TRAILING '/' FROM TRIM(SUBSTRING_INDEX(url, '?', 1))) AS url_clean",
        "metrics": [
            "SUM(msg_with_link) AS msg_with_link",
            "SUM(msg_with_click) AS msg_with_click"
        ],
        "fields": [
            "url",
            "msg_with_link",
            "msg_with_click"
        ]
    }
}

logging.basicConfig(
    filename="/var/log/postal_etl_daily.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

def utc_day_range():
    yday = datetime.now(timezone.utc).date() - timedelta(days=1)
    start = int(datetime(yday.year, yday.month, yday.day, tzinfo=timezone.utc).timestamp())
    end = int((datetime(yday.year, yday.month, yday.day, tzinfo=timezone.utc) + timedelta(days=1)).timestamp())
    return yday.isoformat(), start, end

def get_postal_dbs(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT schema_name
            FROM information_schema.schemata
            WHERE schema_name LIKE 'postal-server-%'
        """)
        return [r["schema_name"] for r in cur.fetchall()]

def get_org(conn, mailserver_id):
    #conn = pymysql.connect(**POSTAL)
    with conn.cursor() as cur:
        cur.execute("""
            SELECT 
                organization_id,
                name
            FROM postal.servers
            WHERE id = %s
            """, (mailserver_id,))
        result = cur.fetchone()
        if not result:
            return None
        
        org_id = result["organization_id"]
        server_name = result["name"]
        
        cur.execute("""
            SELECT name
            FROM postal.organizations
            WHERE id = %s
        """, (org_id,))
        
        org = cur.fetchone()
        if org:
            return org["name"], server_name
        else:
            return None, server_name

def remove_invalid_characters(text):
    if not text:
        return text

    text = re.sub(r"[\U00010000-\U0010ffff]", "", text)
    text = re.sub(r'[\uFE00-\uFE0F]', '', text)
    text = text.encode("utf-8", "ignore").decode("utf-8")
    text = re.sub(r"\s+", " ", text)

    return text.strip()

def run_etl(dry_run=False):
    stat_date, start, end = utc_day_range()

    pconn = pymysql.connect(**POSTAL)
    aconn = pymysql.connect(**ANALYTICS, charset='utf8mb4')

    try:
        pdbs = get_postal_dbs(pconn)

        for db in pdbs:
            server_id = int(db.split("-")[-1])
            org_name, server_name = get_org(pconn, server_id)
            logging.info(f"Procesando Database: {db} | Organizacion: {org_name} | Servidor: {server_name}")

            with pconn.cursor() as pc, aconn.cursor() as ac:
                
                is_whmcs = db in whmcs_dbs
                #server_id = int(db.split("-")[-1])
                #print("Se trabaja en el SERVER con ID: ", server_id)
                #print("Organization_name is: ", get_org(server_id))
                
                field = "subject" if is_whmcs else "tag"
                source = whmcs_dbs.get(db, db) if is_whmcs else org_name
                # ========
                # Obtiene datos globales de metricas
                # ===========
                
                pc.execute(f"""
                    SELECT 
                        DATE(FROM_UNIXTIME(time)) AS fecha,
                        incoming,
                        outgoing,
                        bounces,
                        held
                    FROM `{db}`.stats_daily;
                """,())
                
                rows = pc.fetchall()
                
                data = []
                
                for r in rows:
                    data.append((
                        r["fecha"],
                        org_name,
                        server_name,
                        r["outgoing"],
                        r["bounces"],
                        r["incoming"],
                        r["held"]
                    ))
                
                if not dry_run and data:
                    query = f"""
                        INSERT INTO stats_global
                        (stat_date, org_name, server_name, outgoing, bounces, incoming, held)
                        VALUES (%s,%s,%s,%s,%s,%s,%s)
                        ON DUPLICATE KEY UPDATE
                            outgoing = VALUES(outgoing),
                            bounces = VALUES(bounces),
                            incoming = VALUES(incoming),
                            held = VALUES(held)
                        """
                    batch_size = 1000

                    for i in range(0, len(data), batch_size):
                        batch = data[i:i+batch_size]
                        ac.executemany(query, batch)
                
                # =========================================================
                # ENVIOS + APERTURAS
                # =========================================================
                pc.execute(f"""
                    SELECT
                        DATE(FROM_UNIXTIME(m.timestamp)) AS stat_date,
                        m.{field} AS field_val,

                        COUNT(*) AS total_sent,

                        SUM(
                            EXISTS (
                                SELECT 1
                                FROM `{db}`.loads l
                                WHERE l.message_id = m.id
                                AND l.timestamp > m.timestamp + 10
                            )
                        ) AS total_opened

                    FROM `{db}`.messages m

                    WHERE m.status = 'Sent'
                    AND m.{field} IS NOT NULL
                    AND m.timestamp >= %s
                    AND m.timestamp < %s

                    GROUP BY stat_date, field_val
                """, (start, end))

                rows = pc.fetchall()

                if is_whmcs:
                    destiny_db = "stats_messages_opens_daily_whmcs"
                else:
                    destiny_db = "stats_messages_opens_daily"

                data = []

                for r in rows:
                    field_val = remove_invalid_characters(r["field_val"]) if is_whmcs else r["field_val"]

                    data.append((
                        r["stat_date"],
                        source,
                        field_val,
                        r["total_sent"],
                        r["total_opened"]
                    ))

                if not dry_run and data:
                    query = f"""
                        INSERT INTO {destiny_db}
                        (stat_date, source_db, {field}, total_sent, total_opened)
                        VALUES (%s,%s,%s,%s,%s)
                        ON DUPLICATE KEY UPDATE
                            total_sent=VALUES(total_sent),
                            total_opened=VALUES(total_opened)
                    """
                    batch_size = 1000

                    for i in range(0, len(data), batch_size):
                        batch = data[i:i+batch_size]
                        ac.executemany(query, batch)

                # =========================================================
                # TIEMPOS DE APERTURA
                # =========================================================
                pc.execute(f"""
                    SELECT
                        DATE(FROM_UNIXTIME(m.timestamp)) AS stat_date,
                        m.{field} AS field_val,

                        COUNT(f.message_id) AS total_opened,

                        AVG(f.first_valid_open - m.timestamp) AS avg_open_seconds,
                        MIN(f.first_valid_open - m.timestamp) AS min_open_seconds,
                        MAX(f.first_valid_open - m.timestamp) AS max_open_seconds

                    FROM `{db}`.messages m

                    LEFT JOIN (
                        SELECT l.message_id, MIN(l.timestamp) AS first_valid_open
                        FROM `{db}`.loads l
                        JOIN `{db}`.messages m2 ON m2.id = l.message_id
                        WHERE l.timestamp > m2.timestamp + 10
                        GROUP BY l.message_id
                    ) f ON f.message_id = m.id

                    WHERE m.status = 'Sent'
                    AND m.{field} IS NOT NULL
                    AND m.timestamp >= %s
                    AND m.timestamp < %s

                    GROUP BY stat_date, field_val
                """, (start, end))

                rows = pc.fetchall()

                if is_whmcs:
                    destiny_db = "stats_opens_time_daily_whmcs"
                else:
                    destiny_db = "stats_opens_time_daily"

                data = []

                for r in rows:
                    field_val = remove_invalid_characters(r["field_val"]) if is_whmcs else r["field_val"]

                    data.append((
                        r["stat_date"],
                        source,
                        field_val,
                        r["total_opened"],
                        r["avg_open_seconds"],
                        r["min_open_seconds"],
                        r["max_open_seconds"]
                    ))

                if not dry_run and data:
                    query = f"""
                        INSERT INTO {destiny_db}
                        (stat_date, source_db, {field}, total_opened,
                        avg_open_seconds, min_open_seconds, max_open_seconds)
                        VALUES (%s,%s,%s,%s,%s,%s,%s)
                        ON DUPLICATE KEY UPDATE
                            total_opened=VALUES(total_opened),
                            avg_open_seconds=VALUES(avg_open_seconds),
                            min_open_seconds=VALUES(min_open_seconds),
                            max_open_seconds=VALUES(max_open_seconds)
                    """
                    batch_size = 1000

                    for i in range(0, len(data), batch_size):
                        batch = data[i:i+batch_size]
                        ac.executemany(query, batch)
                # =========================================================
                # CLICKS
                # =========================================================
                pc.execute(f"""
                    SELECT
                        DATE(FROM_UNIXTIME(m.timestamp)) AS stat_date,
                        m.{field} AS field_val,
                        l.url,

                        COUNT(DISTINCT l.message_id) AS ml,
                        COUNT(DISTINCT c.message_id) AS mc

                    FROM `{db}`.links l
                    JOIN `{db}`.messages m ON m.id = l.message_id

                    LEFT JOIN `{db}`.clicks c
                        ON c.message_id = l.message_id
                        AND c.link_id = l.id

                    WHERE m.status = 'Sent'
                    AND m.{field} IS NOT NULL
                    AND m.timestamp >= %s
                    AND m.timestamp < %s

                    GROUP BY stat_date, field_val, l.url
                """, (start, end))

                rows = pc.fetchall()

                if is_whmcs:
                    destiny_db = "stats_clicks_daily_whmcs"
                else:
                    destiny_db = "stats_clicks_daily"

                data = []

                for r in rows:
                    field_val = remove_invalid_characters(r["field_val"]) if is_whmcs else r["field_val"]
                    url = remove_invalid_characters(r["url"])

                    data.append((
                        r["stat_date"],
                        source,
                        field_val,
                        url,
                        r["ml"],
                        r["mc"]
                    ))

                if not dry_run and data:
                    query = f"""
                        INSERT INTO {destiny_db}
                        (stat_date, source_db, {field}, url,
                        msg_with_link, msg_with_click)
                        VALUES (%s,%s,%s,%s,%s,%s)
                        ON DUPLICATE KEY UPDATE
                            msg_with_link=VALUES(msg_with_link),
                            msg_with_click=VALUES(msg_with_click)
                    """
                    batch_size = 1000

                    for i in range(0, len(data), batch_size):
                        batch = data[i:i+batch_size]
                        ac.executemany(query, batch)

            if not dry_run:
                aconn.commit()
        
        for table_type in TYPE_TABLE_CONFIG:
            #print("TABLE TIPE: ", table_type)
            normalized_data(table_type)
    
    except Exception as e:
        logging.exception(f"Error en insertar datos: {e}")
            
    finally:
        pconn.close()
        aconn.close()
    
def normalized_data(table_key):
    conn = pymysql.connect(**ANALYTICS, charset='utf8mb4')

    cfg = TYPE_TABLE_CONFIG[table_key]

    try:
        read = conn.cursor()
        write = conn.cursor()

        target_date = datetime.now(timezone.utc).date() - timedelta(days=1)

        extra_select = ""
        extra_group = ""

        if table_key == "clicks":
            extra_select = f", {cfg['extra_trim']}"
            extra_group = ", url_clean"

        query_select = f"""
            SELECT
                stat_date,
                source_db,
                {SUBJECT_CLEAN_SQL} AS subject_clean
                {extra_select},
                {",".join(cfg["metrics"])}
            FROM {cfg["source"]}
            WHERE stat_date = %s
            GROUP BY stat_date, source_db, subject_clean {extra_group}
        """

        read.execute(query_select, (target_date,))
        rows = read.fetchall()

        # =========================
        # ARMAR DATA
        # =========================
        data = []

        for r in rows:
            base = [
                r["stat_date"],
                r["source_db"],
                r["subject_clean"]
            ]

            if table_key == "clicks":
                base.append(r["url_clean"])

            metric_values = [r[m.split(" AS ")[1]] for m in cfg["metrics"]]

            values = base + metric_values
            data.append(values)

        # =========================
        # INSERT BATCH
        # =========================
        if data:
            insert_fields = ["stat_date", "source_db", "subject"] + cfg["fields"]

            placeholders = ",".join(["%s"] * len(insert_fields))

            update_clause = ",".join([
                f"{f}=VALUES({f})" for f in cfg["fields"]
            ])

            query_insert = f"""
                INSERT INTO {cfg["target"]}
                ({",".join(insert_fields)})
                VALUES ({placeholders})
                ON DUPLICATE KEY UPDATE {update_clause}
            """

            batch_size = 1000

            for i in range(0, len(data), batch_size):
                batch = data[i:i+batch_size]
                write.executemany(query_insert, batch)

        conn.commit()

    except Exception as e:
        logging.exception(f"Error en normalized_data ({table_key}): {e}")

    finally:
        conn.close()
    
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    run_etl(dry_run=args.dry_run)
