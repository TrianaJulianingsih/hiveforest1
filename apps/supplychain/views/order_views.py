from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db import transaction
from django.utils import timezone
from apps.supplychain.models.distributions_models import Distributor, Branch, OrderType
from apps.supplychain.models.distrib_orders_models import OrderHeader, OrderDetail
from apps.supplychain.forms.order_forms import OrderForm, OrderDetailForm, OrderDetailFormSet
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from apps.base.models import SCMPermission
from apps.base.models.utils_models import get_filtered_model, get_permitted_branches
from django.forms import ValidationError, modelformset_factory, inlineformset_factory
from django.db.models import Count, Sum, Q
from django.utils.formats import localize
from django.utils.translation import activate
from apps.base.services.system_log_service import SystemLogService
from apps.base.models.system_log_models import LogAction


@login_required
def order_list(request):
    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="SupplyChain",
        feature="Order List",
        description="User accessed Order List view.",
        status="SUCCESS",
        log_type="SYSTEM",
    )
    user_locale = getattr(getattr(request.user, 'userprofile', None), 'language', 'en')
    activate(user_locale)
    user = request.user
    orders = get_filtered_model(
        user, OrderHeader, SCMPermission,
        'distributor', 'branch',
        distributor_field='distributor',
        branch_field='branch',
        distributor_related_model=Distributor,
        branch_related_model=Branch
    ).filter(deleted=False).select_related(
        'distributor', 'branch', 'ordertype', 'progress'
    ).annotate(
        lines=Count('orderdetail', filter=Q(orderdetail__deleted=False)),
        sum_amount=Sum('orderdetail__amount', filter=Q(orderdetail__deleted=False))
    ).order_by('-orderdate', '-id')

    orders_list = list(orders)
    total_orders = len(orders_list)
    distributor_ids = {o.distributor_id for o in orders_list if o.distributor_id}
    branch_ids = {o.branch_id for o in orders_list if o.branch_id}
    ordertype_ids = {o.ordertype_id for o in orders_list if o.ordertype_id}

    distributor_count = len(distributor_ids)
    branch_count = len(branch_ids)
    active_orders = sum(1 for o in orders_list if getattr(o, 'status', None) in (1, True, '1'))

    # Distinct filters for dropdowns
    filter_distributors = (
        Distributor.objects.filter(id__in=distributor_ids, deleted=False).order_by('name')
        if distributor_ids else Distributor.objects.none()
    )
    filter_branches = (
        Branch.objects.filter(id__in=branch_ids, deleted=False).order_by('name')
        if branch_ids else Branch.objects.none()
    )
    filter_ordertypes = (
        OrderType.objects.filter(id__in=ordertype_ids, deleted=False).order_by('name')
        if ordertype_ids else OrderType.objects.none()
    )

    is_super = getattr(user, "is_superuser", False)
    can_add = is_super or user.has_perm("supplychain.add_orderheader")
    can_edit = is_super or user.has_perm("supplychain.change_orderheader")
    can_delete = is_super or user.has_perm("supplychain.delete_orderheader") or user.has_perm("supplychain.soft_delete")

    context = {
        "orders": orders_list,
        "total_orders": total_orders,
        "distributor_count": distributor_count,
        "branch_count": branch_count,
        "active_orders": active_orders,
        "filter_distributors": filter_distributors,
        "filter_branches": filter_branches,
        "filter_ordertypes": filter_ordertypes,
        "can_add": can_add,
        "can_edit": can_edit,
        "can_delete": can_delete,
    }
    return render(request, "orders/order_list.html", context)


@login_required
def order_add(request):
    if request.method == 'POST':
        order_form = OrderForm(request.POST, user=request.user)
        detail_formset = OrderDetailFormSet(request.POST)
        if order_form.is_valid() and detail_formset.is_valid():
            if not any(form.cleaned_data for form in detail_formset):
                detail_formset._non_form_errors = [ValidationError("At least one order detail is required.")]
            else:
                order_header = order_form.save()
                detail_formset.instance = order_header
                order_details = detail_formset.save(commit=False)
                for detail in order_details:
                    detail.order = order_header
                    qty = detail.qty if detail.qty is not None else 0
                    price = detail.price if detail.price is not None else 0                    
                    detail.amount = qty * price
                    detail.save()
                SystemLogService.log(
                    request=request,
                    action=LogAction.CREATE,
                    module="SupplyChain",
                    feature="Order Add",
                    description=f"User created Order: {order_header.name} ({order_header.orderno}).",
                    obj=order_header,
                    status="SUCCESS",
                    log_type="SYSTEM",
                )
                return redirect('supplychain:order_list')

    else:
        order_form = OrderForm(user=request.user)
        detail_formset = OrderDetailFormSet()

    selected_branch = request.GET.get('branch_id')
    branches = get_permitted_branches(request.user)
    
    context = {
        'order_form': order_form,
        'selected_branch': selected_branch,
        'branches': branches,
        'detail_formset': detail_formset,
    }
    return render(request, 'orders/order_add.html', context)


