// console_select.js — one dropdown style for the consoles (Access Console, Organization Management):
// options list with a grey search box and a checkbox on the right (.hf-dd in console_access.css).
// Plain <select>s inside .hf-console become Select2; Select2s built elsewhere (autocomplete fields, organogram) get the same panel.
(function ($) {
    if (!$ || !$.fn.select2) return;
    const t = (s) => (window.hfT ? window.hfT(s) : s);

    $(document).on('select2:open', '.hf-console select', function () {
        const $dd = $('.select2-container--open .select2-dropdown').last().addClass('hf-dd');
        $dd.find('.select2-search__field').attr('placeholder', t('Search'));
    });

    window.hfSelect = function (root) {
        $(root || document).find('select').filter((i, el) => $(el).closest('.hf-console').length).each(function () {
            if ($(this).hasClass('select2-hidden-accessible') || this.multiple
                || this.hasAttribute('data-autocomplete-light-function')  // initialised by django-autocomplete-light
                || $(this).closest('[hidden], .hidden').length) return;  // backing fields of switches/toggles
            // Form fields fill their column; toolbar/filter selects keep their own size
            $(this).select2({ theme: 'bootstrap4', width: $(this).closest('.uf-field, label').length ? '100%' : 'resolve', minimumResultsForSearch: 0 });
        });
    };
    $(function () { window.hfSelect(); });
})(window.jQuery);
