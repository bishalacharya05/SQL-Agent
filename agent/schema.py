from django.apps import apps


def get_schema():
    schema = {}
    for model in apps.get_models():
        fields = []
        for field in model._meta.get_fields():
            if getattr(field, "many_to_many", False):
                continue
            fields.append(
                {
                    "name": field.name,
                    "type": field.get_internal_type(),
                }
            )
        schema[model.__name__] = fields
    return schema

