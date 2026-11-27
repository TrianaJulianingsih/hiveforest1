"""Data Access: per-role data scopes - which business units and products a role's users see.

Stored in DataPermission (one row per role) and applied app-wide by apps/base/utils/data_scope_filter.py.
"""
from django.contrib.auth.models import Group

from apps.base.choices import PermissionState
from apps.base.utils.console_i18n_utils import ct

UNSET = object()  # no role sets this scope - callers keep their own default

# States the enforcement code honours ("deny specific" isn't offered).
SCOPE_STATES = (PermissionState.NOT_SET, PermissionState.ALLOW_ALL, PermissionState.ALLOW, PermissionState.DENY_ALL)
PRODUCT_FIELDS = ("product_group", "product_subgroup", "product")


def scope_state_choices():
    return [(str(PermissionState.NOT_SET), ct("Not set")), (str(PermissionState.ALLOW_ALL), ct("All")),
            (str(PermissionState.ALLOW), ct("Only selected")), (str(PermissionState.DENY_ALL), ct("None"))]


def _data_permission_model():
    from apps.base.models import DataPermission
    return DataPermission


def user_roles(user):
    """Active roles held directly or through an active work group: what grants access app-wide
    (sidebar, CMSPermission.has_permission, data scopes). Deleted/inactive roles and inactive groups grant nothing."""
    from apps.base.models import Role
    groups = Group.objects.filter(user=user).exclude(profile__status=0)
    return (Role.objects.filter(user=user) | Role.objects.filter(group__in=groups)).filter(deleted=False, status=1)


def _m2m_values(perm_ids, field_name):
    """Selected IDs of one M2M field as a lazy subquery, read from its through table (never data-scoped)."""
    field = _data_permission_model()._meta.get_field(field_name)
    return (field.remote_field.through.objects.filter(**{f"{field.m2m_field_name()}__in": perm_ids})
            .values_list(field.m2m_reverse_name(), flat=True))


def _m2m_ids(perm_ids, field_name):
    return set(_m2m_values(perm_ids, field_name))


def combined_selection(perms, state_field, fields):
    """Union over a user's roles: UNSET if none sets it, None = everything, "None" on any role wins,
    else {field: lazy id subquery}."""
    states = {getattr(p, state_field) for p in perms} - {PermissionState.NOT_SET}
    if not states:
        return UNSET
    if PermissionState.DENY_ALL in states:
        return {f: set() for f in fields}
    if PermissionState.ALLOW_ALL in states:
        return None
    allow_ids = [p.pk for p in perms if getattr(p, state_field) == PermissionState.ALLOW]
    return {f: _m2m_values(allow_ids, f) for f in fields}


def user_data_permissions(user):
    return list(_data_permission_model().objects.filter(role__in=user_roles(user), deleted=False))


def role_business_scope(user):
    """Business IDs from the user's roles, None when unrestricted, or UNSET when no role sets one."""
    if getattr(user, "is_superuser", False):
        return None
    selection = combined_selection(user_data_permissions(user), "business_state", ("business",))
    return selection if selection is UNSET or selection is None else set(selection["business"])


def _permission(role):
    return _data_permission_model().objects.filter(role=role, deleted=False).order_by("pk").first()


def _selected_ids(perm, field):
    return _m2m_ids([perm.pk], field) if perm else set()


def _posted_ids(post, name):
    return {int(v) for v in post.getlist(name) if str(v).isdigit()}


def _business_rows(selected):
    from apps.humancapital.models.business_models import Business
    return [{"id": b.pk, "title": b.code or b.name, "sub": b.name if b.name != b.code else "", "checked": b.pk in selected}
            for b in Business.objects.filter(deleted=False, status=1).order_by("code")]


def _product_tree(groups, subgroups, products):
    """Group > Subgroup > Product rows; a ticked parent ticks everything under it."""
    from apps.sales.models.product_models import Product, ProductGroup, ProductSubgroup
    by_subgroup, loose = {}, []
    for p in Product.objects.filter(deleted=False, status=1).only("pk", "name", "code", "subgroup_id").order_by("name"):
        (by_subgroup.setdefault(p.subgroup_id, []) if p.subgroup_id else loose).append(p)
    by_group = {}
    for s in ProductSubgroup.objects.filter(deleted=False, status=1).only("pk", "name", "code", "group_id").order_by("name"):
        by_group.setdefault(s.group_id, []).append(s)

    def product_rows(items, parent_checked):
        return [{"id": p.pk, "title": p.name, "sub": p.code, "checked": parent_checked or p.pk in products} for p in items]

    tree = []
    for g in ProductGroup.objects.filter(deleted=False, status=1).only("pk", "name", "code").order_by("name"):
        g_checked = g.pk in groups
        subs = []
        for s in by_group.get(g.pk, []):
            s_checked = g_checked or s.pk in subgroups
            subs.append({"id": s.pk, "title": s.name, "sub": s.code, "checked": s_checked,
                         "products": product_rows(by_subgroup.get(s.pk, []), s_checked)})
        tree.append({"id": g.pk, "title": g.name, "sub": g.code, "checked": g_checked, "subgroups": subs})
    return tree, product_rows(loose, False)


def _unlocked_state(state, saved):
    """A scope that was ever set can't go back to "Not set"; such a request keeps the saved state."""
    return saved if state == PermissionState.NOT_SET and saved != PermissionState.NOT_SET else state


