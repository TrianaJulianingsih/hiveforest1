'use strict';
{
    const $ = django.jQuery;

    $(function () {
        const status = $('#id_commercial_status');
        const item = $('#id_manufacturing_item');
        if (!status.length || !item.length) {
            return;
        }
        const allowed = String(status.attr('data-scm-statuses') || '').split(',').filter(Boolean);
        const rows = $('.form-row.field-manufacturing_item, .form-row.field-product_id');
        const linked = Boolean(item.val());

        function refresh(clear) {
            const show = linked || allowed.includes(String(status.val()));
            rows.toggle(show);
            if (!show && clear && item.val()) {
                item.val(null).trigger('change');
            }
        }

        status.on('change', function () {
            refresh(true);
        });
        refresh(false);
    });
}