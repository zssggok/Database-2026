USE shiyin;
-- API所需的新事务入口；只新增对象，不覆盖原有47个过程。
DELIMITER $$

CREATE PROCEDURE sp_upload_track_full(
    IN p_actor INT, IN p_name VARCHAR(100), IN p_seconds INT,
    IN p_path VARCHAR(1024), IN p_hash CHAR(64), IN p_album INT,
    IN p_artists JSON, IN p_tags JSON
)
BEGIN
    SET TRANSACTION READ WRITE;
    BEGIN
        DECLARE v_track INT;
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            ROLLBACK;
            RESIGNAL;
        END;
        START TRANSACTION;
        IF NOT EXISTS(SELECT 1 FROM users WHERE user_id=p_actor) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='用户不存在';
        END IF;
        IF p_name IS NULL OR CHAR_LENGTH(TRIM(p_name))=0 OR p_path IS NULL
           OR CHAR_LENGTH(TRIM(p_path))=0 OR p_hash IS NULL
           OR NOT REGEXP_LIKE(p_hash,'^[0-9A-Fa-f]{64}$','c')
           OR p_seconds IS NULL OR p_seconds<=0 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='音乐字段不合法';
        END IF;
        IF p_artists IS NULL OR p_tags IS NULL
           OR JSON_TYPE(p_artists)<>'ARRAY' OR JSON_TYPE(p_tags)<>'ARRAY' THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='歌手和标签必须是JSON数组';
        END IF;
        INSERT INTO tracks(track_name,track_duration_seconds,track_audio_path,
            track_audio_hash,track_uploader_id,track_album_id)
        VALUES(p_name,p_seconds,p_path,LOWER(p_hash),p_actor,p_album);
        SET v_track=LAST_INSERT_ID();
        INSERT INTO track_artists(track_id,artist_id)
        SELECT v_track,j.id FROM JSON_TABLE(p_artists,'$[*]'
            COLUMNS(id INT PATH '$' ERROR ON ERROR)) j;
        INSERT INTO track_tags(track_id,tag_id)
        SELECT v_track,j.id FROM JSON_TABLE(p_tags,'$[*]'
            COLUMNS(id INT PATH '$' ERROR ON ERROR)) j;
        COMMIT;
        SELECT v_track AS track_id;
    END;
END$$

CREATE PROCEDURE sp_add_comment_returning(IN p_actor INT, IN p_track INT, IN p_content TEXT)
BEGIN
    SET TRANSACTION READ WRITE;
    BEGIN
        DECLARE v_status VARCHAR(16) DEFAULT NULL;
        DECLARE v_comment INT;
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            ROLLBACK;
            RESIGNAL;
        END;
        START TRANSACTION;
        IF NOT EXISTS(SELECT 1 FROM users WHERE user_id=p_actor) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='用户不存在';
        END IF;
        IF p_content IS NULL OR CHAR_LENGTH(TRIM(p_content))=0 OR CHAR_LENGTH(p_content)>1000 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='评论需要1至1000个字符';
        END IF;
        SELECT track_status INTO v_status FROM tracks WHERE track_id=p_track FOR UPDATE;
        IF v_status IS NULL OR v_status<>'approved' THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='只能评论审核通过的音乐';
        END IF;
        INSERT INTO comments(comment_user_id,comment_track_id,comment_content)
        VALUES(p_actor,p_track,p_content);
        SET v_comment=LAST_INSERT_ID();
        COMMIT;
        SELECT v_comment AS comment_id;
    END;
END$$
DELIMITER ;
