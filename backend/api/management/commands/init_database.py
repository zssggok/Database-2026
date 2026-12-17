import re
from pathlib import Path

import pymysql
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from common.sql_scripts import split_install_script


class Command(BaseCommand):
    help = "首次创建不存在的开发库，并安装仓库 SQL；拒绝覆盖任何已有数据库。"

    def handle(self, *args, **options):
        database = settings.MYSQL_CONNECTION["database"]
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", database):
            raise CommandError("初始化数据库名仅支持字母开头的字母、数字和下划线，最多64字符。")

        sql_dir = Path(settings.BASE_DIR).parent / "sql"
        paths = [sql_dir / "schema.sql"] + [
            sql_dir / "backend" / filename
            for filename in (
                "01_triggers.sql",
                "02_users.sql",
                "03_tracks.sql",
                "04_playlists.sql",
                "05_comments.sql",
                "06_catalog.sql",
                "07_statistics.sql",
                "08_indexes.sql",
                "09_api_extensions.sql",
                "10_playlist_batch.sql",
            )
        ]
        try:
            scripts = [
                (path.name, list(split_install_script(path.read_text(encoding="utf-8"))))
                for path in paths
            ]
        except (OSError, ValueError):
            raise CommandError("无法读取或解析 SQL 安装脚本；尚未修改数据库。") from None

        connection_options = dict(settings.MYSQL_CONNECTION)
        connection_options.pop("database")
        created = False
        current_file = "创建数据库"
        try:
            with pymysql.connect(**connection_options) as connection, connection.cursor() as cursor:
                cursor.execute(
                    "SELECT schema_name FROM information_schema.schemata WHERE schema_name = %s",
                    [database],
                )
                if cursor.fetchone():
                    raise CommandError(
                        "目标数据库已存在，拒绝重新初始化；请使用 check_database 检查。"
                    )
                # 标识符不能参数绑定，已在上方限制为安全的 ASCII 标识符。
                cursor.execute(
                    f"CREATE DATABASE `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
                )
                created = True
                connection.select_db(database)
                cursor.execute("SET SESSION default_storage_engine = InnoDB")
                for current_file, statements in scripts:
                    for statement in statements:
                        # 各文件的 USE shiyin 由已验证的 DB_NAME 及 select_db 统一处理。
                        if statement.upper() == "USE SHIYIN":
                            continue
                        cursor.execute(statement)
                        while cursor.nextset():
                            pass
                    self.stdout.write(f"已安装：{current_file}")
        except pymysql.MySQLError as exc:
            partial = (
                "数据库可能已部分安装，请检查现有对象；不会自动删除或重装。"
                if created
                else "尚未创建数据库。"
            )
            raise CommandError(
                f"安装失败：{current_file}；MySQL错误码 {exc.args[0]}。{partial}"
            ) from None

        self.stdout.write(
            self.style.SUCCESS(
                "开发库首次安装完成。未插入业务数据；请运行 check_database 核对对象，再验证业务调用。"
            )
        )
