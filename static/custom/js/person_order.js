(function($) {
    $(document).ready(function() {
        function makeSelect2Sortable(selector) {
            var $select = $(selector);
            
            // Reorder options based on the initial selection order
            var initialOrder = $select.attr('data-initial-order');
            if (initialOrder) {
                try {
                    var ids = JSON.parse(initialOrder);
                    if (Array.isArray(ids) && ids.length) {
                        var optionMap = {};
                        $select.find('option').each(function() {
                            optionMap[$(this).val()] = this;
                        });
                        
                        ids.forEach(function(id) {
                            var opt = optionMap[id];
                            if (opt) {
                                $(opt).detach().appendTo($select);
                            }
                        });
                    }
                } catch (e) {
                    console.error("Error parsing initial order for " + selector, e);
                }
            }

            // Customize Select2 templateSelection to show only shortname (part before " | ")
            function customizeTemplate() {
                var select2Instance = $select.data('select2');
                if (select2Instance) {
                    select2Instance.options.options.templateSelection = function(data) {
                        if (!data.text) return data.text;
                        return data.text.split(' | ')[0];
                    };
                    // Trigger a change to re-render the selected choice tag
                    $select.trigger('change');
                }
            }

            $select.on('autocompleteLightInitialize', function() {
                customizeTemplate();
            });

            // Trigger immediately if already initialized
            setTimeout(customizeTemplate, 100);

            // On select event, detach option and append to the end
            $select.on('select2:select', function(e) {
                var id = e.params.data.id;
                var option = $select.find('option[value="' + id + '"]');
                option.detach().appendTo($select);
                $select.trigger('change');
                // Re-apply template customization just in case
                customizeTemplate();
            });
        }

        // Apply order preservation to prefix and suffix fields
        makeSelect2Sortable('#id_prefixes');
        makeSelect2Sortable('#id_suffixes');
    });
})(django.jQuery || jQuery);
