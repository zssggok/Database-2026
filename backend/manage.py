#!/usr/bin/env python
"""拾音后端命令入口；业务数据库由 sql/ 中的原生 SQL 管理。"""

import os
import sys


def main():
    if len(sys.argv) > 1 and sys.argv[1] in {
        "migrate",
        "makemigrations",
        "flush",
        "createcachetable",
    }:
        raise SystemExit("本项目不使用 ORM 或 Django 建表命令；数据库结构由 sql/ 管理。")
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
