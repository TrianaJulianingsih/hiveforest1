// access_matrix.js — client-side search filter for the read-only Access Matrix tree
$(document).ready(function () {
    const $search = $('#access-search');
    const $apps = $('.hf-access-app');

    let searchTimer = null;
    $search.on('keyup', function () {
        clearTimeout(searchTimer);
        const val = this.value;
        searchTimer = setTimeout(() => applyFilter(val), 200);
    });

    function applyFilter(query) {
        const q = query.trim().toLowerCase();

        if (!q) {
            $('.hf-access-menu-row').show();
            $('.hf-access-module').show();
            $apps.show();
            // restore default open state
            $('.hf-access-module, .hf-access-app').each(function () { this.open = true; });
            return;
        }

        $apps.each(function () {
            const $app = $(this);
            let appHasMatch = false;

            $app.find('.hf-access-module').each(function () {
                const $mod = $(this);
                let modHasMatch = false;

                $mod.find('.hf-access-menu-row').each(function () {
                    const $row = $(this);
                    const haystack = ($row.data('search') || '').toString().toLowerCase();
                    const match = haystack.includes(q);
                    $row.toggle(match);
                    if (match) modHasMatch = true;
                });

                const modHaystack = ($mod.data('search') || '').toString().toLowerCase();
                const modSelfMatch = modHaystack.includes(q);
                const show = modHasMatch || modSelfMatch;
                $mod.toggle(show);
                if (show) {
                    $mod.prop('open', true);
                    appHasMatch = true;
                }
            });

            const appHaystack = ($app.data('search') || '').toString().toLowerCase();
            const show = appHasMatch || appHaystack.includes(q);
            $app.toggle(show);
            if (show) $app.prop('open', true);
        });
    }
});
