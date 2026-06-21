#!/root/python3_postal/bin/python3

import pymysql
from datetime import datetime, timedelta, timezone

ANALYTICS = {
    "host": "127.0.0.1",
    "user": "review_data_user",
    "password": "(GoVo&LzrmNdXx5YPn",
    "database": "postal_metrics",
    "port": 3306,
    "cursorclass": pymysql.cursors.DictCursor,
}

def utc_day_range():
    yday = datetime.now(timezone.utc).date() - timedelta(days=1)
    start = int(datetime(yday.year, yday.month, yday.day, tzinfo=timezone.utc).timestamp())
    end = int((datetime(yday.year, yday.month, yday.day, tzinfo=timezone.utc) + timedelta(days=1)).timestamp())
    return yday.isoformat(), start, end

    
def normalize_data(conn, database):
    with conn.cursor() as cur:
        if database == "stats_messages_opens_daily_whmcs":
            cur.execute("""SELECT
                stat_date,
                source_db,
                TRIM(
                    REGEXP_REPLACE(
                        REGEXP_REPLACE(
                            REGEXP_REPLACE(
                                REGEXP_REPLACE(
                                    REGEXP_REPLACE(
                                        REGEXP_REPLACE(
                                            subject,
                                            '\\[Ticket ID: [0-9]+\\]', ''
                                        ),
                                        '#[0-9]+', ''
                                    ),
                                    '[0-9]{1,3}(\\.[0-9]{1,3}){3}', ''
                                ),
                                '[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}', ''
                            ),
                            '[0-9]{4}-[0-9]{2}-[0-9]{2}', ''
                        ),
                        '# [0-9]+', ''
                    )
                ) AS subject_clean,
                SUM(total_sent) AS total_se,
                SUM(total_opened) AS total_ope
                FROM stats_messages_opens_daily_whmcs
                GROUP BY stat_date, source_db, subject_clean;"""
            )
        if database == 'stats_opens_time_daily_whmcs':
            cur.execute("""SELECT
                    stat_date,
                    source_db,
                    TRIM(
                        REGEXP_REPLACE(
                            REGEXP_REPLACE(
                                REGEXP_REPLACE(
                                    REGEXP_REPLACE(
                                        REGEXP_REPLACE(
                                            REGEXP_REPLACE(
                                                subject,
                                                '\\[Ticket ID: [0-9]+\\]', ''
                                            ),
                                            '#[0-9]+', ''
                                        ),
                                        '[0-9]{1,3}(\\.[0-9]{1,3}){3}', ''
                                    ),
                                    '[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}', ''
                                ),
                                '[0-9]{4}-[0-9]{2}-[0-9]{2}', ''
                            ),
                            '# [0-9]+', ''
                        )
                    ) AS subject_clean,
                    SUM(total_opened) AS total_opens,
                    avg(avg_open_seconds) AS avg_open_seconds,
                    avg(min_open_seconds) AS min_open_seconds,
                    avg(max_open_seconds) AS max_open_seconds
                    FROM stats_opens_time_daily_whmcs
                    GROUP BY stat_date, source_db, subject_clean;"""
                )
        
        if database == 'stats_clicks_daily_whmcs':
            cur.execute("""SELECT
                    stat_date,
                    source_db,
                    TRIM(
                        REGEXP_REPLACE(
                            REGEXP_REPLACE(
                                REGEXP_REPLACE(
                                    REGEXP_REPLACE(
                                        REGEXP_REPLACE(
                                            REGEXP_REPLACE(
                                                subject,
                                                '\\[Ticket ID: [0-9]+\\]', ''
                                            ),
                                            '#[0-9]+', ''
                                        ),
                                        '[0-9]{1,3}(\\.[0-9]{1,3}){3}', ''
                                    ),
                                    '[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}', ''
                                ),
                                '[0-9]{4}-[0-9]{2}-[0-9]{2}', ''
                            ),
                            '# [0-9]+', ''
                        )
                    ) AS subject_clean,
                    url,
                    SUM(msg_with_link) AS msg_with_link,
                    SUM(msg_with_click) AS msg_with_click
                    FROM stats_clicks_daily_whmcs
                    GROUP BY stat_date, source_db, subject_clean, url;"""
                )