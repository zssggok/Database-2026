from getpass import getpass

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from pymysql import MySQLError

from common.db import database_connection
from common.errors import ApiError
from common.validation import email_field, text_field, username_field


class Command(BaseCommand):
    help = "以管理数据库账号创建首位产品管理员；密码交互输入，不提供公开 HTTP 入口。"

    def add_arguments(self, parser):
        parser.add_argument("--username", required=True)
        parser.add_argument("--email", required=True)

    def handle(self, *args, **options):
        try:
            username = username_field({"username": options["username"]})
            email = email_field({"email": options["email"]})
            password = text_field(
                {"password": getpass("管理员密码：")},
                "password",
                minimum=8,
                maximum=128,
                strip=False,
            )
            if getpass("再次输入密码：") != password:
                raise CommandError("两次密码不一致，未创建账号。")
        except ApiError as error:
            raise CommandError(
                "输入不合法：" + "; ".join(item["message"] for item in error.errors)
            ) from None
        try:
            with database_connection() as connection, connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO users(user_name,user_email,user_password_hash,user_role) VALUES(%s,%s,%s,'admin')",
                    [username, email, make_password(password)],
                )
        except MySQLError as error:
            raise CommandError(
                f"创建失败，MySQL错误码 {error.args[0]}；请使用管理连接并核对唯一性。"
            ) from None
        self.stdout.write(self.style.SUCCESS("产品管理员已创建，请通过普通登录接口登录。"))
