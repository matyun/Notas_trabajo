USE mysql;

DELIMITER $$

CREATE PROCEDURE ensure_postal_indexes()
BEGIN
    DECLARE done INT DEFAULT FALSE;
    DECLARE dbname VARCHAR(64);
    DECLARE idx_exists INT DEFAULT 0;

    DECLARE cur CURSOR FOR
        SELECT schema_name
        FROM information_schema.schemata
        WHERE schema_name LIKE 'postal-server-%';

    DECLARE CONTINUE HANDLER FOR NOT FOUND SET done = TRUE;

    OPEN cur;
    loop_db: LOOP
        FETCH cur INTO dbname;
        IF done THEN LEAVE loop_db; END IF;

        -- 1) messages: índice para ETL diario por fecha + agrupaciones
        SELECT COUNT(*) INTO idx_exists
        FROM information_schema.statistics
        WHERE table_schema = dbname
          AND table_name = 'messages'
          AND index_name = 'idx_etl_ts_tag_status';

        IF idx_exists = 0 THEN
            SET @sql = CONCAT(
              'ALTER TABLE `', dbname, '`.messages ',
              'ADD INDEX idx_etl_ts_tag_status (timestamp, tag, status);'
            );
            PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
        END IF;

        -- 2) loads: acelera JOIN por message_id
        SELECT COUNT(*) INTO idx_exists
        FROM information_schema.statistics
        WHERE table_schema = dbname
          AND table_name = 'loads'
          AND index_name = 'idx_etl_message_id';

        IF idx_exists = 0 THEN
            SET @sql = CONCAT(
              'ALTER TABLE `', dbname, '`.loads ',
              'ADD INDEX idx_etl_message_id (message_id);'
            );
            PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
        END IF;

        -- 3) clicks: acelera DISTINCT (message_id, link_id)
        SELECT COUNT(*) INTO idx_exists
        FROM information_schema.statistics
        WHERE table_schema = dbname
          AND table_name = 'clicks'
          AND index_name = 'idx_etl_msg_link';

        IF idx_exists = 0 THEN
            SET @sql = CONCAT(
              'ALTER TABLE `', dbname, '`.clicks ',
              'ADD INDEX idx_etl_msg_link (message_id, link_id);'
            );
            PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
        END IF;

        -- 4) links: acelera JOIN por message_id
        SELECT COUNT(*) INTO idx_exists
        FROM information_schema.statistics
        WHERE table_schema = dbname
          AND table_name = 'links'
          AND index_name = 'idx_etl_message_id';

        IF idx_exists = 0 THEN
            SET @sql = CONCAT(
              'ALTER TABLE `', dbname, '`.links ',
              'ADD INDEX idx_etl_message_id (message_id);'
            );
            PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
        END IF;

    END LOOP;
    CLOSE cur;
END$$

DELIMITER ;
