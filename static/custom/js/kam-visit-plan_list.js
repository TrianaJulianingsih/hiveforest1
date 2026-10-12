$(document).ready(function () {
    const tableId = '#kamvisitplan_table';
    const baseUrl = window.location.pathname.endsWith('/')
        ? window.location.pathname
        : `${window.location.pathname}/`;
    const buildUrl = (suffix = '') => `${baseUrl}${suffix}`;
    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') || '';
    const isApprover = document.querySelector('meta[name="is-approver"]')?.getAttribute('content') === 'true';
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
            { data: 'kam' },
            { data: 'year' },
            {
                data: 'month', className: 'text-right', render: function (data, type, row) {
                    // Ubah angka bulan ke nama bulan (English)
                    const monthNames = [
                        '', 'January', 'February', 'March', 'April', 'May', 'June',
                        'July', 'August', 'September', 'October', 'November', 'December'
                    ];
                    return monthNames[data] || data;
                }
            },
            { data: 'target_count' },
            { data: 'item_count' },
            { data: 'plan_status' },
            {
                data: null,
                orderable: false,
                searchable: false,
                className: 'hv-centered',
                render: function (data, type, row) {
                    const editUrl = buildUrl(`${row.id}/edit/`);
                    const viewUrl = buildUrl(`${row.id}/detail/`);
                    const deleteUrl = buildUrl(`${row.id}/soft-delete/`);
                    const now = new Date();
                    const currentYear = now.getFullYear();
                    const currentMonth = now.getMonth() + 1;
                    const planYear = Number(row.year);
                    const planMonth = Number(row.month);
                    const isPastPeriod = planYear < currentYear || (planYear === currentYear && planMonth < currentMonth);
                    const isCurrentPeriod = planYear === currentYear && planMonth === currentMonth;

                    const isApproved = String(row.plan_status || '').toLowerCase() === 'approved';
                    const isSubmitted = String(row.plan_status || '').toLowerCase() === 'submitted';
                    const isDraft = String(row.plan_status || '').toLowerCase() === 'draft';
                    const isRevise = String(row.plan_status || '').toLowerCase() === 'revise';

                    const showEditButton = (
                        (!isPastPeriod && !isApprover && (isDraft || isRevise)) ||
                        (isApprover && isSubmitted) ||
                        (!isApprover && isCurrentPeriod && (isSubmitted || isApproved))
                    );

                    if (showEditButton) {
                        const deleteButton = (isSubmitted || isApproved) ? '' : `
                            <form id="delete-form-${row.id}" method="POST" action="${deleteUrl}" style="display:inline;">
                                <input type="hidden" name="csrfmiddlewaretoken" value="${csrfToken}">
                                <button type="button" class="btn btn-sm btn-danger px-2 py-1" title="Delete Plan"
                                    onclick="confirmDeleteFromList(${row.id}, '${(row.name || '').replace(/'/g, "\\'")}')">
                                    <i class="far fa-trash-alt"></i>
                                </button>
                            </form>`;

                        let editBtnHtml = '';
                        if (!isApprover && (isSubmitted || isApproved)) {
                            editBtnHtml = `
                                <a href="${editUrl}" class="btn btn-sm btn-warning px-2 py-1 text-white" title="Tambah Unplanned Visit">
                                    <i class="fas fa-calendar-plus"></i>
                                </a>`;
                        } else {
                            editBtnHtml = `
                                <a href="${editUrl}" class="btn btn-sm btn-primary px-2 py-1" title="Edit Plan">
                                    <i class="fas fa-edit"></i>
                                </a>`;
                        }

                        return `
                        <div class="btn-group" role="group">
                            ${editBtnHtml}
                            <a href="${viewUrl}" class="btn btn-sm btn-success px-2 py-1" title="View Plan Detail">
                                <i class="fas fa-clipboard-check"></i>
                            </a>
                            ${deleteButton}
                        </div>`;
                    }

                    return `
                        <div class="btn-group" role="group">
                            <a href="${viewUrl}" class="btn btn-sm btn-success px-2 py-1">
                                <i class="fas fa-clipboard-check"></i>
                            </a>
                        </div>`;

                }
            }
        ],
        order: [[1, 'desc']],
        buttons: [
            { extend: 'csv', className: 'btn btn-sm btn-success' },
            { extend: 'spacer', className: 'btn btn-sm btn-primary' },
            { extend: 'excel', className: 'btn btn-sm btn-success' },
            { extend: 'spacer', className: 'btn btn-sm btn-primary' },
            { extend: 'colvis', className: 'btn btn-sm btn-primary', text: 'Columns' },
        ],
        language: {
            paginate: { first: 'First', last: 'Last', previous: 'Previous', next: 'Next' },
            buttons: { colvis: 'Columns' },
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
            $('#kamvisitplan_table thead tr:eq(1) th')
                .removeClass('dt-orderable dt-ordering-asc dt-ordering-desc')
                .removeAttr('aria-sort')
                .find('.dt-column-order').remove();
        }
    });

    $('#apply-filters').on('click', function () { table.ajax.reload(); });
    $('#reset-filters').on('click', function () {
        $('.column-filter').val('');
        table.ajax.reload();
    });
    $('table.dataTable thead').on('click', 'input, select', function (e) { e.stopPropagation(); });
    table.buttons().container().appendTo('#kamvisitplan_table_wrapper .col-md-6:eq(0)');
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

// --- Cek Add Plan jika periode berjalan & bulan depan sudah lengkap ---
$(document).ready(function () {
    const addBtn = $('.add-visit-plan-btn');
    if (!addBtn.length) return;
    const currentUserId = (document.querySelector('meta[name="current-user-id"]')?.getAttribute('content') || '').trim();
    addBtn.on('click', function (e) {
        const today = new Date();
        const currentY = today.getFullYear();
        const currentM = today.getMonth() + 1;
        let nextY = currentY;
        let nextM = currentM + 1;
        if (nextM > 12) {
            nextY += 1;
            nextM = 1;
        }

        const monthMap = {
            'January': 1, 'February': 2, 'March': 3, 'April': 4, 'May': 5, 'June': 6,
            'July': 7, 'August': 8, 'September': 9, 'October': 10, 'November': 11, 'December': 12
        };

        let hasCurrentMonth = false;
        let hasNextMonth = false;
        const tableInstance = $('#kamvisitplan_table').DataTable();
        if (!tableInstance) return;

        const rowsData = tableInstance.rows().data();
        rowsData.each(function (row) {
            const y = parseInt(row.year, 10);
            let mText = String(row.month || '').trim();
            let m = parseInt(mText, 10);
            if (isNaN(m)) {
                m = monthMap[mText] || 0;
            }
            if (String(row.cby_id || '').trim() === currentUserId) {
                if (y === currentY && m === currentM) hasCurrentMonth = true;
                if (y === nextY && m === nextM) hasNextMonth = true;
            }
        });

        if (hasCurrentMonth && hasNextMonth) {
            e.preventDefault();
            if (window.Swal) {
                Swal.fire({
                    icon: 'info',
                    title: 'Plan Sudah Lengkap',
                    text: 'Plan untuk bulan berjalan dan bulan depan sudah dibuat. Anda tidak dapat membuat plan baru lagi saat ini.'
                });
            } else {
                alert('Plan untuk bulan berjalan dan bulan depan sudah dibuat.');
            }
            return false;
        }
    });
});
// --- END ---
