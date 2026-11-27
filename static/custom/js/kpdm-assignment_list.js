$(document).ready(function () {
    const tableId = '#kpdmassignment_table';
    const canDelete = document.querySelector(tableId)?.dataset.canDelete === 'true';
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
        autoWidth: false,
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
            {
                data: 'customer_name',
                render: function (data) {
                    if (!data || data === '-') return '<span class="text-muted">-</span>';
                    return `<strong>${data}</strong>`;
                }
            },
            {
                data: 'contact_name',
                render: function (data, type, row) {
                    const name = data && data !== '-' 
                        ? `<strong>${data}</strong>` 
                        : '<span class="text-muted">-</span>';
                    
                    let titles = [];
                    if (row.title_structural_name && row.title_structural_name !== '-') {
                        titles.push(row.title_structural_name);
                    }
                    if (row.title_functional_name && row.title_functional_name !== '-') {
                        titles.push(row.title_functional_name);
                    }

                    const titleInfo = titles.length > 0 
                        ? `<div class="text-muted small">${titles.join(' &bull; ')}</div>` 
                        : '';

                    return `<div>${name}${titleInfo}</div>`;
                }
            },
            {
                data: 'department_name',
                render: function (data, type, row) {
                    const dept = (data && data !== '-') 
                        ? `<strong>${data}</strong>` 
                        : '<span class="text-muted">-</span>';
                    const prog = (row.program_name && row.program_name !== '-') 
                        ? `<div class="text-muted small">${row.program_name}</div>` 
                        : '';
                    return `<div>${dept}${prog}</div>`;
                }
            },
            {
                data: 'product_name',
                render: function (data) {
                    return (data && data !== '-') ? data : '<span class="text-muted">-</span>';
                }
            },
            {
                data: 'effective_at',
                className: 'text-nowrap',
                render: function (data) {
                    return data || '<span class="text-muted">-</span>';
                }
            },
            {
                data: 'terminated_at',
                className: 'text-nowrap',
                render: function (data) {
                    return data 
                        ? `<strong class="text-danger">${data}</strong>` 
                        : '<span class="text-muted">-</span>';
                }
            },
            {
                data: 'status',
                className: 'text-center text-nowrap',
                render: function (data) {
                    if (data === 'Active' || data === '1') {
                        return '<span class="badge badge-success px-2 py-1">Active</span>';
                    }
                    return '<span class="badge badge-secondary px-2 py-1">Inactive</span>';
                }
            },
            {
                data: 'approval_status',
                className: 'text-center text-nowrap',
                orderable: false,
                render: function (data) {
                    if (data === 'Approved') {
                        return '<span class="badge badge-success px-2 py-1">Verified</span>';
                    } else if (data === 'Terminated') {
                        return '<span class="badge badge-danger px-2 py-1">Terminated</span>';
                    } else if (data === 'Rejected') {
                        return '<span class="badge badge-danger px-2 py-1">Rejected</span>';
                    } else {
                        return '<span class="badge badge-warning px-2 py-1">Unverified</span>';
                    }
                }
            },
            {
                data: null,
                orderable: false,
                searchable: false,
                className: 'hv-centered text-center text-nowrap',
                render: function (data, type, row) {
                    const isApproved = row.approval_status === 'Approved';
                    const isRejected = row.approval_status === 'Rejected';
                    const isTerminated = row.approval_status === 'Terminated';

                    const deleteAction = canDelete
                        ? `
                        <form id="delete-form-${row.id}" method="POST" action="${buildUrl(`${row.id}/soft-delete/`)}" style="display:inline;">
                            <input type="hidden" name="csrfmiddlewaretoken" value="${csrfToken}">
                            <button type="button" class="btn btn-sm btn-danger px-2 py-1" title="Delete"
                                onclick="confirmDeleteFromList(${row.id}, '${row.name.replace(/'/g, "\\'")}')">
                                <i class="far fa-trash-alt"></i>
                            </button>
                        </form>
                        `
                        : '';

                    // Terminate: hanya untuk yang sudah Approved
                    const terminateAction = isApproved
                        ? `<form id="terminate-form-${row.id}" method="POST" action="${buildUrl(`${row.id}/terminate/`)}" style="display:inline;">
                            <input type="hidden" name="csrfmiddlewaretoken" value="${csrfToken}">
                            <input type="hidden" name="terminated_at" value="">
                            <button type="button" class="btn btn-sm btn-warning px-2 py-1" title="Terminate"
                                onclick="confirmTerminate(${row.id}, '${(row.customer_name || '').replace(/'/g, "\\'")} | ${(row.contact_name || '').replace(/'/g, "\\'")}', '${row.effective_at || ''}')">
                                <i class="fas fa-ban"></i>
                            </button>
                        </form>
                        `
                        : '';

                    // Edit: hanya Pending/Rejected; Approved & Terminated hanya View
                    const editAction = (!isApproved && !isTerminated)
                        ? `<a href="${buildUrl(`${row.id}/edit/`)}" class="btn btn-sm btn-primary px-2 py-1" title="${isRejected ? 'Revise & Resubmit' : 'Edit'}">
                                <i class="${isRejected ? 'fas fa-redo-alt' : 'far fa-edit'}"></i>
                           </a>`
                        : `<a href="${buildUrl(`${row.id}/detail/`)}" class="btn btn-sm btn-secondary px-2 py-1" title="View Detail">
                                <i class="far fa-eye"></i>
                           </a>`;

                    return `
                    <div class="btn-group btn-group-sm" role="group">
                        ${editAction}
                        ${terminateAction}
                        ${deleteAction}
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
            $('#kpdmassignment_table thead tr:eq(1) th')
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

    table.buttons().container().appendTo('#kpdmassignment_table_wrapper .col-md-6:eq(0)');
});

function confirmDeleteFromList(id, name) {
    Swal.fire({
        title: `Delete record "${name}"?`,
        text: 'This will perform a soft delete.',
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


function confirmTerminate(id, name, effectiveAt) {
    const today = new Date().toISOString().split('T')[0];
    Swal.fire({
        title: 'Terminate KPDM Assignment',
        html: `
            <div class="text-left mb-3">
                <p class="mb-2">Terminate assignment for: <br><strong>${name}</strong></p>
                ${effectiveAt ? `<p class="text-muted small mb-2">Effective Date: <strong>${effectiveAt}</strong></p>` : ''}
                <div class="form-group mb-0">
                    <label for="swal-terminated-at" class="font-weight-bold">Termination Date:</label>
                    <input type="date" id="swal-terminated-at" class="form-control" value="${today}">
                </div>
            </div>
        `,
        icon: 'warning',
        showCancelButton: true,
        confirmButtonColor: '#d33',
        cancelButtonColor: '#6c757d',
        confirmButtonText: 'Yes, terminate it!',
        cancelButtonText: 'Cancel',
        preConfirm: () => {
            const dateVal = document.getElementById('swal-terminated-at').value;
            if (!dateVal) {
                Swal.showValidationMessage('Please select a termination date.');
                return false;
            }
            return dateVal;
        }
    }).then((result) => {
        if (result.isConfirmed) {
            const form = document.getElementById(`terminate-form-${id}`);
            if (form) {
                let input = form.querySelector('input[name="terminated_at"]');
                if (!input) {
                    input = document.createElement('input');
                    input.type = 'hidden';
                    input.name = 'terminated_at';
                    form.appendChild(input);
                }
                input.value = result.value;
                form.submit();
            }
        }
    });
}