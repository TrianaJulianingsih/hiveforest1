$(document).ready(function () {
    const tableId = '#marketproduct_table';
    const baseUrl = window.location.pathname.endsWith('/')
        ? window.location.pathname
        : `${window.location.pathname}/`;
    const buildUrl = (suffix = '') => `${baseUrl}${suffix}`;
    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') || '';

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
                    const colIdx = $(this).data('column');
                    d['columns[' + colIdx + '][search][value]'] = $(this).val();
                });
            },
        },
        columns: [
            { data: 'name' },
            { data: 'market_company' },
            { data: 'base_product' },
            { data: 'iqvia_product' },
            { data: 'ipmg_product' },
            { data: 'effective_date' },
            { data: 'description' },
            { data: 'remark' },
            { data: 'status' },
            {
                data: null,
                orderable: false,
                searchable: false,
                className: 'hv-centered',
                render: function (data, type, row) {
                    const deleteUrl = buildUrl(`${row.id}/soft-delete/`);

                    return `
                    <div class="btn-group" role="group">
                        <a href="${buildUrl(`${row.id}/edit/`)}" class="btn btn-sm btn-primary px-2 py-1">
                            <i class="far fa-edit"></i>
                        </a>
                        <form id="delete-form-${row.id}" method="POST" action="${deleteUrl}" style="display:inline;">
                            <input type="hidden" name="csrfmiddlewaretoken" value="${csrfToken}">
                            <button type="button" class="btn btn-sm btn-danger px-2 py-1"
                                onclick="confirmDeleteFromList(${row.id}, '${row.name.replace(/'/g, "\\'")}')">
                                <i class="far fa-trash-alt"></i>
                            </button>
                        </form>
                    </div>
                    `;
                }
            }
        ],
        order: [[0, 'asc']],
        buttons: [
            { extend: 'csv', className: 'btn btn-sm btn-success' },
            { extend: 'spacer', className: 'btn btn-sm btn-primary' },
            { extend: 'excel', className: 'btn btn-sm btn-success' },
            { extend: 'spacer', className: 'btn btn-sm btn-primary' },
            { extend: 'colvis', className: 'btn btn-sm btn-primary', text: 'Columns' },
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
            $('#marketproduct_table thead tr:eq(1) th')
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

    $('table.dataTable thead').on('click', 'input, select', function (e) {
        e.stopPropagation();
    });

    table.buttons().container().appendTo('#marketproduct_table_wrapper .col-md-6:eq(0)');
});

function confirmDeleteFromList(id, name) {
    Swal.fire({
        title: `Delete record "${name}"?`,
        text: "This will perform a soft delete.",
        icon: 'warning',
        showCancelButton: true,
        confirmButtonColor: '#d33',
        cancelButtonColor: '#aaa',
        confirmButtonText: 'Yes, delete it!'
    }).then((result) => {
        if (result.isConfirmed) {
            document.getElementById(`delete-form-${id}`).submit();
        }
    });
}
