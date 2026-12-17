from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from pymysql import MySQLError

from common.db import database_connection
from common.sql_scripts import split_install_script


class Command(BaseCommand):
    help = "向已有数据库安装 API 扩展过程；已有同名对象时拒绝覆盖。"

    def add_arguments(self, parser):
        parser.add_argument(
            "--playlist-batch", action="store_true", help="只安装歌单批量操作过程。"
        )

    def handle(self, *args, **options):
        if options["playlist_batch"]:
            filename, procedures = "10_playlist_batch.sql", ["sp_change_playlist_tracks"]
        else:
            filename = "09_api_extensions.sql"
            procedures = ["sp_upload_track_full", "sp_add_comment_returning"]
        path = Path(settings.BASE_DIR).parent / "sql/backend" / filename
        statements = list(split_install_script(path.read_text(encoding="utf-8")))
        placeholders = ",".join(["%s"] * len(procedures))
        try:
            with database_connection() as connection, connection.cursor() as cursor:
                cursor.execute(
                    "SELECT routine_name FROM information_schema.routines WHERE routine_schema=DATABASE() "
                    f"AND routine_name IN ({placeholders})",
                    procedures,
                )
                if cursor.fetchall():
                    raise CommandError(f"{filename} 的过程已存在，拒绝覆盖。")
                for statement in statements:
                    if statement.upper() != "USE SHIYIN":
                        cursor.execute(statement)
                        while cursor.nextset():
                            pass
        except MySQLError as error:
            raise CommandError(
                f"{filename} 安装失败，MySQL错误码 {error.args[0]}；请检查部分安装状态。"
            ) from None
        self.stdout.write(self.style.SUCCESS(f"已安装 {filename} 的 {len(procedures)} 个新过程。"))
