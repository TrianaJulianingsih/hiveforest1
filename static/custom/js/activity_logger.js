/**
 * HiveForest Activity & Click Logger
 * Tracks user interactions, menu navigation, button actions, and UI events.
 * Uses asynchronous, non-blocking telemetry (sendBeacon / fetch).
 */
(function () {
    'use strict';

    // Logging endpoint
    const LOG_ENDPOINT = '/base/log-click/';
    let lastLoggedEvent = { time: 0, text: '', url: '' };

    function getCsrfToken() {
        if (typeof csrftoken !== 'undefined' && csrftoken) return csrftoken;
        const meta = document.querySelector('meta[name="csrf-token"]');
        if (meta && meta.content) return meta.content;
        const match = document.cookie.match(/csrftoken=([^;]+)/);
        return match ? match[1] : '';
    }

    function sendLog(payload) {
        try {
            payload.current_url = window.location.href;
            payload.timestamp = new Date().toISOString();

            const jsonStr = JSON.stringify(payload);
            const token = getCsrfToken();

            if (navigator.sendBeacon) {
                const blob = new Blob([jsonStr], { type: 'application/json' });
                navigator.sendBeacon(LOG_ENDPOINT, blob);
            } else {
                fetch(LOG_ENDPOINT, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': token,
                        'X-Requested-With': 'XMLHttpRequest'
                    },
                    body: jsonStr,
                    keepalive: true
                }).catch(function () {});
            }
        } catch (e) {
            // Fail silently to never disrupt UI
        }
    }

    function extractElementDetails(el) {
        if (!el || el === document.body || el === document.documentElement) return null;

        // Find nearest interactive ancestor (a, button, input[type=submit], [role=button], .btn, .nav-link)
        const target = el.closest('a, button, input[type="submit"], input[type="button"], .btn, .nav-link, .dropdown-item, .page-link, [data-action], [data-toggle], [data-target]');
        if (!target) return null;

        const tagName = target.tagName.toUpperCase();
        const text = (target.innerText || target.value || target.getAttribute('title') || target.getAttribute('aria-label') || '').trim().replace(/\s+/g, ' ');
        const id = target.id || '';
        const href = target.getAttribute('href') || '';
        const className = target.className || '';
        const dataAction = target.getAttribute('data-action') || '';

        // Ignore pure anchors with '#' or javascript:void(0) without text/id
        if (tagName === 'A' && (!href || href === '#' || href.startsWith('javascript:')) && !text && !id && !dataAction) {
            return null;
        }

        // Determine feature/description
        let feature = text || id || dataAction || (tagName + (className ? '.' + className.split(' ')[0] : ''));
        if (feature.length > 80) feature = feature.substring(0, 80) + '...';

        // Infer module from URL
        let module = 'UI';
        const url = window.location.pathname;
        const apps = ['regulatory', 'supplychain', 'sales', 'crm', 'bom', 'cms', 'finance', 'humancapital', 'performance', 'base', 'admin', 'users'];
        for (let i = 0; i < apps.length; i++) {
            if (url.includes('/' + apps[i] + '/')) {
                module = apps[i].toUpperCase();
                break;
            }
        }

        return {
            element_tag: tagName,
            element_id: id,
            element_text: text,
            element_class: className,
            target_url: href,
            module: module,
            feature: feature,
            description: `User clicked [${tagName}] "${text || id || href || 'element'}"`,
            metadata: {
                tag: tagName,
                id: id,
                classes: className,
                data_action: dataAction,
                href: href
            }
        };
    }

    function initLogger() {
        document.addEventListener('click', function (e) {
            try {
                const details = extractElementDetails(e.target);
                if (!details) return;

                // Debounce rapid repeated clicks within 400ms on same target
                const now = Date.now();
                if (details.element_text === lastLoggedEvent.text && (now - lastLoggedEvent.time) < 400) {
                    return;
                }
                lastLoggedEvent = { time: now, text: details.element_text, url: details.target_url };

                sendLog(details);
            } catch (err) {
                // Safeguard against any event handling exceptions
            }
        }, true);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initLogger);
    } else {
        initLogger();
    }
})();
