"""Data Access enforcement: during a logged-in, non-superuser request, every query on Business,
Product Group/Subgroup/Product, on tables pointing at them, and on tables one link further
(e.g. SellingOut -> DistributorItem -> Product) only returns rows inside the user's role data scopes.

- Installed once by BaseConfig.ready(), which wraps those models' managers (no model edits needed).
- The current user comes from django_currentuser's ThreadLocalUserMiddleware.
- Rows whose link is empty stay visible (they belong to no business/product).
- Parents of an allowed product (its subgroup and group) stay visible, so pickers and filters work.
- Superusers, users whose roles set no scope, logged-out code and background jobs are not filtered.
- Model saves, deletes and FK lookups use Django's base manager, so they are never affected.
"""
from contextlib import contextmanager

from django.db.models import Q
from django_currentuser.middleware import _set_current_user, get_current_authenticated_user

from apps.base.utils.data_scope_utils import PRODUCT_FIELDS, UNSET, combined_selection, user_data_permissions

TARGETS = {
    "humancapital.business": "business_ids",
    "sales.productgroup": "group_ids",
    "sales.productsubgroup": "subgroup_ids",
    "sales.product": "product_ids",
}
SKIP_APPS = {"admin", "auth", "contenttypes", "sessions", "base", "cms"}
_CACHE_ATTR = "_hf_data_scope"
_UNRESOLVED = object()
_RESOLVING = object()
_RULES = {}  # model -> [(fk name, target label | scoped model)]


class DataScope:
    """Allowed IDs per target; None = not limited."""

    def __init__(self, business_ids=None, group_ids=None, subgroup_ids=None, product_ids=None):
        self.business_ids, self.group_ids = business_ids, group_ids
        self.subgroup_ids, self.product_ids = subgroup_ids, product_ids

    def ids(self, label):
        return getattr(self, TARGETS[label])


def resolve_scope(user):
    """The user's DataScope, or None when nothing is limited."""
    from apps.sales.models.product_models import Product, ProductGroup, ProductSubgroup

    perms = user_data_permissions(user)
    business = combined_selection(perms, "business_state", ("business",))
    product = combined_selection(perms, "product_state", PRODUCT_FIELDS)
    business_ids = None if business is UNSET or business is None else set(business["business"])
    product_sel = None if product is UNSET or product is None else product
    if business_ids is None and product_sel is None:
        return None

    products = Product._base_manager.all()
    subgroups = ProductSubgroup._base_manager.all()
    groups = ProductGroup._base_manager.all()
    if business_ids is not None:
        in_business = Q(business__in=business_ids) | Q(business__isnull=True)
        products, subgroups, groups = products.filter(in_business), subgroups.filter(in_business), groups.filter(in_business)
    if product_sel is not None:
        g, s, p = (product_sel[f] for f in PRODUCT_FIELDS)
        products = products.filter(Q(pk__in=p) | Q(subgroup__in=s) | Q(subgroup__group__in=g))
        product_ids = set(products.values_list("pk", flat=True))
        parent_subgroups = Product._base_manager.filter(pk__in=product_ids).values("subgroup")
        subgroups = subgroups.filter(Q(pk__in=s) | Q(group__in=g) | Q(pk__in=parent_subgroups))
        subgroup_ids = set(subgroups.values_list("pk", flat=True))
        parent_groups = ProductSubgroup._base_manager.filter(pk__in=subgroup_ids).values("group")
        groups = groups.filter(Q(pk__in=g) | Q(pk__in=parent_groups))
    else:
        product_ids = set(products.values_list("pk", flat=True))
        subgroup_ids = set(subgroups.values_list("pk", flat=True))
    return DataScope(business_ids, set(groups.values_list("pk", flat=True)), subgroup_ids, product_ids)


def current_scope():
    """Scope of the request's user, resolved once per request (cached on request.user)."""
    user = get_current_authenticated_user()
    if user is None or not getattr(user, "is_authenticated", False) or user.is_superuser:
        return None
    scope = getattr(user, _CACHE_ATTR, _UNRESOLVED)
    if scope is _RESOLVING:
        return None
    if scope is _UNRESOLVED:
        setattr(user, _CACHE_ATTR, _RESOLVING)
        try:
            scope = resolve_scope(user)
        finally:
            setattr(user, _CACHE_ATTR, _UNRESOLVED)
        setattr(user, _CACHE_ATTR, scope)
    return scope


def scope_q(model, scope):
    """Filter limiting `model` to the scope, or None when it isn't limited."""
    label = model._meta.label_lower
    if label in TARGETS:
        ids = scope.ids(label)
        return None if ids is None else Q(pk__in=ids)
    q = None
    for field, target in _RULES.get(model, ()):
        if isinstance(target, str):
            ids = scope.ids(target)
            if ids is None:
                continue
            part = Q(**{f"{field}__in": ids})
        else:
            target_q = scope_q(target, scope)
            if target_q is None:
                continue
            part = Q(**{f"{field}__in": target._base_manager.filter(target_q).values("pk")})
        part |= Q(**{f"{field}__isnull": True})
        q = part if q is None else q & part
    return q


class DataScopedManagerMixin:
    def get_queryset(self):
        qs = super().get_queryset()
        scope = current_scope()
        q = scope_q(self.model, scope) if scope is not None else None
        return qs if q is None else qs.filter(q)


def _scoped_fks(model, targets):
    return [(f.name, f.related_model) for f in model._meta.concrete_fields
            if f.many_to_one and f.related_model is not None and f.related_model._meta.label_lower in targets]


def _wrap_managers(model):
    for manager in model._meta.managers:
        cls = type(manager)
        if getattr(cls, "_data_scoped", False):
            continue
        # Same name/module as the original so migrations and deconstruct() see no change.
        manager.__class__ = type(cls.__name__, (DataScopedManagerMixin, cls),
                                 {"_data_scoped": True, "__module__": cls.__module__, "__qualname__": cls.__qualname__})


def install():
    from django.apps import apps

    def candidates():
        for model in apps.get_models():
            meta = model._meta
            if meta.app_label not in SKIP_APPS and not meta.auto_created and meta.label_lower not in TARGETS:
                yield model

    direct = {}
    for model in candidates():
        fks = _scoped_fks(model, TARGETS)
        if fks:
            direct[model] = [(name, related._meta.label_lower) for name, related in fks]
    linked = {m._meta.label_lower: m for m in direct}
    for model in candidates():
        if model not in direct:
            fks = _scoped_fks(model, linked)
            if fks:
                _RULES[model] = fks
    _RULES.update(direct)
    for model in [*_RULES, *(apps.get_model(label) for label in TARGETS)]:
        _wrap_managers(model)


@contextmanager
def acting_as(user):
    """Run code (shell jobs, tests) with `user`'s data scope applied, like a request of theirs."""
    if user is not None and hasattr(user, _CACHE_ATTR):
        delattr(user, _CACHE_ATTR)
    _set_current_user(user)
    try:
        yield
    finally:
        _set_current_user(None)
