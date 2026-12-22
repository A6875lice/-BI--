# -*- coding: utf-8 -*-
"""Профиль пользователя: привязка учётной записи к организации-заказчику.

В схеме данных (п. 2.5.3, `data/schema.sql`) связь задана полем `users.client_id`.
В Django учётные записи взяты из штатной `auth.User`, поэтому связь вынесена в
отдельную модель с OneToOne: она не меняет штатную таблицу пользователей и
заполняется администратором ресурса на странице «Пользователи и роли».
"""
from django.conf import settings
from django.db import models


class UserProfile(models.Model):
    """Привязка учётной записи к организации, преподавателю или карточке слушателя.

    Нужна, чтобы отличать данные «своей» организации (п. 2.5.4), «свои» потоки
    преподавателя и «свои» зачисления слушателя от всех остальных: в схеме данных
    роль владельца задана полями `users.client_id` и связями с `teachers` и
    `listeners`.
    """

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
    """Организация пользователя; None, если профиль не заполнен или роль не заказчика."""
    profile = UserProfile.objects.filter(user_id=getattr(user, "id", None)).first()
    return profile.client if profile else None


def teacher_of(user):
    """Карточка преподавателя, закреплённая за учётной записью; None, если не заполнена."""
    profile = UserProfile.objects.filter(user_id=getattr(user, "id", None)).first()
    return profile.teacher if profile else None


def listener_of(user):
    """Карточка слушателя, закреплённая за учётной записью; None, если не заполнена."""
    profile = UserProfile.objects.filter(user_id=getattr(user, "id", None)).first()
    return profile.listener if profile else None
