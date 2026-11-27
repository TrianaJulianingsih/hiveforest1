from django.db import models, transaction
from django.db.models.deletion import ProtectedError
from apps.base.mixins import SystemLogModelMixin


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: RegulatorySoftDeleteMixin                           ║
# ║  Type: Model mixin                                         ║
# ║  Purpose: Soft delete that follows on_delete rules         ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\mixins.py                           ║
# ║  Created: Oct/01-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
class RegulatorySoftDeleteMixin:
    # GenericAbstract.delete() only flags this row. Django's on_delete rules are
    # applied here over active rows: PROTECT refuses, CASCADE flags the children.
    def _active_relations(self):
        relations = []
        for rel in self._meta.related_objects:
            if rel.many_to_many or not hasattr(rel.related_model, "deleted"):
                continue
            rows = rel.related_model._base_manager.filter(**{rel.field.name: self}, deleted=False)
            relations.append((rel, rows))
        return relations

    def delete(self, *args, **kwargs):
        with transaction.atomic():
            relations = self._active_relations()
            for rel, rows in relations:
                if rel.on_delete is models.PROTECT and rows.exists():
                    raise ProtectedError(
                        f"'{self}' is still used by {rows.count()} {rel.related_model._meta.verbose_name_plural}.",
                        set(rows[:10]),
                    )
            for rel, rows in relations:
                if rel.on_delete is models.CASCADE:
                    for child in rows:
                        child.delete()
            super().delete(*args, **kwargs)


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: RegulatoryLogMixin                                  ║
# ║  Type: Model mixin                                         ║
# ║  Purpose: Safe system log + on_delete rules for RA models  ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\mixins.py                           ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/01-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class RegulatoryLogMixin(RegulatorySoftDeleteMixin, SystemLogModelMixin):
    # Upstream reads every field on __init__. Rows loaded with only()/defer(),
    # which Django does itself before a delete, reload each missing field and
    # recurse forever, so fields that are not loaded are skipped here.
    def _get_instance_dict(self):
        if not self.pk:
            return {}
        deferred = self.get_deferred_fields()
        data = {}
        for field in self._meta.fields:
            if field.attname in deferred:
                continue
            if isinstance(field, models.ForeignKey):
                data[field.name] = getattr(self, field.attname)
            else:
                data[field.name] = getattr(self, field.name)
        return data