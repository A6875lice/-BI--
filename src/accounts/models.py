# -*- coding: utf-8 -*-
from django.conf import settings
from django.db import models

class UserProfile(models.Model):

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, verbose_name="Пользователь",
        on_delete=models.CASCADE, related_name="profile",
    )
    client = models.ForeignKey(
        "contracts.CorporateClient", verbose_name="Организация",
        on_delete=models.PROTECT, related_name="user_profiles",
        null=True, blank=True,
    )
    teacher = models.ForeignKey(
        "training.Teacher", verbose_name="Преподаватель",
        on_delete=models.PROTECT, related_name="user_profiles",
        null=True, blank=True,
    )
    listener = models.ForeignKey(
        "training.Listener", verbose_name="Карточка слушателя",
        on_delete=models.PROTECT, related_name="user_profiles",
        null=True, blank=True,
    )

    class Meta:
        db_table = "user_profiles"
        ordering = ["user__username"]
        verbose_name = "Профиль пользователя"
        verbose_name_plural = "Профили пользователей"

    def __str__(self):
        return "%s — %s" % (self.user.username, self.client.name if self.client else "без организации")

def client_of(user):
    profile = UserProfile.objects.filter(user_id=getattr(user, "id", None)).first()
    return profile.client if profile else None

def teacher_of(user):
    profile = UserProfile.objects.filter(user_id=getattr(user, "id", None)).first()
    return profile.teacher if profile else None

def listener_of(user):
    profile = UserProfile.objects.filter(user_id=getattr(user, "id", None)).first()
    return profile.listener if profile else None
