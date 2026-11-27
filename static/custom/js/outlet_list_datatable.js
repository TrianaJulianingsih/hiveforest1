$(document).ready(function () {
    let table = $('#outlet_table').DataTable({
        paging: true,
        searching: true,
        info: true,
        ordering: true,
        responsive: true,
        fixedHeader: true, // For large table to fixed the header on top on scrolling
        autoWidth: false,
        processing: true,
        serverSide: true,
        ajax: {
            url: '/sales/outlet/ajax/',
            type: 'GET',
            data: function (d) {
                // Column filters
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
            { data: 'code' },
            { data: 'name' },
            { data: 'distributor' },
            { data: 'branch' },
            { data: 'type' },
            { data: 'customer' },
            { data: 'group' },
            { data: 'code1' },
            { data: 'code2' },
            { data: 'address' },
            { data: null, orderable: false, searchable: false, className: 'hv-centered text-nowrap',
                render: function (data, type, row) {
                    const trans = window.outletTranslations || {};
                    const tEdit = trans.btn_edit || 'Edit';
                    const tDelete = trans.btn_delete || 'Delete';
                    const safeName = (row.name || '').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
                    return `
                        <div class="btn-group btn-group-sm" role="group" aria-label="Outlet Actions">
                            <a href="/sales/outlet/${row.id}/edit/" class="btn btn-sm btn-warning text-dark track-click mr-1 shadow-sm" title="${tEdit}" data-feature="Edit Outlet Action" data-description="User clicked Edit on Outlet row" data-metadata='{"outlet_id": "${row.id}", "outlet_code": "${row.code}"}'>
                                <i class="fas fa-edit mr-1"></i> ${tEdit}
                            </a>
                            <button type="button" class="btn btn-sm btn-danger btn-delete-outlet track-click shadow-sm" title="${tDelete}" data-id="${row.id}" data-name="${safeName}" data-feature="Delete Outlet Action" data-description="User clicked Delete on Outlet row" data-metadata='{"outlet_id": "${row.id}", "outlet_code": "${row.code}"}'>
                                <i class="fas fa-trash-alt mr-1"></i> ${tDelete}
                            </button>
                        </div>
                    `;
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
            { extend: 'excel', className: 'btn btn-sm btn-success' },
            { extend: 'spacer', className: 'btn btn-sm btn-primary' },
            { extend: 'colvis', className: 'btn btn-sm btn-primary', text: 'Columns', columns: ':visible' },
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
            [5, 10, 25, 50, 100, 250, 500, -1],
            [5, 10, 25, 50, 100, 250, 500, "All"]
        ],
        pageLength: 10,
        layout: {
            topStart: ['pageLength'],
            topEnd: ['buttons', 'search' ],
            bottomStart: ['info'],
            bottomEnd: ['paging']
        },
        initComplete: function (settings, json) {
            // Get the second row in the thead (filter inputs)
            $('#outlet_table thead tr:eq(1) th')
                .removeClass('dt-orderable dt-ordering-asc dt-ordering-desc')
                .removeAttr('aria-sort') // Remove accessibility sorting info
                .find('.dt-column-order').remove(); // Remove sort arrows if injected
            $('#outlet_table thead tr:eq(1) th .dt-column-title').each(function () {
                $(this).contents().unwrap(); // Keep the contents, remove the span
            });
        },
        headerCallback: function (thead, data, start, end, display) {
            const headerCheckboxCell = $(thead).find('th').eq(0);
            headerCheckboxCell.removeClass('dt-ordering-asc dt-ordering-desc');
            headerCheckboxCell.find('.dt-column-order').remove();
        }
    });

    // Filter button         
    $('#apply-filters').on('click', function () {
        table.ajax.reload();
      });

    // Reset filter button
    $('#reset-filters').on('click', function () {
        $('.filter-container input, .filter-container select, .select2-container').val('').trigger('change');
        $('.column-filter').val('');
        table.ajax.reload();
    });

    // BUTTONS - Appending Buttons into the template
    table.buttons().container().appendTo('#outlet_table_wrapper .col-md-6:eq(0)'); 
    $('#outlet_table').DataTable().columns.adjust().draw();

    // CHECKBOX - Reapply checkbox functionality on redraw
    $('#outlet_table').on('draw.dt', function () {
        // Rebind the header checkbox click event
        $('#action-toggle').off('click').on('click', function() {
            const checked = this.checked; // Check/uncheck state
            $('.action-select').prop('checked', this.checked); // Update all row checkboxes
        });
        // Rebind row checkbox click events (optional: toggle header checkbox based on all rows)
        $('.action-select').off('click').on('click', function () {
            const allChecked = $('.action-select').length === $('.action-select:checked').length;
            $('#action-toggle').prop('checked', allChecked); // Update header checkbox state
        });
    });

    // Update Counter Function
    function updateCounter() {
        const selectedCount = document.querySelectorAll('.action-select:checked').length;
        const totalCount = `${table.rows().count()}`;
        document.querySelectorAll('.action-counter').forEach(counter => {
            counter.textContent = `${selectedCount} of ${totalCount} selected`;
        });
    }
    
    // Checkboxes & counter reset on page change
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
    
    // Listen to individual checkbox changes
    document.addEventListener('change', function (event) {
        if (event.target.classList.contains('action-select')) {
            updateCounter();
        }
    });
    
    // Listen to "select all" toggle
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
    
    // Update counter on initial load
    updateCounter();

    // Update counter on page length change
    table.on('length.dt', function () {
        updateCounter();
    });
    
    // PAGELENGTH - Change page length dynamically
    table.page.len(10).draw(); // Sets page length to 5 and redraws the table
    
    // Listen for the server-side search form submission
    const searchForm = document.querySelector('.search-container form');
    if (searchForm) {
        searchForm.addEventListener('submit', function () {
            setTimeout(function () {
                // Reset DataTables pagination and redraw
                table.page.len(10).draw(false); // Adjust page length as needed
            }, 100); // Delay to allow the server to respond and reload data
        });
    }
    
    // Trigger the draw event manually on initial load to bind events
    $('#outlet_table').trigger('draw.dt');

    // Update the counter on initial load
    updateCounter();

    // SweetAlert2 Delete Confirmation for Outlets
    $(document).on('click', '.btn-delete-outlet', function (e) {
        e.preventDefault();
        const id = $(this).data('id');
        const name = $(this).data('name') || '';
        const trans = window.outletTranslations || {};

        if (typeof Swal !== 'undefined') {
            Swal.fire({
                title: trans.confirm_delete_title || 'Delete Outlet?',
                text: (trans.confirm_delete_text || 'Are you sure you want to delete outlet') + (name ? ` "${name}"?` : '?'),
                icon: 'warning',
                showCancelButton: true,
                confirmButtonColor: '#d33',
                cancelButtonColor: '#6c757d',
                confirmButtonText: trans.confirm_btn_delete || 'Yes, Delete',
                cancelButtonText: trans.btn_cancel || 'Cancel',
                reverseButtons: true
            }).then((result) => {
                if (result.isConfirmed) {
                    executeDelete(id, name, trans);
                }
            });
        } else {
            if (confirm((trans.confirm_delete_text || 'Are you sure you want to delete outlet') + (name ? ` "${name}"?` : '?'))) {
                executeDelete(id, name, trans);
            }
        }
    });

    function executeDelete(id, name, trans) {
        $.ajax({
            url: `/sales/outlet/${id}/delete/`,
            type: 'POST',
            headers: {
                'X-CSRFToken': window.csrfToken || $('input[name="csrfmiddlewaretoken"]').val()
            },
            success: function (res) {
                if (typeof toastr !== 'undefined') {
                    toastr.success(trans.delete_success || 'Outlet successfully deleted.');
                } else if (typeof Swal !== 'undefined') {
                    Swal.fire({ icon: 'success', title: trans.delete_success || 'Deleted', timer: 1500, showConfirmButton: false });
                }
                table.ajax.reload(null, false);
            },
            error: function (xhr) {
                const errMsg = xhr.responseJSON?.message || 'Failed to delete outlet.';
                if (typeof toastr !== 'undefined') {
                    toastr.error(errMsg);
                } else if (typeof Swal !== 'undefined') {
                    Swal.fire({ icon: 'error', title: 'Error', text: errMsg });
                }
            }
        });
    }

});      