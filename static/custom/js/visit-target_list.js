$(document).ready(function () {
    const tableId = '#visit-target_table';
    const baseUrl = window.location.pathname.endsWith('/')
        ? window.location.pathname
        : `${window.location.pathname}/`;
    const buildUrl = (suffix = '') => `${baseUrl}${suffix}`;

    const table = $(tableId).DataTable({
        paging: true,
        searching: true,
        info: true,
        ordering: true,
        responsive: true,
        fixedHeader: true,
        autoWidth: true,
        processing: true,
        serverSide: true,
        ajax: {
            url: buildUrl('ajax/'),
            type: 'GET',
            data: function (d) {
                $('.column-filter').each(function () {
                    const columnIndex = $(this).data('column');
                    d[`columns[${columnIndex}][search][value]`] = $(this).val();
                });
            },
        },
        columns: [
            { data: 'code' },
            { data: 'year' },
            { data: 'month_label' },
            { data: 'target_count' },
            { data: 'effective_at' },
        ],
        order: [[1, 'desc'], [2, 'asc']],
        buttons: [
            { extend: 'csv', className: 'btn btn-sm btn-success' },
            { extend: 'spacer', className: 'btn btn-sm btn-primary' },
            { extend: 'excel', className: 'btn btn-sm btn-success' },
            { extend: 'spacer', className: 'btn btn-sm btn-primary' },
            { extend: 'colvis', className: 'btn btn-sm btn-primary', text: 'Columns' }
        ],
        language: {
            paginate: {
                first: 'First',
                last: 'Last',
                previous: 'Previous',
                next: 'Next'
            },
            buttons: {
                colvis: 'Columns'
            },
            lengthMenu: 'Show _MENU_ entries'
        },
        lengthMenu: [[10, 25, 50, 100], [10, 25, 50, 100]],
        pageLength: 25,
        layout: {
            topStart: ['pageLength'],
            topEnd: ['buttons', 'search'],
            bottomStart: ['info'],
            bottomEnd: ['paging']
        },
        initComplete: function () {
            $('#visit-target_table thead tr:eq(1) th')
                .removeClass('dt-orderable dt-ordering-asc dt-ordering-desc')
                .removeAttr('aria-sort')
                .find('.dt-column-order').remove();
        }
    });

    $('#apply-filters').on('click', function () {
        table.ajax.reload();
    });

    $('#reset-filters').on('click', function () {
        $('.column-filter').val('');
        table.ajax.reload();
    });

    $('table.dataTable thead').on('click', 'input, select', function (event) {
        event.stopPropagation();
    });
});