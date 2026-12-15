"""Контекст, доступный во всех шаблонах: роль пользователя и ссылка его кабинета."""
from .registry import CABINET_ENTRY, ROLE_TITLES, pages_of_role, user_role


def user_context(request):
    role = user_role(request.user)
    return {
        "user_role": role,
        "user_role_title": ROLE_TITLES.get(role, ""),
        "cabinet_url": CABINET_ENTRY.get(role, "/"),
        "cabinet_pages": pages_of_role(role) if role else [],
    }
