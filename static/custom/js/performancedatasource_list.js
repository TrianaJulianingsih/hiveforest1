// ╔════════════════════════════════════════════════════════════╗
// ║  Name: performancedatasource_list.js                       ║
// ║  Type: Class Base View                                     ║
// ║  Purpose: To render datatable in list                      ║
// ╟────────────────────────────────────────────────────────────╢
// ║  Path: static\custom\js\performancedatasource_list.js      ║
// ╚════════════════════════════════════════════════════════════╝
$(document).ready(function () {
    const vis_col = JSON.parse(document.getElementById("vis-col-data").textContent);
    const totalColumns = vis_col.length;
    const visibleColumns = Array.from({ length: totalColumns - 1 }, (_, i) => i + 1);
    const performancedatasourceBaseUrl = window.location.pathname.endsWith('/')
        ? window.location.pathname
        : `${window.location.pathname}/`;
    const buildPerformanceDataSourceUrl = (suffix = '') => `${performancedatasourceBaseUrl}${suffix}`;

    const unitLabels = { percent: '%', number: 'Number', rupiah: 'Rupiah' };

    let table = $('#performancedatasource_table').DataTable({
        paging: true,
        searching: true,
        info: true,
        ordering: true,
        order: [[2, 'asc']],
        responsive: true,
        fixedHeader: true,
        autoWidth: true,
        processing: true,
        serverSide: true,
        ajax: {
            url: buildPerformanceDataSourceUrl('ajax/'),
            type: 'GET',
            data: function (d) {
                $('.column-filter').each(function () {
                    const colIdx = $(this).data('column');
                    d['columns[' + colIdx + '][search][value]'] = $(this).val();
                });
            },
        },
        columns: [
            { data: null, orderable: false, searchable: false, render: function () {
                return '<input type="checkbox" class="action-select">';
            }},
            { data: 'id' },
            { data: 'code', type: 'string', className: 'text-start' },
            {
                data: 'name',
                render: function (data, type, row) {
                    return `<a href="${buildPerformanceDataSourceUrl(`${row.id}/edit/`)}" class="text-decoration-none">${data || ''}</a>`;
                }
            },
            { data: 'description' },
            { data: 'performance_group__code' },
            {
                data: 'measurement_unit',
                render: function (data) {
                    return unitLabels[data] || data || '';
                }
            },
            { data: 'value' },
            { data: 'status' },
            {
                data: null,
                orderable: false,
                searchable: false,
                className: 'hv-centered',
                render: function (data, type, row) {
                    const isActive = row.status == 'Active';
                    const toggleAction = isActive ? 'deactivate' : 'activate';
                    const toggleIcon = isActive ? 'fa-user-slash' : 'fa-user-check';
                    const toggleClass = isActive ? 'btn-secondary' : 'btn-success';
                    const listUrl = performancedatasourceBaseUrl;
                    const toggleUrl = `${buildPerformanceDataSourceUrl(`${row.id}/change-status/`)}?next=${encodeURIComponent(listUrl)}`;
                    const deleteUrl = buildPerformanceDataSourceUrl(`${row.id}/soft-delete/`);
                    const label = (row.name || row.code || '').replace(/'/g, "\\'");

                    return `
                    <div class="btn-group">
                        <a href="${buildPerformanceDataSourceUrl(`${row.id}/edit/`)}" class="btn btn-sm btn-primary hv-btn-mini hv-action-btn">
                            <i class="far fa-edit"></i>
                        </a>
                        <div class="btn-group">
                            <button type="button" class="btn btn-sm dropdown-toggle dropdown-icon hv-btn-mini" data-toggle="dropdown" aria-expanded="true" style="border-color: blue;"></button>
                            <div class="dropdown-menu dropdown-menu-right" style="min-width: 14px !important; padding: 0.25rem;">
                                <form id="toggle-form-${row.id}" method="POST" action="${toggleUrl}" style="display:inline;">
                                    <input type="hidden" name="csrfmiddlewaretoken" value="${csrfToken}">
                                    <button type="button"
                                            class="btn btn-sm hv-btn-mini hv-action-btn ${toggleClass}"
                                            onclick="confirmToggleFromList(${row.id}, '${label}', '${toggleAction}')">
                                        <i class="fas ${toggleIcon} mr-1"></i>
                                    </button>
                                </form>
                                <form id="delete-form-${row.id}" method="POST" action="${deleteUrl}" style="display:inline;">
                                    <input type="hidden" name="csrfmiddlewaretoken" value="${csrfToken}">
                                    <button type="button" class="btn btn-sm btn-danger hv-btn-mini hv-action-btn"
                                        onclick="confirmDeleteFromList(${row.id}, '${label}')">
                                    <i class="far fa-trash-alt mr-1"></i>
                                    </button>
                                </form>
                            </div>
                        </div>
                    </div>`;
                }
            }
        ],
        columnDefs: [
            { targets: 0, orderable: false, searchable: false, className: 'action-checkbox-column' },
            { targets: 1, orderable: true },
            { targets: 2, type: 'string' },
        ],
        buttons: [
            { extend: 'csv', className: 'btn btn-sm btn-success' },
            { extend: 'spacer', className: 'btn btn-sm btn-primary' },
            { extend: 'excel', className: 'btn btn-sm btn-success' },
            { extend: 'spacer', className: 'btn btn-sm btn-primary' },
            {
                extend: 'colvis',
                className: 'btn btn-sm btn-primary',
                text: 'Columns',
                columns: visibleColumns,
                columnText: function (dt, idx, title) {
                    return vis_col[idx] || title || `Column ${idx}`;
                }
            },
        ],
        language: {
            paginate: {
                first: "First",
                last: "Last",
                previous: "Previous",
                next: "Next"
            },
            buttons: {
                colvis: 'Columns'
            },
            lengthMenu: "Show _MENU_ entries"
        },
        lengthMenu: [
            [5, 10, 25, 50, 100, 250, 500],
            [5, 10, 25, 50, 100, 250, 500]
        ],
        pageLength: 10,
        layout: {
            topStart: ['pageLength'],
            topEnd: ['buttons', 'search' ],
            bottomStart: ['info'],
            bottomEnd: ['paging']
        },
        initComplete: function (settings, json) {
            $('#performancedatasource_table thead tr:eq(1) th')
                .removeClass('dt-orderable dt-ordering-asc dt-ordering-desc')
                .removeAttr('aria-sort')
                .find('.dt-column-order').remove();
            $('#performancedatasource_table thead tr:eq(1) th .dt-column-title').each(function () {
                $(this).contents().unwrap();
            });
        },
        headerCallback: function (thead, data, start, end, display) {
            const headerCheckboxCell = $(thead).find('th').eq(0);
            headerCheckboxCell.removeClass('dt-ordering-asc dt-ordering-desc');
            headerCheckboxCell.find('.dt-column-order').remove();
        }
    });

    $('#apply-filters').on('click', function () {
        table.ajax.reload();
    });

    $('#reset-filters').on('click', function () {
        $('.filter-container input, .filter-container select, .select2-container').val('').trigger('change');
        $('.column-filter').val('');
        table.ajax.reload();
    });

    $('table.dataTable thead').on('click', 'input, select', function (e) {
        e.stopPropagation();
    });

    $('.column-filter').each(function (d) {
        const colIdx = $(this).data('column');
        d['columns[' + colIdx + '][search][value]'] = $(this).val();
    });

    const batchOptions = JSON.parse(document.getElementById('batch-fields-data').textContent);

    $('#batch-field').on('change', function () {
        const selectedField = $(this).val();
        const $valueSelect = $('#batch-value');
        $valueSelect.empty().append('<option value="">-- Select Value --</option>');

        const field = batchOptions.find(opt => opt.name === selectedField);
        if (field && field.options) {
            field.options.forEach(function (option) {
                $valueSelect.append(`<option value="${option}">${option === '__blank__' ? 'Not Stated' : option}</option>`);
            });
        }
    });

    const csrfToken = document.querySelector('meta[name="csrf-token"]').getAttribute('content');
    $('#batch-go').on('click', function () {
        const field = $('#batch-field').val();
        const value = $('#batch-value').val();
        const selectedIds = [];

        const table = $('#performancedatasource_table').DataTable();

        $('.action-select:checked').each(function () {
            const tr = $(this).closest('tr');
            const row = table.row(tr);

            if (row && row.data()) {
                selectedIds.push(row.data().id);
            }
        });

        if (!field || !value || selectedIds.length === 0) {
            Swal.fire({
                icon: 'warning',
                title: 'Missing input',
                text: 'Please select field, value, and at least one row.',
                confirmButtonText: 'OK'
            });
            return;
        }

        $.ajax({
            url: buildPerformanceDataSourceUrl('batch-update/'),
            method: 'POST',
            headers: { 'X-CSRFToken': csrfToken },
            data: {
                field: field,
                value: value,
                ids: JSON.stringify(selectedIds)
            },
            success: function (res) {
                Swal.fire({
                    icon: 'success',
                    title: 'Batch update completed',
                    text: `Updated ${res.updated} records.`,
                    confirmButtonText: 'OK'
                }).then(() => {
                    table.ajax.reload();
                });
            },
            error: function (xhr) {
                Swal.fire({
                    icon: 'error',
                    title: 'Batch update failed',
                    text: xhr.responseText || 'Something went wrong.',
                    confirmButtonText: 'OK'
                });
            }
        });
    });

    table.buttons().container().appendTo('#performancedatasource_table_wrapper .col-md-6:eq(0)');
    $('#performancedatasource_table').DataTable().columns.adjust().draw();

    $('#performancedatasource_table').on('draw.dt', function () {
        $('#action-toggle').off('click').on('click', function() {
            $('.action-select').prop('checked', this.checked);
        });
        $('.action-select').off('click').on('click', function () {
            const allChecked = $('.action-select').length === $('.action-select:checked').length;
            $('#action-toggle').prop('checked', allChecked);
        });
    });

    function updateCounter() {
        const selectedCount = document.querySelectorAll('.action-select:checked').length;
        const totalCount = `${table.rows().count()}`;
        document.querySelectorAll('.action-counter').forEach(counter => {
            counter.textContent = `${selectedCount} of ${totalCount} selected`;
        });
    }

    table.on('draw.dt', function () {
        const selectedCount = 0;
        const totalCount = `${table.rows().count()}`;
        document.querySelectorAll('.action-select').forEach(checkbox => {
            checkbox.checked = false;
        });
        const actionToggle = document.getElementById('action-toggle');
        if (actionToggle) {
            actionToggle.checked = false;
        }
        document.querySelectorAll('.action-counter').forEach(counter => {
            counter.textContent = `${selectedCount} of ${totalCount} selected`;
        });
    });

    document.addEventListener('change', function (event) {
        if (event.target.classList.contains('action-select')) {
            updateCounter();
        }
    });

    const actionToggle = document.getElementById('action-toggle');
    if (actionToggle) {
        actionToggle.addEventListener('click', function () {
            const allChecked = this.checked;
            document.querySelectorAll('.action-select').forEach(checkbox => {
                checkbox.checked = allChecked;
            });
            updateCounter();
        });
    }

    updateCounter();

    table.on('length.dt', function () {
        updateCounter();
    });

    table.page.len(10).draw();

    const searchForm = document.querySelector('.search-container form');
    if (searchForm) {
        searchForm.addEventListener('submit', function () {
            setTimeout(function () {
                table.page.len(10).draw(false);
            }, 100);
        });
    }

    $('#performancedatasource_table').trigger('draw.dt');
    updateCounter();
});

function confirmDeleteFromList(id, name) {
    Swal.fire({
        title: `Delete data source "${name}"?`,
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

function confirmToggleFromList(id, name, action) {
    const verb = action === 'activate' ? 'Activate' : 'Deactivate';
    const color = action === 'activate' ? '#3085d6' : '#d33';

    Swal.fire({
        title: `${verb} data source "${name}"?`,
        text: `This will ${action} the data source.`,
        icon: 'question',
        showCancelButton: true,
        confirmButtonColor: color,
        cancelButtonColor: '#aaa',
        confirmButtonText: `Yes, ${action}`
    }).then((result) => {
        if (result.isConfirmed) {
            document.getElementById(`toggle-form-${id}`).submit();
        }
    });
}
