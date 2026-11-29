"""用当前 .env 的管理账号创建本机应用账号，并保留本地管理配置。"""

import os
import re
import secrets
from pathlib import Path

import pymysql
from dotenv import dotenv_values, set_key


def main():
    backend_dir = Path(__file__).resolve().parent.parent
    env_file = backend_dir / ".env"
    admin_file = backend_dir / ".env.admin"
    candidate_file = backend_dir / ".env.app"
    config = dotenv_values(env_file)
    keys = ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD")
    if any(key in os.environ for key in keys):
        raise SystemExit("请先取消外部 DB_* 环境变量；此脚本只操作本地 .env 配置。")
    database = config.get("DB_NAME", "")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", database):
        raise SystemExit("数据库名称格式不合法。")
    if config.get("DB_HOST") not in {"localhost", "127.0.0.1"}:
        raise SystemExit("此脚本仅配置本机 MySQL，不修改远程账号。")
    if admin_file.exists() or candidate_file.exists():
        raise SystemExit(".env.admin 或 .env.app 已存在，拒绝覆盖配置或重复创建账号。")

    options = {
        "host": config["DB_HOST"],
        "port": int(config.get("DB_PORT", "3306")),
        "database": database,
        "user": config["DB_USER"],
        "password": config.get("DB_PASSWORD", ""),
        "charset": "utf8mb4",
        "autocommit": True,
        "connect_timeout": 5,
        "read_timeout": 10,
        "init_command": "SET time_zone = '+00:00'",
    }
    app_user, app_host = "shiyin_app", "127.0.0.1"
    app_password = "Aa1!" + secrets.token_urlsafe(36)
    try:
        with pymysql.connect(**options) as admin, admin.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM mysql.user WHERE User = %s", [app_user])
            if cursor.fetchone()[0]:
                raise SystemExit("shiyin_app 已存在，拒绝修改或重置既有账号。")
            # 先保留管理配置和候选凭据，数据库步骤失败时也不会丢失新账号密码。
            original_config = env_file.read_text(encoding="utf-8")
            for target in (admin_file, candidate_file):
                descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(descriptor, "w", encoding="utf-8") as local_config:
                    local_config.write(original_config)
            set_key(candidate_file, "DB_HOST", "127.0.0.1")
            set_key(candidate_file, "DB_USER", app_user)
            set_key(candidate_file, "DB_PASSWORD", app_password)
            cursor.execute("CREATE USER %s@%s IDENTIFIED BY %s", [app_user, app_host, app_password])
            cursor.execute(
                f"GRANT SELECT, EXECUTE ON `{database}`.* TO %s@%s", [app_user, app_host]
            )
        app_options = {**options, "host": "127.0.0.1", "user": app_user, "password": app_password}
        with pymysql.connect(**app_options) as application, application.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM users")
            cursor.fetchone()
            cursor.execute("CALL sp_list_hot_playlists()")
            cursor.fetchall()
            while cursor.nextset():
                cursor.fetchall()
    except pymysql.MySQLError as exc:
        raise SystemExit(
            f"应用账号配置失败，MySQL错误码 {exc.args[0]}；可能已创建账号，请先检查，不会自动重置。"
        ) from None

    os.replace(candidate_file, env_file)
    env_file.chmod(0o600)
    print("应用账号已验证，backend/.env 已切换为 shiyin_app；管理配置保留在 .env.admin。")
    print("应用账号仅有项目库 SELECT、EXECUTE 权限；密码未输出，两个配置文件均不得提交。")


if __name__ == "__main__":
    main()
