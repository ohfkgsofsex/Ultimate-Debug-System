# Public API v1. Runtime callbacks and registries never go into persistent.
init -90 python in uds_api:
    import re
    import math
    from renpy.store import uds_panel as _panel

    API_VERSION = (1, 1)

    def register_command(aliases, description, arguments=(), optional=0):
        """Return a console command decorator; register during init 0+."""
        # The console initializes after this API store (at init -80).
        from renpy.store import uds_console
        return uds_console.console.register(aliases, description, arguments, optional)

    def _boolean(value):
        if not isinstance(value, bool):
            raise TypeError('UDS: expected bool')
        return value

    def register_section(section_id, title, provider, description='',
                         interval=.25, enabled=True, expanded=False, replace=False):
        """Register a synchronous, read-only text provider, normally in init 0+."""
        if not isinstance(section_id, basestring) or not re.match(
                r'^[A-Za-z][A-Za-z0-9_]*\.[A-Za-z0-9_.-]+$', section_id):
            raise ValueError('UDS: use a namespaced ID such as mymod.stats')
        if not callable(provider):
            raise TypeError('UDS: provider must be callable')
        if not isinstance(title, basestring) or not title.strip():
            raise ValueError('UDS: title must be a non-empty string')
        interval = float(interval)
        if math.isnan(interval) or math.isinf(interval) or interval < .1:
            raise ValueError('UDS: interval must be finite and at least 0.1 seconds')
        _boolean(enabled)
        _boolean(expanded)
        _boolean(replace)
        exists = section_id in _panel.custom_sections
        if exists and not replace:
            raise ValueError('UDS: section already registered: ' + section_id)
        _panel.custom_sections[section_id] = dict(provider=provider,
            interval=interval, value='', updated=None)
        _panel.DebugDisplay.INFO[section_id] = (_panel.safe(title), _panel.safe(description))
        if not exists:
            _panel.section_keys += (section_id,)
            state = _panel.state
            state.order.append(section_id)
            state.active[section_id] = enabled
            state.sections[section_id] = expanded
            saved = getattr(renpy.game.persistent, 'uds_panel_settings_v1', None)
            if not isinstance(saved, dict):
                saved = getattr(renpy.game.persistent, 'udm_panel_settings_v1', None)
            if isinstance(saved, dict):
                disabled = saved.get('disabled')
                known = section_id in saved.get('order', ()) if isinstance(saved.get('order'), (list, tuple)) else False
                if known and isinstance(disabled, (list, tuple)):
                    state.active[section_id] = section_id not in disabled
                opened = saved.get('expanded')
                if isinstance(opened, dict) and isinstance(opened.get(section_id), bool):
                    state.sections[section_id] = opened[section_id]
                order = saved.get('order')
                if isinstance(order, (list, tuple)):
                    restored = []
                    for key in list(order) + state.order:
                        if key in state.order and key not in restored:
                            restored.append(key)
                    state.order = restored
        _panel.refresh_ui()
        return section_id


# Compatibility with mods written for Ultimate Debug Menu.
init -89 python in udm_api:
    from store.uds_api import API_VERSION, register_section, register_command
