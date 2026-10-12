// detail_tabs.js — tabbed detail pages (.ud-card): tabs, #hash deep links, search and per-panel filter chips.
// Items to filter carry data-search; optional chip filter matches data-kinds (space-separated) against the chip's data-value.
$(document).ready(function () {
    const $search = $('#ud-search');
    const filters = {};  // panel name -> active chip value

    function setHash(name) {
        try { history.replaceState(null, '', '#' + name); } catch (e) { /* non-http preview */ }
    }

    function filterPanel() {
        const q = ($search.val() || '').trim().toLowerCase();
        const $panel = $('.ud-panel:not([hidden])');
        const kind = filters[$panel.data('panel')] || 'all';
        const $items = $panel.find('[data-search]');
        let visible = 0;
        $items.each(function () {
            const kinds = String($(this).attr('data-kinds') || '').split(' ');
            const match = (!q || String($(this).attr('data-search')).toLowerCase().includes(q))
                && (kind === 'all' || kinds.includes(kind));
            this.hidden = !match;
            if (match) visible++;
        });
        $panel.find('.ud-noresult').prop('hidden', !$items.length || visible > 0);
    }

    function showTab(name) {
        const $tab = $(`.ud-tab[data-tab="${name}"]`);
        if (!$tab.length) return false;
        $('.ud-tab').removeClass('active').attr('aria-selected', 'false');
        $tab.addClass('active').attr('aria-selected', 'true');
        $('.ud-panel').each(function () { this.hidden = $(this).data('panel') !== name; });
        $search.attr('placeholder', $(`.ud-panel[data-panel="${name}"]`).data('placeholder'));
        filterPanel();
        return true;
    }

    $('.ud-tab').on('click', function () {
        setHash($(this).data('tab'));
        showTab($(this).data('tab'));
    });
    // Stat cards (and #tab links from list pages) open the matching tab.
    $('[data-tab-link]').on('click', function (e) {
        e.preventDefault();
        setHash($(this).data('tab-link'));
        showTab($(this).data('tab-link'));
        $('.ud-card')[0].scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
    $('.ud-filter').on('click', 'button', function () {
        $(this).addClass('active').siblings().removeClass('active');
        filters[$(this).closest('.ud-panel').data('panel')] = $(this).data('value');
        filterPanel();
    });
    $search.on('input', filterPanel);
    if (!showTab((location.hash || '').slice(1))) showTab($('.ud-tab').first().data('tab'));
});
