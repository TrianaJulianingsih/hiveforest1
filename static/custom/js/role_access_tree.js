// role_access_tree.js — Application/Module/Menu checkbox tree on the Role form's
// Access panel (Visily role-management mockup): cascading select, indeterminate
// parents, search, All/Selected filter, expand/collapse all, live counters.
$(document).ready(function () {
    const $tree = $('#access-tree-editor');
    if (!$tree.length) return;

    function setPill($menuCheckbox) {
        const $row = $menuCheckbox.closest('.hf-access-menu-row');
        const $pill = $row.find('[data-role="menu-pill"]');
        const checked = $menuCheckbox.is(':checked');
        $row.toggleClass('checked', checked);
        $pill.toggleClass('active', checked).text(checked ? hfT('Active') : hfT('Inactive'));
    }

    function updateModuleFromMenus($module) {
        const $menuBoxes = $module.find('[data-role="menu-checkbox"]');
        const total = $menuBoxes.length;
        const checked = $menuBoxes.filter(':checked').length;
        const $modBox = $module.find('> summary [data-role="mod-checkbox"]');
        $modBox.prop('checked', total > 0 && checked === total);
        $modBox.prop('indeterminate', checked > 0 && checked < total);
        $module.find('> summary [data-role="mod-count"]').text(`${checked} / ${total}`);
        return { total, checked };
    }

    function updateAppFromChildren($app) {
        let total = 0, checked = 0;
        $app.find('.hf-access-module').each(function () {
            const counts = updateModuleFromMenus($(this));
            total += counts.total;
            checked += counts.checked;
        });
        // ungrouped menus directly under the app (no module)
        $app.find('> .hf-access-app-body > .hf-access-menu-list-ungrouped [data-role="menu-checkbox"]').each(function () {
            total += 1;
            if ($(this).is(':checked')) checked += 1;
        });
        const $appBox = $app.find('> summary [data-role="app-checkbox"]');
        $appBox.prop('checked', total > 0 && checked === total);
        $appBox.prop('indeterminate', checked > 0 && checked < total);
        $app.find('> summary [data-role="app-count"]').text(`${checked} / ${total}`);
        return { total, checked };
    }

    function updateFooterTotals() {
        const $allMenus = $tree.find('[data-role="menu-checkbox"]');
        const total = $allMenus.length;
        const checked = $allMenus.filter(':checked').length;
        $('#access-total-selected').text(checked);
        $('#access-selected-count').text(checked);
        $('#access-summary-pill').text(`${checked} of ${total} items granted`);
    }

    // App checkbox -> cascade to all its modules + menus
    $tree.on('change', '[data-role="app-checkbox"]', function () {
        const checked = this.checked;
        const $app = $(this).closest('.hf-access-app');
        $app.find('[data-role="mod-checkbox"], [data-role="menu-checkbox"]').prop('checked', checked).prop('indeterminate', false);
        $app.find('[data-role="menu-checkbox"]').each(function () { setPill($(this)); });
        updateAppFromChildren($app);
        updateFooterTotals();
    });

    // Module checkbox -> cascade to its menus, then re-derive its app
    $tree.on('change', '[data-role="mod-checkbox"]', function () {
        const checked = this.checked;
        const $module = $(this).closest('.hf-access-module');
        $module.find('[data-role="menu-checkbox"]').prop('checked', checked).each(function () { setPill($(this)); });
        const $app = $(this).closest('.hf-access-app');
        updateAppFromChildren($app);
        updateFooterTotals();
    });

    // Menu checkbox -> re-derive its module and app
    $tree.on('change', '[data-role="menu-checkbox"]', function () {
        setPill($(this));
        const $app = $(this).closest('.hf-access-app');
        updateAppFromChildren($app);
        updateFooterTotals();
    });

    // Expand / collapse all
    $('#access-expand-all').on('click', function () { $tree.find('details').prop('open', true); });
    $('#access-collapse-all').on('click', function () { $tree.find('details').prop('open', false); });

    // All / Selected filter
    let currentFilter = 'all';
    $('#access-tree-filter button').on('click', function () {
        $('#access-tree-filter button').removeClass('active');
        $(this).addClass('active');
        currentFilter = $(this).data('value');
        applyFilters();
    });

    // Search
    let searchTimer = null;
    $('#access-tree-search').on('keyup', function () {
        clearTimeout(searchTimer);
        const val = this.value;
        searchTimer = setTimeout(() => applyFilters(val), 200);
    });

    function applyFilters(query) {
        const q = (query !== undefined ? query : $('#access-tree-search').val() || '').trim().toLowerCase();

        $tree.find('.hf-access-app').each(function () {
            const $app = $(this);
            let appHasVisible = false;

            $app.find('.hf-access-module').each(function () {
                const $module = $(this);
                let modHasVisible = false;

                $module.find('.hf-access-menu-row').each(function () {
                    const $row = $(this);
                    const isChecked = $row.find('[data-role="menu-checkbox"]').is(':checked');
                    const matchesFilter = currentFilter === 'all' || isChecked;
                    const matchesSearch = !q || ($row.data('search') || '').toString().toLowerCase().includes(q);
                    const show = matchesFilter && matchesSearch;
                    $row.toggle(show);
                    if (show) modHasVisible = true;
                });

                const modSelfMatch = !q || ($module.data('search') || '').toString().toLowerCase().includes(q);
                const show = modHasVisible || (modSelfMatch && currentFilter === 'all');
                $module.toggle(show);
                if (show) { $module.prop('open', true); appHasVisible = true; }
            });

            $app.find('> .hf-access-app-body > .hf-access-menu-list-ungrouped .hf-access-menu-row').each(function () {
                const $row = $(this);
                const isChecked = $row.find('[data-role="menu-checkbox"]').is(':checked');
                const matchesFilter = currentFilter === 'all' || isChecked;
                const matchesSearch = !q || ($row.data('search') || '').toString().toLowerCase().includes(q);
                const show = matchesFilter && matchesSearch;
                $row.toggle(show);
                if (show) appHasVisible = true;
            });

            const appSelfMatch = !q || ($app.data('search') || '').toString().toLowerCase().includes(q);
            const showApp = appHasVisible || (appSelfMatch && currentFilter === 'all');
            $app.toggle(showApp);
            if (showApp) $app.prop('open', true);
        });
    }

    // Initialize indeterminate state + counts on load
    $tree.find('.hf-access-app').each(function () { updateAppFromChildren($(this)); });
});
