from django.views.decorators.http import require_GET

from common.responses import api_response


@require_GET
def health(request):
    """仅验证服务可响应；数据库连通性使用本地管理命令检查。"""
    return api_response(request, data={"status": "ok"})
