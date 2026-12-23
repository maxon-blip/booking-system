from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def admin_required(view_func):
    """Пускает только авторизованных пользователей с ролью АДМИНИСТРАТОР."""
    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_admin_role:
            raise PermissionDenied("Доступ разрешён только администратору.")
        return view_func(request, *args, **kwargs)

    return wrapper