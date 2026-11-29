"""创建本地配置，不覆盖既有文件，不打印密钥或数据库凭据。"""

import os
import secrets
from pathlib import Path


def main():
    backend_dir = Path(__file__).resolve().parent.parent
    template = (backend_dir / ".env.example").read_text(encoding="utf-8")
    contents = template.replace(
        "DJANGO_SECRET_KEY=\n",
        f"DJANGO_SECRET_KEY={secrets.token_urlsafe(48)}\n",
        1,
    )
    try:
        descriptor = os.open(backend_dir / ".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        print("本地 .env 已存在，保留原配置。")
        return
    with os.fdopen(descriptor, "w", encoding="utf-8") as config:
        config.write(contents)
    print("已生成 backend/.env；请在本地填写数据库连接配置。")


if __name__ == "__main__":
    main()
