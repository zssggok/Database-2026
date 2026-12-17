USE shiyin;
DELIMITER $$

CREATE PROCEDURE sp_change_playlist_tracks(
    IN p_actor INT, IN p_playlist INT, IN p_action VARCHAR(16),
    IN p_ids JSON, IN p_previous JSON
)
BEGIN
    SET TRANSACTION READ WRITE;
    BEGIN
        DECLARE v_owner INT;
        DECLARE v_highest BIGINT;
        DECLARE v_count INT;
        DECLARE v_from INT;
        DECLARE v_to INT;
        DECLARE v_source INT;
        DECLARE v_target INT;
        DECLARE v_mapping JSON;
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            ROLLBACK;
            RESIGNAL;
        END;
        START TRANSACTION;
        SELECT playlist_creator_id INTO v_owner
        FROM playlists WHERE playlist_id=p_playlist FOR UPDATE;
        IF v_owner IS NULL OR NOT (v_owner <=> p_actor) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='歌单不存在或不属于当前用户';
        END IF;
        SELECT COALESCE(MAX(position),0) INTO v_highest
        FROM playlist_tracks WHERE playlist_id=p_playlist;

        IF p_action='add' THEN
            SELECT COUNT(*) INTO v_count
            FROM JSON_TABLE(p_ids,'$[*]' COLUMNS(id INT PATH '$')) j
            JOIN tracks t ON t.track_id=j.id AND t.track_status='approved' FOR UPDATE OF t;
            IF v_count<>JSON_LENGTH(p_ids) THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='批量曲目不可用';
            END IF;
            IF EXISTS(
                SELECT 1 FROM playlist_tracks pt
                JOIN JSON_TABLE(p_ids,'$[*]' COLUMNS(id INT PATH '$')) j ON j.id=pt.track_id
                WHERE pt.playlist_id=p_playlist
            ) THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='批量曲目已经存在';
            END IF;
            IF v_highest + v_count>2147483647 THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='歌单位置超过INT上限';
            END IF;
            INSERT INTO playlist_tracks(playlist_id,track_id,position)
            SELECT p_playlist,j.id,v_highest+j.seq
            FROM JSON_TABLE(p_ids,'$[*]' COLUMNS(seq FOR ORDINALITY,id INT PATH '$')) j;
        ELSEIF p_action='remove' THEN
            DELETE pt FROM playlist_tracks pt
            JOIN JSON_TABLE(p_ids,'$[*]' COLUMNS(id INT PATH '$')) j ON j.id=pt.track_id
            WHERE pt.playlist_id=p_playlist;
        ELSEIF p_action='reorder' THEN
            SET v_from=JSON_EXTRACT(p_ids,'$[0]');
            SET v_to=JSON_EXTRACT(p_ids,'$[1]');
            SET v_source=JSON_EXTRACT(p_previous,'$[0]');
            SET v_target=JSON_EXTRACT(p_previous,'$[1]');
            SELECT COUNT(*) INTO v_count FROM playlist_tracks pt
            JOIN tracks t ON t.track_id=pt.track_id AND t.track_status='approved'
            WHERE pt.playlist_id=p_playlist AND (
                (pt.track_id=v_from AND pt.position=v_source) OR
                (pt.track_id=v_to AND pt.position=v_target)
            ) FOR UPDATE;
            IF v_count<>2 THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='批量排序状态已变化';
            END IF;

            -- 仅移动区间内的公开曲目，保留未公开曲目的位置。
            WITH visible AS (
                SELECT pt.track_id,pt.position FROM playlist_tracks pt
                JOIN tracks t ON t.track_id=pt.track_id AND t.track_status='approved'
                WHERE pt.playlist_id=p_playlist
                AND pt.position BETWEEN LEAST(v_source,v_target) AND GREATEST(v_source,v_target)
            ), ranked AS (
                SELECT track_id,position,
                    ROW_NUMBER() OVER (ORDER BY position) AS slot,
                    ROW_NUMBER() OVER (ORDER BY CASE WHEN track_id=v_from
                        THEN 2*CAST(v_target AS SIGNED)+SIGN(v_target-v_source)
                        ELSE 2*CAST(position AS SIGNED) END) AS target_slot
                FROM visible
            )
            SELECT JSON_ARRAYAGG(JSON_OBJECT('id',r.track_id,'position',s.position,'slot',r.target_slot))
            INTO v_mapping FROM ranked r JOIN ranked s ON r.target_slot=s.slot;
            IF v_highest + JSON_LENGTH(v_mapping)>2147483647 THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='歌单位置超过INT上限';
            END IF;
            UPDATE playlist_tracks pt
            JOIN JSON_TABLE(v_mapping,'$[*]' COLUMNS(id INT PATH '$.id',slot INT PATH '$.slot')) j
                ON j.id=pt.track_id
            SET pt.position=v_highest+j.slot WHERE pt.playlist_id=p_playlist;
            UPDATE playlist_tracks pt
            JOIN JSON_TABLE(v_mapping,'$[*]' COLUMNS(id INT PATH '$.id',pos INT PATH '$.position')) j
                ON j.id=pt.track_id
            SET pt.position=j.pos WHERE pt.playlist_id=p_playlist;
        END IF;
        COMMIT;
    END;
END$$
DELIMITER ;
