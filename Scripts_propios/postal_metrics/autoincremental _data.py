#!/root/python3_postal/bin/python3
import pymysql
import logging
import argparse
from datetime import datetime, timedelta, timezone

POSTAL = {
    "host": "186.64.112.40",
    "user": "etl_admin",
    "password": "DevPostalDB123",
    "port": 3306,
    "cursorclass": pymysql.cursors.DictCursor,
}

ANALYTICS = {
    "host": "127.0.0.1",
    "user": "analytics",
    "password": "DevPostalDB123",
    "database": "postal_analytics",
    "port": 3306,
    "cursorclass": pymysql.cursors.DictCursor,
}

logging.basicConfig(
    filename="/var/log/postal_etl_daily.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

teams_dbs = {"postal-server-"}

whmcs_dbs = {"postal-server-8":"Hosty","postal-server-10":"BoxHosting","postal-server-11":"LiveHost","postal-server-13":"SolucionHost","postal-server-14":"SitioHost","postal-server-15":"Rackeo","postal-server-16":"BlueHosting","postal-server-17":"MyHaulmer","postal-server-18":"Opencloud"}

def utc_day_range():
    yday = datetime.now(timezone.utc).date() - timedelta(days=1)
    start = int(datetime(yday.year, yday.month, yday.day, tzinfo=timezone.utc).timestamp())
    end = int(datetime.now(timezone.utc).timestamp())
    #end = start + 5184000
    return yday.isoformat(), start, end

def get_postal_dbs(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT schema_name
            FROM information_schema.schemata
            WHERE schema_name LIKE 'postal-server-%'
        """)
        return [r["schema_name"] for r in cur.fetchall()]

def run_etl(dry_run=False):
    stat_date, start, end = utc_day_range()

    pconn = pymysql.connect(**POSTAL)
    aconn = pymysql.connect(**ANALYTICS)

    try:
        pdbs = get_postal_dbs(pconn)

        for db in pdbs:
            logging.info(f"Processing {db}")

            with pconn.cursor() as pc, aconn.cursor() as ac:

                if db not in whmcs_dbs:
                    # mensajes all
                    pc.execute(f"""
                        SELECT DATE(FROM_UNIXTIME(timestamp)) AS stat_date, tag, status, COUNT(*) total
                        FROM `{db}`.messages
                        WHERE status = 'Sent'
                            AND tag is not NULL AND timestamp >= %s AND timestamp < %s
                        GROUP BY stat_date, tag, status
                    """, (start, end))

                    rows = pc.fetchall()
                    logging.info(f"{db} messages rows: {len(rows)}")

                    for r in rows:
                        if dry_run:
                            logging.info(f"[DRY] messages {db} {r}")
                        else:
                            ac.execute("""
                                INSERT INTO stats_messages_daily
                                (stat_date, source_db, tag, status, total)
                                VALUES (%s,%s,%s,%s,%s)
                                ON DUPLICATE KEY UPDATE total=VALUES(total)
                            """, (r["stat_date"], db, r["tag"], r["status"], r["total"]))
                
                    # opens all
                    pc.execute(f"""
                        SELECT DATE(FROM_UNIXTIME(m.timestamp)) AS stat_date, m.tag, m.status, COUNT(DISTINCT m.id) total
                        FROM `{db}`.messages m
                        JOIN `{db}`.loads l ON l.message_id=m.id
                        WHERE m.tag is not NULL AND m.timestamp >= %s AND l.timestamp - m.timestamp > 10
                        GROUP BY stat_date, m.tag, m.status
                    """, (start, end))

                    rows = pc.fetchall()
                    logging.info(f"{db} opens rows: {len(rows)}")

                    for r in rows:
                        if dry_run:
                            logging.info(f"[DRY] opens {db} {r}")
                        else:
                            ac.execute("""
                                INSERT INTO stats_opens_daily
                                (stat_date, source_db, tag, status, total)
                                VALUES (%s,%s,%s,%s,%s)
                                ON DUPLICATE KEY UPDATE total=VALUES(total)
                            """, (r["stat_date"], db, r["tag"], r["status"], r["total"]))

                    # clicks all
                    pc.execute(f"""
                        SELECT DATE(FROM_UNIXTIME(m.timestamp)) AS stat_date, m.tag, l.url,
                                COUNT(DISTINCT l.message_id) ml,
                                COUNT(DISTINCT c.message_id) mc
                        FROM `{db}`.links l
                        JOIN `{db}`.messages m ON m.id=l.message_id
                        LEFT JOIN (
                            SELECT DISTINCT message_id, link_id
                            FROM `{db}`.clicks
                        ) c ON c.message_id=l.message_id AND c.link_id=l.id
                        WHERE m.tag is not NULL AND m.timestamp >= %s AND m.timestamp < %s
                        GROUP BY stat_date, m.tag, l.url
                    """, (start, end))

                    rows = pc.fetchall()
                    logging.info(f"{db} clicks rows: {len(rows)}")

                    for r in rows:
                        if dry_run:
                            logging.info(f"[DRY] clicks {db} {r}")
                        else:
                            ac.execute("""
                                INSERT INTO stats_clicks_daily
                                (stat_date, source_db, tag, url,
                                mensajes_con_link, mensajes_con_click)
                                VALUES (%s,%s,%s,%s,%s,%s)
                                ON DUPLICATE KEY UPDATE
                                    mensajes_con_link=VALUES(mensajes_con_link),
                                    mensajes_con_click=VALUES(mensajes_con_click)
                            """, (r["stat_date"], db, r["tag"], r["url"], r["ml"], r["mc"]))
                
                else:
                    #mensajes WHMCS
                    pc.execute(f"""
                        SELECT DATE(FROM_UNIXTIME(timestamp)) AS stat_date, subject, status, COUNT(*) total
                        FROM `{db}`.messages
                        WHERE status = 'Sent'
                            AND subject is not NULL AND timestamp >= %s AND timestamp < %s
                        GROUP BY stat_date, subject, status
                    """, (start, end))

                    rows = pc.fetchall()
                    logging.info(f"{db} messages rows: {len(rows)}")

                    for r in rows:
                        if dry_run:
                            logging.info(f"[DRY] messages {db} {r}")
                        else:
                            ac.execute("""
                                INSERT INTO stats_messages_daily_whmcs
                                (stat_date, source_db, subject, status, total)
                                VALUES (%s,%s,%s,%s,%s)
                                ON DUPLICATE KEY UPDATE total=VALUES(total)
                            """, (r["stat_date"], whmcs_dbs.get(db), r["subject"], r["status"], r["total"]))

                    # opens WHMCS
                    pc.execute(f"""
                        SELECT DATE(FROM_UNIXTIME(m.timestamp)) AS stat_date, m.subject, m.status, COUNT(DISTINCT m.id) total
                        FROM `{db}`.messages m
                        JOIN `{db}`.loads l ON l.message_id=m.id
                        WHERE m.subject is not NULL AND m.timestamp >= %s AND l.timestamp - m.timestamp > 10
                        GROUP BY stat_date, m.subject, m.status
                    """, (start, end))

                    rows = pc.fetchall()
                    logging.info(f"{db} opens rows: {len(rows)}")

                    for r in rows:
                        if dry_run:
                            logging.info(f"[DRY] opens {db} {r}")
                        else:
                            ac.execute("""
                                INSERT INTO stats_opens_daily_whmcs
                                (stat_date, source_db, subject, status, total)
                                VALUES (%s,%s,%s,%s,%s)
                                ON DUPLICATE KEY UPDATE total=VALUES(total)
                            """, (r["stat_date"], whmcs_dbs.get(db), r["subject"], r["status"], r["total"]))


                    #clicks WHMCS
                    pc.execute(f"""
                        SELECT DATE(FROM_UNIXTIME(m.timestamp)) AS stat_date, m.subject, l.url,
                                COUNT(DISTINCT l.message_id) ml,
                                COUNT(DISTINCT c.message_id) mc
                        FROM `{db}`.links l
                        JOIN `{db}`.messages m ON m.id=l.message_id
                        LEFT JOIN (
                            SELECT DISTINCT message_id, link_id
                            FROM `{db}`.clicks
                        ) c ON c.message_id=l.message_id AND c.link_id=l.id
                        WHERE m.subject is not NULL AND m.timestamp >= %s AND m.timestamp < %s
                        GROUP BY stat_date, m.subject, l.url
                    """, (start, end))

                    rows = pc.fetchall()
                    logging.info(f"{db} clicks rows: {len(rows)}")

                    for r in rows:
                        if dry_run:
                            logging.info(f"[DRY] clicks {db} {r}")
                        else:
                            ac.execute("""
                                INSERT INTO stats_clicks_daily_whmcs
                                (stat_date, source_db, subject, url,
                                mensajes_con_link, mensajes_con_click)
                                VALUES (%s,%s,%s,%s,%s,%s)
                                ON DUPLICATE KEY UPDATE
                                    mensajes_con_link=VALUES(mensajes_con_link),
                                    mensajes_con_click=VALUES(mensajes_con_click)
                            """, (r["stat_date"], whmcs_dbs.get(db), r["subject"], r["url"], r["ml"], r["mc"]))
                
                
            if not dry_run:
                aconn.commit()

    finally:
        pconn.close()
        aconn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    run_etl(dry_run=args.dry_run)