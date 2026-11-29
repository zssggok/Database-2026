from django.core.management.base import BaseCommand, CommandError
from pymysql import MySQLError

from common.database_inventory import missing_objects
from common.db import database_connection


class Command(BaseCommand):
    help = "使用只读原生 SQL 检查 MySQL 连接和数据库对象数量，不修改数据库。"

    def add_arguments(self, parser):
        parser.add_argument(
            "--strict",
            action="store_true",
            help="同时检查触发器名称；需使用具有相应元数据查看权限的管理连接。",
        )

    def handle(self, *args, **options):
        try:
            with database_connection() as connection, connection.cursor() as cursor:
                cursor.execute(
                    "SELECT VERSION(), DATABASE(), @@session.autocommit, "
                    "@@character_set_database, @@collation_database, @@session.time_zone"
                )
                version, database, autocommit, charset, collation, time_zone = cursor.fetchone()
                cursor.execute(
                    "SELECT COUNT(*) FROM information_schema.tables "
                    "WHERE table_schema = %s AND table_type = 'BASE TABLE'",
                    [database],
                )
                tables = cursor.fetchone()[0]
                cursor.execute(
                    "SELECT COUNT(*) FROM information_schema.routines "
                    "WHERE routine_schema = %s AND routine_type = 'PROCEDURE'",
                    [database],
                )
                procedures = cursor.fetchone()[0]
                cursor.execute(
                    "SELECT COUNT(*) FROM information_schema.triggers WHERE trigger_schema = %s",
                    [database],
                )
                triggers = cursor.fetchone()[0]
                missing = missing_objects(cursor, database, strict=options["strict"])
        except MySQLError as exc:
            number = exc.args[0] if exc.args and type(exc.args[0]) is int else None
            reasons = {
                1044: "账号无权访问配置的数据库",
                1045: "账号认证失败，请核对 DB_USER、DB_PASSWORD 及账号来源限制",
                1049: "配置的数据库不存在；首次安装请使用管理账号运行 init_database",
                2003: "无法连接 MySQL，请核对服务、主机、端口和网络",
                2005: "无法解析数据库主机",
                2013: "MySQL 连接中断或超时",
            }
            reason = reasons.get(number, "请核对本地配置、服务状态和账号权限")
            raise CommandError(
                f"MySQL 检查失败（错误码 {number if number is not None else '未知'}）：{reason}。"
                "未输出密码或驱动原始异常。"
            ) from None

        self.stdout.write(self.style.SUCCESS("MySQL 连接成功（本次只执行只读 SQL）。"))
        self.stdout.write(f"版本：{version}；数据库：{database}")
        self.stdout.write(f"自动提交：{autocommit}；字符集：{charset}；排序规则：{collation}")
        self.stdout.write(f"会话时区：{time_zone}（应用连接统一使用 UTC）。")
        self.stdout.write(
            f"当前账号可见对象：{tables} 张表、{procedures} 个过程、{triggers} 个触发器。"
        )
        self.stdout.write("对象数量受账号权限影响；不能据此断言对象定义或业务已验证通过。")
        if triggers == 0:
            self.stdout.write("低权限应用账号可能无法查看触发器；实际安装情况请由管理账号核对。")
        if not version.startswith(("8.0.", "8.4.")) or "mariadb" in version.lower():
            self.stdout.write(
                self.style.WARNING("当前服务端不在 MySQL 8.0/8.4 范围，请核对兼容性。")
            )
        if charset != "utf8mb4" or not autocommit:
            self.stdout.write(self.style.WARNING("请核对 utf8mb4 字符集及自动提交设置。"))

        if missing:
            detail = "; ".join(f"{kind}: {', '.join(names)}" for kind, names in missing.items())
            raise CommandError(
                "连接正常，但业务对象缺失或当前账号不可见："
                + detail
                + "。请用管理连接核对并安装缺失脚本，不要重新导入 schema.sql。"
            )
        self.stdout.write(
            self.style.SUCCESS(
                "必要表和存储过程名称检查通过。"
                + (
                    "触发器名称检查通过。"
                    if options["strict"]
                    else "触发器完整性请使用管理连接加 --strict 检查。"
                )
            )
        )