@login_required
def order_edit(request, pk):
    order = get_object_or_404(OrderHeader, pk=pk, deleted=False)
    OrderDetailEditFormSet = inlineformset_factory(
        OrderHeader,
        OrderDetail,
        form=OrderDetailForm,
        fields=['id', 'orderline', 'itemgroup', 'item', 'qty', 'uom', 'price', 'amount', 'progress', 'status'],
        extra=0,
        can_delete=True
    )

    if request.method == 'POST':
        order_form = OrderForm(request.POST, instance=order, user=request.user)
        detail_formset = OrderDetailEditFormSet(
            request.POST,
            instance=order,
            queryset=OrderDetail.objects.filter(order=order, deleted=False)
        )
        if order_form.is_valid() and detail_formset.is_valid():
            active_forms = [
                form for form in detail_formset
                if form.cleaned_data and not form.cleaned_data.get('DELETE', False)
            ]
            if not active_forms:
                detail_formset._non_form_errors = [ValidationError("At least one active order detail is required.")]
            else:
                with transaction.atomic():
                    order_header = order_form.save()
                    detail_formset.instance = order_header
                    details = detail_formset.save(commit=False)
                    for detail in details:
                        detail.order = order_header
                        qty = detail.qty if detail.qty is not None else 0
                        price = detail.price if detail.price is not None else 0
                        detail.amount = qty * price
                        detail.save()

                    for deleted_obj in detail_formset.deleted_objects:
                        deleted_obj.deleted = True
                        deleted_obj.deleted_at = timezone.now()
                        deleted_obj.save()

                SystemLogService.log(
                    request=request,
                    action=LogAction.UPDATE,
                    module="SupplyChain",
                    feature="Order Edit",
                    description=f"User updated Order: {order_header.name} ({order_header.orderno}).",
                    obj=order_header,
                    status="SUCCESS",
                    log_type="SYSTEM",
                )
                return redirect('supplychain:order_list')
    else:
        order_form = OrderForm(instance=order, user=request.user)
        detail_formset = OrderDetailEditFormSet(
            instance=order,
            queryset=OrderDetail.objects.filter(order=order, deleted=False)
        )

    selected_branch = order.branch.id if order.branch else None
    branches = get_permitted_branches(request.user)

    context = {
        'order_form': order_form,
        'selected_branch': selected_branch,
        'branches': branches,
        'detail_formset': detail_formset,
        'order': order,
    }
    return render(request, 'orders/order_edit.html', context)



@login_required
def order_view(request, pk):
    order = get_object_or_404(
        OrderHeader.objects.select_related('distributor', 'branch', 'ordertype', 'progress', 'cby', 'uby'),
        pk=pk,
        deleted=False
    )
    order_details = order.orderdetail_set.filter(deleted=False).select_related('item', 'itemgroup')
    total_qty = sum((d.qty or 0) for d in order_details)
    grand_total = sum((d.amount or 0) for d in order_details)
    user = request.user
    is_super = getattr(user, 'is_superuser', False)
    can_edit = is_super or user.has_perm('supplychain.change_orderheader')

    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="SupplyChain",
        feature="Order View Detail",
        description=f"User viewed detail of Order: {order.name}.",
        obj=order,
        status="SUCCESS",
        log_type="SYSTEM",
    )

    context = {
        'order': order,
        'order_details': order_details,
        'total_qty': total_qty,
        'grand_total': grand_total,
        'can_edit': can_edit,
    }
    return render(request, 'orders/order_view.html', context)


@login_required
def order_delete(request, pk):
    if request.method != "POST":
        return JsonResponse({"status": "error", "message": "Method not allowed."}, status=405)

    order = get_object_or_404(OrderHeader, pk=pk)
    user = request.user
    is_super = getattr(user, "is_superuser", False)
    if not (is_super or user.has_perm("supplychain.delete_orderheader") or user.has_perm("supplychain.soft_delete")):
        return JsonResponse({"status": "error", "message": "Permission denied."}, status=403)

    orderno = order.orderno or str(order.pk)
    try:
        with transaction.atomic():
            order.deleted = True
            order.deleted_at = timezone.now()
            order.dby = user
            order._request_user = user
            order.save()

            for detail in order.orderdetail_set.filter(deleted=False):
                detail.deleted = True
                detail.deleted_at = timezone.now()
                detail.dby = user
                detail._request_user = user
                detail.save()

            SystemLogService.log(
                request=request,
                action=LogAction.DELETE,
                module="SupplyChain",
                feature="Order Soft Delete",
                description=f"User soft deleted Order: {order.name} ({orderno}).",
                obj=order,
                status="SUCCESS",
                log_type="SYSTEM",
            )

        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"status": "success", "message": f"Order {orderno} berhasil dihapus."})

        messages.success(request, f"Order {orderno} berhasil dihapus.")
        return redirect("supplychain:order_list")
    except Exception as e:
        SystemLogService.log(
            request=request,
            action=LogAction.DELETE,
            module="SupplyChain",
            feature="Order Soft Delete",
            description=f"Failed to soft delete Order {orderno}: {e}",
            status="FAILED",
            error_message=str(e),
            log_type="SYSTEM",
        )
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"status": "error", "message": str(e)}, status=400)
        messages.error(request, f"Gagal menghapus Order: {e}")
        return redirect("supplychain:order_list")



@login_required
def order_details(request, order_id):
    order = get_object_or_404(OrderHeader, id=order_id)
    
    details = OrderDetail.objects.filter(order=order).values(
        "orderline",
        "itemgroup",
        "item__name",
        "qty",
        'uom',
        'price',
        'amount',
        'progress'
    )
    
    data = {
        "id": order.id,
        "name": order.name,
        "status": order.status,
        "details": list(details),
    }

    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="SupplyChain",
        feature="Order Details API",
        description=f"User fetched JSON details for Order ID: {order_id}.",
        obj=order,
        status="SUCCESS",
        log_type="SYSTEM",
    )
    
    return JsonResponse(data)
