"""解析本仓库以行尾分隔符组织的 SQL 安装脚本，不作为通用 SQL 解析器。"""


def split_install_script(text):
    delimiter = ";"
    pending = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        if stripped.upper().startswith("DELIMITER "):
            if pending:
                raise ValueError("SQL 语句尚未结束，不能切换 DELIMITER。")
            delimiter = stripped.split(maxsplit=1)[1]
            continue
        pending.append(line)
        if stripped.endswith(delimiter):
            statement = "\n".join(pending).rstrip()[: -len(delimiter)].strip()
            if statement:
                yield statement
            pending = []
    if pending:
        raise ValueError("SQL 脚本末尾存在未终止的语句。")
