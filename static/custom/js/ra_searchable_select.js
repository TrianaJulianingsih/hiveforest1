'use strict';
{
    const $ = django.jQuery;
    const base = {theme: 'admin-autocomplete', width: '20em'};

    function init(root) {
        const fresh = (selector) => $(root).find(selector)
            .not('[name*=__prefix__]')
            .not('.select2-hidden-accessible');
        fresh('select.ra-searchable').select2({...base, minimumResultsForSearch: 15});
        fresh('select.ra-searchable-tags').select2({...base, tags: true});
        fresh('select.ra-checklist').select2({...base, width: '40em', closeOnSelect: false, dropdownCssClass: 'ra-checklist'});
    }

    $(function () {
        init(document);
    });

    document.addEventListener('formset:added', function (event) {
        init(event.target);
    });
}