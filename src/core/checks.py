from django.apps import apps
from django.core.checks import Error, register

from .records import CREATE


@register()
def check_create_specs(app_configs, **kwargs):
    errors = []
    for key, cfg in CREATE.items():
        if "form" in cfg:
            continue
        try:
            model = apps.get_model(cfg["model"])
        except LookupError:
            errors.append(Error("CREATE ссылается на несуществующую модель",
                                id="core.E001", obj="%s" % key))
            continue
        declared = set(cfg["fields"])
        for name in declared:
            try:
                model._meta.get_field(name)
            except Exception:
                errors.append(Error("нет поля %s в %s" % (name, cfg["model"]),
                                    id="core.E002", obj=key))
        for field in model._meta.get_fields():
            if not getattr(field, "concrete", False) or field.auto_created and not field.column:
                continue
            if field.primary_key or field.name in declared:
                continue
            if getattr(field, "blank", False) or getattr(field, "null", False) \
                    or field.has_default() or getattr(field, "editable", True) is False:
                continue
            errors.append(Error(
                "форма «%s» не покрывает обязательное поле %s.%s - сохранение даст IntegrityError"
                % (key, cfg["model"], field.name),
                hint="добавьте поле в CREATE[%s]['fields'] или сделайте его необязательным" % key,
                id="core.E003"))
    return errors
