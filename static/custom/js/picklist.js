// picklist.js — searchable checklist tables (.uf-picklist[data-picklist]) used on the Group/Role forms and popups.
// Fires "picklist:change" on the list after any tick, so pages can refresh their own counters.
// window.initPicklist(el) wires up a list added later (e.g. inside a SweetAlert popup).
(function () {
    function initPicklist(el) {
        const $list = $(el);
        if ($list.data('picklist-ready')) return;
        $list.data('picklist-ready', true);
        const rows = () => $list.find('.uf-picklist-row');
        const visibleRows = () => rows().filter(function () { return !this.hidden; });
        let mode = 'all';

        function syncState() {
            rows().each(function () {
                $(this).toggleClass('checked', $(this).find('input').prop('checked'));
            });
            $list.find('.uf-picklist-count').text(rows().filter('.checked').length);
            const $vis = visibleRows();
            const nChecked = $vis.filter('.checked').length;
            const all = $list.find('.uf-picklist-all')[0];
            if (all) {
                all.checked = $vis.length > 0 && nChecked === $vis.length;
                all.indeterminate = nChecked > 0 && nChecked < $vis.length;
            }
        }

        function applyFilter() {
            const q = ($list.find('.uf-picklist-search').val() || '').trim().toLowerCase();
            rows().each(function () {
                const match = (!q || String($(this).attr('data-search')).toLowerCase().includes(q))
                    && (mode === 'all' || $(this).hasClass('checked'));
                this.hidden = !match;
            });
            $list.find('.uf-picklist-noresult').prop('hidden', !rows().length || visibleRows().length > 0);
            syncState();
        }

        $list.on('change', '.uf-picklist-row input', function () {
            syncState();
            $list.trigger('picklist:change');
        });
        $list.on('input', '.uf-picklist-search', applyFilter);
        $list.on('change', '.uf-picklist-all', function () {
            visibleRows().find('input').prop('checked', this.checked);
            syncState();
            $list.trigger('picklist:change');
        });
        $list.on('click', '.uf-picklist-filter button', function () {
            $(this).addClass('active').siblings().removeClass('active');
            mode = $(this).data('value');
            applyFilter();
        });
        applyFilter();
    }

    window.initPicklist = initPicklist;
    $(document).ready(function () {
        $('.uf-picklist[data-picklist]').each(function () { initPicklist(this); });
    });
})();
