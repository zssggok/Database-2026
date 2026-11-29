from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from pymysql import MySQLError

from common.db import database_connection
from common.sql_scripts import split_install_script


class Command(BaseCommand):
    help = "向已有开发库首次安装09新增过程；已有任一同名对象时拒绝覆盖。"

    def handle(self, *args, **options):
        path = Path(settings.BASE_DIR).parent / "sql/backend/09_api_extensions.sql"
        statements = list(split_install_script(path.read_text(encoding="utf-8")))
        try:
            with database_connection() as connection, connection.cursor() as cursor:
                cursor.execute(
                    "SELECT routine_name FROM information_schema.routines WHERE routine_schema=DATABASE() "
                    "AND routine_name IN (%s,%s)",
                    ["sp_upload_track_full", "sp_add_comment_returning"],
                )
                if cursor.fetchall():
                    raise CommandError("09的过程已存在，拒绝覆盖；请检查安装状态或准备独立迁移。")
                for statement in statements:
                    if statement.upper() != "USE SHIYIN":
                        cursor.execute(statement)
                        while cursor.nextset():
                            pass
        except MySQLError as error:
            raise CommandError(
                f"09安装失败，MySQL错误码 {error.args[0]}；请检查部分安装状态，不会自动删除。"
            ) from None
        self.stdout.write(self.style.SUCCESS("已安装09的2个新过程，原有过程与业务数据未覆盖。"))
