init -110 python in uds_panel:
    import math, re
    import renpy.exports as renpy
    from collections import OrderedDict

    section_registry = OrderedDict()
    base_sections = frozenset()

    def load_panel_settings():
        saved = getattr(renpy.game.persistent, 'uds_panel_settings_v1', None)
        if not isinstance(saved, dict):
            saved = getattr(renpy.game.persistent, 'udm_panel_settings_v1', None)
        return saved if isinstance(saved, dict) else {}

    def restore_section_settings(target, saved=None):
        saved = load_panel_settings() if saved is None else saved
        order = saved.get('order')
        order = list(order) if isinstance(order, (list, tuple)) else []
        disabled = saved.get('disabled')
        expanded = saved.get('expanded')
        target.active = dict((key, value) for key, value in target.active.items() if key in section_registry)
        target.sections = dict((key, value) for key, value in target.sections.items() if key in section_registry)
        for key, section in section_registry.items():
            if key not in target.active:
                enabled = section['enabled']
                if isinstance(disabled, (list, tuple)) and (key in order or key in disabled):
                    enabled = key not in disabled
                target.active[key] = enabled
            if key not in target.sections:
                opened = expanded.get(key) if isinstance(expanded, dict) else None
                target.sections[key] = opened if isinstance(opened, bool) else section['expanded']
        preferred = list(OrderedDict.fromkeys(
            key for key in order + list(section_registry) if isinstance(key, basestring) and key in section_registry))
        version = saved.get('layout_version', 1)
        if isinstance(version, (int, long)) and version < 2 and 'watch' in preferred and 'perf' in preferred:
            preferred.remove('watch')
            preferred.insert(preferred.index('perf') + 1, 'watch')
        current = list(OrderedDict.fromkeys(key for key in target.order if isinstance(key, basestring) and key in section_registry))
        position = len(current)
        for key in reversed(preferred):
            if key in current:
                position = current.index(key)
            else:
                current.insert(position, key)
        target.order = current

    def register_section(section_id, title, description='',
                         interval=.25, enabled=True, expanded=False):
        pattern = r'^[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_.-]+)?\Z'
        if not isinstance(section_id, basestring) or not re.match(pattern, section_id):
            raise ValueError('UDS: section ID must be an identifier or a namespaced ID such as mymod.stats')
        if not isinstance(title, basestring) or not title.strip():
            raise ValueError('UDS: title must be a non-empty string')
        if not isinstance(description, basestring):
            raise TypeError('UDS: description must be text')
        interval = float(interval)
        if math.isnan(interval) or math.isinf(interval) or interval < .01:
            raise ValueError('UDS: interval must be finite and at least 0.01 seconds')
        if any(not isinstance(value, bool) for value in (enabled, expanded)):
            raise TypeError('UDS: expected bool')
        def decorate(provider):
            if not callable(provider):
                raise TypeError('UDS: provider must be callable')
            exists = section_id in section_registry
            if section_id in base_sections:
                raise ValueError('UDS: built-in section cannot be replaced: ' + section_id)
            section_registry[section_id] = dict(provider=provider,
                title=safe(title), description=safe(description), interval=interval,
                enabled=enabled, expanded=expanded, value=None, updated=None)
            if not exists and state is not None:
                restore_section_settings(state)
            refresh_ui()
            return provider

        return decorate
