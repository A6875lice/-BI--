from django.contrib import admin

from .models import UserProfile


@admin.register(UserProfile)


class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "get_username", "client", "teacher", "listener", "is_active")
    list_filter = ("client", "teacher", "listener")
    search_fields = ("user__username", "user__email", "user__first_name")

    @admin.display(description="Учётная запись", ordering="user__username")
    def get_username(self, obj):
        return obj.user.get_full_name() or obj.user.username

    @admin.display(description="Активен", boolean=True)
    def is_active(self, obj):
        return obj.user.is_active
