$(document).ready(function () {
    const tableId = '#kpdmvalidation_table';
    const ajaxUrl = window.location.pathname.replace(/\/?$/, '/') + 'ajax/';
    const detailBase = window.location.pathname.replace(/\/?$/, '/');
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
            url: ajaxUrl,
            type: 'GET',
            data: function (d) {
                $('.column-filter').each(function () {
                    const colIdx = $(this).data('column');
                    d['columns[' + colIdx + '][search][value]'] = $(this).val();
                });
            },
        },
        columns: [
            { data: 'customer_name' },
            { data: 'contact_name' },
            { data: 'title_structural_name' },
            { data: 'title_functional_name' },
            { data: 'department_name' },
            { data: 'program_name' },
            { data: 'effective_at' },
            { data: 'terminated_at' },
            { data: 'submitted_by_name' },
            {
                data: 'approval_status',
                orderable: false,
                render: function (data) {
                    const map = {
                        'Pending': '<span class="badge badge-warning">Pending</span>',
                        'Approved': '<span class="badge badge-success">Approved</span>',
                        'Rejected': '<span class="badge badge-danger">Rejected</span>',
                    };
                    return map[data] || data;
                }
            },
            {
                data: null,
                orderable: false,
                searchable: false,
                className: 'hv-centered',
                render: function (data, type, row) {
                    const detailUrl = detailBase + row.id + '/detail/';

                    let buttons = `<a href="${detailUrl}" class="btn btn-sm btn-info px-2 py-1" title="Detail">
                        <i class="fas fa-eye"></i>
                    </a>`;

                    return `<div class="btn-group" role="group">${buttons}</div>`;
                }
            }
        ],
        order: [[0, 'asc']],
        buttons: [
            { extend: 'csv', className: 'btn btn-sm btn-success' },
            { extend: 'excel', className: 'btn btn-sm btn-success' },
            { extend: 'colvis', className: 'btn btn-sm btn-primary', text: 'Columns' },
        ],
        language: {
            paginate: { first: 'First', last: 'Last', previous: 'Previous', next: 'Next' },
            lengthMenu: 'Show _MENU_ entries',
        },
        lengthMenu: [[10, 25, 50, 100], [10, 25, 50, 100]],
        pageLength: 25,
        layout: {
            topStart: ['pageLength'],
            topEnd: ['buttons', 'search'],
            bottomStart: ['info'],
            bottomEnd: ['paging'],
        },
        initComplete: function () {
            $('#kpdmvalidation_table thead tr:eq(1) th')
                .removeClass('dt-orderable dt-ordering-asc dt-ordering-desc')
                .removeAttr('aria-sort')
                .find('.dt-column-order').remove();
        }
    });

    $('#apply-filters').on('click', function () { table.ajax.reload(); });

    $('#reset-filters').on('click', function () {
        $('.column-filter').val('');
        $('#approval-filter').val('Pending');
        table.ajax.reload();
    });

    $('table.dataTable thead').on('click', 'input, select', function (e) { e.stopPropagation(); });

    table.buttons().container().appendTo('#kpdmvalidation_table_wrapper .col-md-6:eq(0)');
});

function openRejectModal(id, name, rejectUrl) {
    Swal.fire({
        title: `Reject "${name}"?`,
        input: 'textarea',
        inputLabel: 'Rejection note (optional)',
        inputPlaceholder: 'Provide a reason for rejection...',
        showCancelButton: true,
        confirmButtonText: 'Confirm Reject',
        confirmButtonColor: '#dc3545',
        cancelButtonText: 'Cancel',
    }).then(function (result) {
        if (result.isConfirmed) {
            const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') || '';
            const form = document.createElement('form');
            form.method = 'POST';
            form.action = rejectUrl;

            const csrf = document.createElement('input');
            csrf.type = 'hidden'; csrf.name = 'csrfmiddlewaretoken'; csrf.value = csrfToken;

            const note = document.createElement('input');
            note.type = 'hidden'; note.name = 'approval_note'; note.value = result.value || '';

            const next = document.createElement('input');
            next.type = 'hidden'; next.name = 'next'; next.value = window.location.pathname;

            form.appendChild(csrf);
            form.appendChild(note);
            form.appendChild(next);
            document.body.appendChild(form);
            form.submit();
        }
    });
}
