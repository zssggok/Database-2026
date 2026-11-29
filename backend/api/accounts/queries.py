from common.db import call_procedure, query_one

USER_COLUMNS = """
    user_id AS id, user_name AS username, user_email AS email,
    user_nickname AS nickname, user_bio AS bio, user_role AS role,
    user_created_time AS created_at, user_updated_time AS updated_at
"""


def find_user(user_id):
    return query_one(f"SELECT {USER_COLUMNS} FROM users WHERE user_id = %s", [user_id])


def find_login_user(username):
    results = call_procedure("sp_get_login_user", [username])
    if len(results) != 1 or len(results[0]) > 1:
        raise RuntimeError("登录查询返回结构与契约不一致。")
    return results[0][0] if results[0] else None


def create_user(username, email, password_hash, nickname):
    results = call_procedure("sp_register_user", [username, email, password_hash, nickname])
    if len(results) != 1 or len(results[0]) != 1:
        raise RuntimeError("注册过程返回结构与契约不一致。")
    return results[0][0]["user_id"]


def username_exists(username):
    return query_one("SELECT user_id FROM users WHERE user_name = %s", [username]) is not None


def email_exists(email):
    return query_one("SELECT user_id FROM users WHERE user_email = %s", [email]) is not None
