from django.core.management.commands.runserver import Command as DjangoRunserver


class Command(DjangoRunserver):
    def check_migrations(self):
        """不运行 Django 的 ORM 迁移检查；数据库通过 check_database 单独检查。"""