def role_scopes(role, post=None):
    """Business and Product scopes with the role's state + selections for the Role form
    (the posted ones after a failed save)."""
    perm = _permission(role) if role is not None else None
    saved_business = perm.business_state if perm else PermissionState.NOT_SET
    saved_product = perm.product_state if perm else PermissionState.NOT_SET
    business_state, product_state = saved_business, saved_product
    if post is not None:
        business_state = _unlocked_state(post.get("scope_business_state", saved_business), saved_business)
        product_state = _unlocked_state(post.get("scope_product_state", saved_product), saved_product)
        business = _posted_ids(post, "scope_business")
        groups, subgroups, products = (_posted_ids(post, f"scope_{f}") for f in PRODUCT_FIELDS)
    else:
        business = _selected_ids(perm, "business")
        groups, subgroups, products = (_selected_ids(perm, f) for f in PRODUCT_FIELDS)
    tree, loose = _product_tree(groups, subgroups, products)
    return [
        {"key": "business", "label": ct("Business"), "state": business_state, "rows": _business_rows(business),
         "locked": saved_business != PermissionState.NOT_SET,
         "hint": ct("Every page: data tied to these business units (CIBG, TMBG, ...).")},
        {"key": "product", "label": ct("Product"), "state": product_state, "tree": tree, "loose": loose,
         "locked": saved_product != PermissionState.NOT_SET,
         "hint": ct("Every page: data tied to these product groups, subgroups and products.")},
    ]


def role_scope_log_data(role):
    """Scope states + selected IDs for the activity log."""
    perm = _permission(role)
    if perm is None:
        return {}
    return {
        "business": {"state": perm.business_state, "ids": sorted(_selected_ids(perm, "business"))},
        "product": {"state": perm.product_state, **{f: sorted(_selected_ids(perm, f)) for f in PRODUCT_FIELDS}},
    }


def role_scope_summary(role):
    """Read-only list of the role's set scopes (Role detail page); "Not set" scopes are left out."""
    from apps.humancapital.models.business_models import Business
    from apps.sales.models.product_models import Product, ProductGroup, ProductSubgroup

    perm = _permission(role)
    if perm is None:
        return []
    state_labels = dict(scope_state_choices())
    summary = []
    if perm.business_state != PermissionState.NOT_SET:
        items = []
        if perm.business_state == PermissionState.ALLOW:
            items = [{"text": b.code or b.name, "kind": ""}
                     for b in Business._base_manager.filter(pk__in=_m2m_values([perm.pk], "business")).order_by("code")]
        summary.append({"key": "business", "label": ct("Business"), "state": perm.business_state,
                        "state_label": state_labels.get(perm.business_state), "items": items})
    if perm.product_state != PermissionState.NOT_SET:
        items = []
        if perm.product_state == PermissionState.ALLOW:
            for field, model, kind in zip(PRODUCT_FIELDS, (ProductGroup, ProductSubgroup, Product),
                                          (ct("Group"), ct("Subgroup"), ct("Product"))):
                items += [{"text": o.name, "kind": kind}
                          for o in model._base_manager.filter(pk__in=_m2m_values([perm.pk], field)).order_by("name")]
        summary.append({"key": "product", "label": ct("Product"), "state": perm.product_state,
                        "state_label": state_labels.get(perm.product_state), "items": items})
    return summary


def save_role_scopes(role, post):
    """Save the posted scopes. Selections are limited to rows the editor can see, and a ticked parent
    replaces its ticked children so products added to it later are covered too."""
    from apps.humancapital.models.business_models import Business
    from apps.sales.models.product_models import Product, ProductGroup, ProductSubgroup

    valid_states = {str(s) for s in SCOPE_STATES}
    business_state = post.get("scope_business_state")
    product_state = post.get("scope_product_state")
    business_state = business_state if business_state in valid_states else None
    product_state = product_state if product_state in valid_states else None
    if business_state is None and product_state is None:
        return
    perm = _permission(role)
    if perm is None:
        if {business_state, product_state} <= {None, PermissionState.NOT_SET}:
            return
        perm = _data_permission_model().objects.create(role=role, name=f"{role.name} Data Access")
    if business_state is not None:
        business_state = _unlocked_state(business_state, perm.business_state)
    if product_state is not None:
        product_state = _unlocked_state(product_state, perm.product_state)

    if business_state is not None:
        ids = []
        if business_state == PermissionState.ALLOW:
            ids = list(Business.objects.filter(pk__in=_posted_ids(post, "scope_business")).values_list("pk", flat=True))
        perm.business_state = business_state
        perm.business.set(ids)

    if product_state is not None:
        groups, subgroups, products = [], [], []
        if product_state == PermissionState.ALLOW:
            groups = list(ProductGroup.objects.filter(pk__in=_posted_ids(post, "scope_product_group"))
                          .values_list("pk", flat=True))
            subgroups = list(ProductSubgroup.objects.filter(pk__in=_posted_ids(post, "scope_product_subgroup"))
                             .exclude(group__in=groups).values_list("pk", flat=True))
            products = list(Product.objects.filter(pk__in=_posted_ids(post, "scope_product"))
                            .exclude(subgroup__in=subgroups).exclude(subgroup__group__in=groups)
                            .values_list("pk", flat=True))
        perm.product_state = product_state
        perm.product_group.set(groups)
        perm.product_subgroup.set(subgroups)
        perm.product.set(products)
    perm.save()
