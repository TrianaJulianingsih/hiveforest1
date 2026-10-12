$(document).ready(function () {
    const tableId = '#kamactualvisit_table';
    const baseUrl = window.location.pathname.endsWith('/')
        ? window.location.pathname
        : `${window.location.pathname}/`;
    const buildUrl = (suffix = '') => `${baseUrl}${suffix}`;
    const isReviewer = document.querySelector('meta[name="is-reviewer"]')?.getAttribute('content') === 'true';
    const selectedKamUserId = document.querySelector('meta[name="review-kam-user-id"]')?.getAttribute('content') || '';
    const yearFilterInput = $('#filter-year');
    const monthFilterInput = $('#filter-month');

    function getCurrentPeriod() {
        const currentDate = new Date();
        return {
            year: String(currentDate.getFullYear()),
            month: String(currentDate.getMonth() + 1),
        };
    }

    function isSelectedPeriodPast() {
        const selectedYear = Number(yearFilterInput.val());
        const selectedMonth = Number(monthFilterInput.val());
        const currentPeriod = getCurrentPeriod();
        const currentYear = Number(currentPeriod.year);
        const currentMonth = Number(currentPeriod.month);

        if (!selectedYear || !selectedMonth) {
            return false;
        }

        if (selectedYear < currentYear) {
            return true;
        }

        return selectedYear === currentYear && selectedMonth < currentMonth;
    }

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
                d.year = yearFilterInput.val();
                d.month = monthFilterInput.val();
                if (selectedKamUserId) {
                    d.kam_user = selectedKamUserId;
                }
                $('.column-filter').each(function () {
                    const colIdx = Number($(this).data('column')) + 1;
                    d['columns[' + colIdx + '][search][value]'] = $(this).val();
                });
            },
        },
        columns: [
            { data: 'dinkes' },
            { data: 'department' },
            { data: 'kpdm_contact' },
            { data: 'week' },
            { data: 'visit_status' },
            { data: 'actual_status' },
            {
                data: null,
                orderable: false,
                searchable: false,
                className: 'hv-centered',
                render: function (data, type, row) {
                    const actualId = row.actual_id || '';
                    const actualStatus = String(row.actual_status || '').trim();
                    const hasActualData = actualStatus !== '';

                    if (!actualId) {
                        return '';
                    }

                    const viewUrl = buildUrl(`${actualId}/detail/?plan_item=${row.plan_item_id}`);
                    const editUrl = buildUrl(`${actualId}/edit/?plan_item=${row.plan_item_id}`);
                    const isSubmitted = actualStatus.toLowerCase() === 'submitted' || actualStatus.toLowerCase() === 'done';
                    const isPastPeriod = isSelectedPeriodPast();

                    if ((isReviewer || isSubmitted || isPastPeriod) && !hasActualData) {
                        return '';
                    }

                    if (isReviewer || isSubmitted || isPastPeriod) {
                        return `
                        <div class="btn-group" role="group">
                            <a href="${viewUrl}" class="btn btn-sm btn-warning px-2 py-1">
                                <i class="fas fa-clipboard-check"></i>
                            </a>
                        </div>`;
                    }

                    return `
                    <div class="btn-group" role="group">
                        <a href="${editUrl}" class="btn btn-sm btn-primary px-2 py-1">
                            <i class="fas fa-bullseye"></i>
                        </a>
                    </div>`;
                }
            }
        ],
        order: [[3, 'asc']],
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
            $('#kamactualvisit_table thead tr:eq(1) th')
                .removeClass('dt-orderable dt-ordering-asc dt-ordering-desc')
                .removeAttr('aria-sort')
                .find('.dt-column-order').remove();
        }
    });

    $('#apply-filters').on('click', function () { table.ajax.reload(); });
    $('#reset-filters').on('click', function () {
        $('.column-filter').val('');
        const currentPeriod = getCurrentPeriod();
        yearFilterInput.val(currentPeriod.year);
        monthFilterInput.val(currentPeriod.month);
        table.ajax.reload();
    });
    yearFilterInput.on('change', function () { table.ajax.reload(); });
    monthFilterInput.on('change', function () { table.ajax.reload(); });
    $('table.dataTable thead').on('click', 'input, select', function (e) { e.stopPropagation(); });
    table.buttons().container().appendTo('#kamactualvisit_table_wrapper .col-md-6:eq(0)');
});
