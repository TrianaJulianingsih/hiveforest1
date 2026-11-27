/**
 * ╔════════════════════════════════════════════════════════════╗
 * ║  Name: hiveforest-crud-master.js                           ║
 * ║  Type: Core JavaScript Asset                               ║
 * ║  Purpose: Shared Client-Side Logic for HiveForest CRUD     ║
 * ║           (DataTables, Filters, Select2, SweetAlert2)      ║
 * ╟────────────────────────────────────────────────────────────╢
 * ║  Path: static/custom/js/hiveforest-crud-master.js          ║
 * ║  Reference: /en/supplychain/purchase-orders/               ║
 * ║  Created: 2026-10-21 by HiveForest Architecture Team       ║
 * ╚════════════════════════════════════════════════════════════╝
 */

(function (window, $) {
  'use strict';

  var HiveForest = window.HiveForest || {};

  /**
   * Initialize standard Select2 controls with Bootstrap 4 theme
   */
  HiveForest.initSelect2 = function (selector) {
    var $el = $(selector || '.hf-select2, .po-select2');
    if ($el.length && $.fn.select2) {
      $el.select2({
        theme: 'bootstrap4',
        width: '100%',
        minimumResultsForSearch: 0 // Always show search box inside selectlist
      });
    }
  };

  /**
   * Wire standard Unified Filter Bar to a DataTable instance
   * @param {Object} options Configuration object
   *   - table: DataTable instance
   *   - searchInput: selector for search box (default: '#hf-custom-search, #po-custom-search')
   *   - pageLength: selector for page length select (default: '#hf-page-length, #po-page-length')
   *   - resetButton: selector for reset button (default: '#btn-hf-reset, #btn-reset-filters')
   *   - statusToggle: selector for status button toggle container (default: '#hf-status-toggle, #po-status-toggle')
   *   - statusColumnIndex: column index for status filtering
   *   - customFilters: Array of { selector: string, columnIndex: number, exactRegex: boolean }
   */
  HiveForest.bindTableFilters = function (options) {
    if (!options || !options.table) return;
    var table = options.table;
    var searchInput = options.searchInput || '#hf-custom-search, #po-custom-search';
    var pageLength = options.pageLength || '#hf-page-length, #po-page-length';
    var resetButton = options.resetButton || '#btn-hf-reset, #btn-reset-filters';
    var statusToggle = options.statusToggle || '#hf-status-toggle, #po-status-toggle';
    var statusCol = typeof options.statusColumnIndex === 'number' ? options.statusColumnIndex : -1;

    // 1. Debounced Search Handler
    var searchTimer = null;
    $(searchInput).off('keyup input').on('keyup input', function () {
      clearTimeout(searchTimer);
      var val = this.value;
      searchTimer = setTimeout(function () {
        table.search(val).draw();
      }, 200);
    });

    // 2. Page Length Handler
    $(pageLength).off('change').on('change', function () {
      var len = parseInt($(this).val(), 10);
      table.page.len(len).draw();
    });

    // 3. Status Segmented Pill Toggle
    if (statusCol >= 0) {
      $(statusToggle).off('click', 'button').on('click', 'button', function () {
        $(this).addClass('active').siblings().removeClass('active');
        var val = $(this).data('value');
        if (val) {
          table.column(statusCol).search('^\\s*' + val + '\\s*$', true, false).draw();
        } else {
          table.column(statusCol).search('').draw();
        }
      });
    }

    // 4. Custom Select Dropdown Filters
    if (options.customFilters && options.customFilters.length) {
      options.customFilters.forEach(function (cf) {
        $(cf.selector).off('change').on('change', function () {
          var val = $(this).val();
          if (val) {
            if (cf.exactRegex) {
              table.column(cf.columnIndex).search('^\\s*' + val + '\\s*$', true, false).draw();
            } else {
              table.column(cf.columnIndex).search(val, false, false).draw();
            }
          } else {
            table.column(cf.columnIndex).search('').draw();
          }
        });
      });
    }

    // 5. Reset All Filters Button
    $(resetButton).off('click').on('click', function () {
      $(searchInput).val('');
      $(pageLength).val('25');
      table.page.len(25);

      if (statusCol >= 0) {
        $(statusToggle + ' button[data-value=""]').addClass('active').siblings().removeClass('active');
      }

      if (options.customFilters && options.customFilters.length) {
        options.customFilters.forEach(function (cf) {
          $(cf.selector).val('').trigger('change');
        });
      }

      table.search('').columns().search('').draw();
    });
  };

  /**
   * Standard SweetAlert2 Delete Confirmation & AJAX Soft-Delete
   * @param {Object} opts
   *   - url: Delete endpoint URL
   *   - title: Modal title (localized)
   *   - text: Modal description (localized)
   *   - confirmText: Confirm button text (localized)
   *   - cancelText: Cancel button text (localized)
   *   - csrfToken: CSRF Token string
   *   - onSuccess: Callback function on successful deletion
   */
  HiveForest.confirmDelete = function (opts) {
    if (typeof Swal === 'undefined') {
      if (confirm((opts.title || 'Delete confirmation') + '\n' + (opts.text || 'Are you sure?'))) {
        $.ajax({
          url: opts.url,
          type: 'POST',
          headers: { 'X-CSRFToken': opts.csrfToken },
          success: function (res) {
            if (typeof opts.onSuccess === 'function') opts.onSuccess(res);
            else window.location.reload();
          },
          error: function () {
            alert('Failed to delete record.');
          }
        });
      }
      return;
    }

    Swal.fire({
      title: opts.title || 'Are you sure?',
      text: opts.text || 'This record will be deleted and archived.',
      icon: 'warning',
      showCancelButton: true,
      confirmButtonColor: '#dc2626',
      cancelButtonColor: '#64748b',
      confirmButtonText: opts.confirmText || 'Yes, delete it!',
      cancelButtonText: opts.cancelText || 'Cancel'
    }).then(function (result) {
      if (result.isConfirmed) {
        $.ajax({
          url: opts.url,
          type: 'POST',
          headers: { 'X-CSRFToken': opts.csrfToken },
          success: function (res) {
            Swal.fire({
              icon: 'success',
              title: res.message || 'Deleted successfully!',
              showConfirmButton: false,
              timer: 1500
            }).then(function () {
              if (typeof opts.onSuccess === 'function') {
                opts.onSuccess(res);
              } else {
                window.location.reload();
              }
            });
          },
          error: function (xhr) {
            var msg = 'Failed to delete record.';
            if (xhr.responseJSON && xhr.responseJSON.message) {
              msg = xhr.responseJSON.message;
            }
            Swal.fire({ icon: 'error', title: 'Error', text: msg });
          }
        });
      }
    });
  };

  window.HiveForest = HiveForest;
})(window, jQuery);
