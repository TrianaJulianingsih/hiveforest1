"""Shared helpers for humancapital list/datatable views."""


def name_filter_options(model, *, order_by='name', include_blank=True):
    """
    Build dropdown filter options for datatable columns.

    Returns a safe default when the database is unavailable or migrations
    have not been applied yet (avoids crashing URL import / runserver checks).
    """
    options = [{'value': '', 'label': 'All'}]
    try:
        qs = model.objects.all()
        if hasattr(model, 'status'):
            qs = qs.filter(status=1)
        if hasattr(model, 'deleted'):
            qs = qs.filter(deleted=False)
        if order_by:
            qs = qs.order_by(*order_by) if isinstance(order_by, (list, tuple)) else qs.order_by(order_by)
        options += [{'value': o.name, 'label': o.name} for o in qs.only('name')]
    except Exception:
        pass
    if include_blank:
        options.append({'value': '__blank__', 'label': 'Not Set'})
    return options


def name_choice_list(model, *, order_by='name'):
    """Plain name list for batch-update dropdowns."""
    try:
        qs = model.objects.all()
        if hasattr(model, 'status'):
            qs = qs.filter(status=1)
        if hasattr(model, 'deleted'):
            qs = qs.filter(deleted=False)
        if order_by:
            qs = qs.order_by(*order_by) if isinstance(order_by, (list, tuple)) else qs.order_by(order_by)
        return [o.name for o in qs.only('name')]
    except Exception:
        return []
