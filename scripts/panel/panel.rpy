init -100 python in uds_panel:
    import time, os, io
    import renpy.exports as renpy

    state = None

    def refresh_ui():
        if not renpy.game.context().init_phase:
            renpy.restart_interaction()

    class PanelState(renpy.python.NoRollback):
        def __init__(self):
            self.enabled = True
            self.minimized = False
            self.actions_expanded = True
            self.sound_restore = None
            self.sections = {}
            self.order = []
            self.active = {}
            saved = load_panel_settings()
            for key in ('enabled', 'minimized', 'actions_expanded'):
                if isinstance(saved.get(key), bool):
                    setattr(self, key, saved[key])
            restore_section_settings(self, saved)

    def toggle_minimized():
        state.minimized = not state.minimized
        save_settings()
        renpy.restart_interaction()

    def save_settings():
        renpy.game.persistent.uds_panel_settings_v1 = dict(
            layout_version=2,
            enabled=state.enabled, order=list(state.order),
            minimized=state.minimized, actions_expanded=state.actions_expanded,
            expanded=dict(state.sections),
            disabled=[key for key in section_registry if not state.active[key]])

    def set_enabled(value):
        state.enabled = bool(value)
        save_settings()
        show_panel()
        renpy.restart_interaction()

    def reset_settings():
        state.enabled = True
        state.minimized = False
        state.actions_expanded = True
        state.order = []
        state.active = {}
        state.sections = {}
        restore_section_settings(state, {})
        save_settings()
        show_panel()
        renpy.restart_interaction()

    def toggle_autoreload():
        renpy.set_autoreload(not renpy.get_autoreload())
        renpy.restart_interaction()

    def available_mixers():
        preferences = renpy.game.preferences
        return sorted(set(mixer for mixer in preferences.get_all_mixers()
            if isinstance(mixer, basestring) and mixer
            and mixer in preferences.volumes and mixer in preferences.mute))

    def sound_is_muted():
        preferences = renpy.game.preferences
        mixers = available_mixers()
        return bool(mixers) and all(preferences.mute.get(m, False) for m in mixers)

    def toggle_sound():
        preferences = renpy.game.preferences
        mixers = available_mixers()
        if not mixers:
            raise ValueError('Нет доступных микшеров.')
        if state.sound_restore is not None:
            for mixer in mixers:
                if mixer in state.sound_restore:
                    preferences.mute[mixer] = state.sound_restore[mixer]
            state.sound_restore = None
        elif sound_is_muted():
            for mixer in mixers:
                preferences.mute[mixer] = False
        else:
            state.sound_restore = dict((m, preferences.mute.get(m, False)) for m in mixers)
            for mixer in mixers:
                preferences.mute[mixer] = True
        refresh_ui()

    def capture_without_panel():
        scene = renpy.game.context().scene_lists
        root = renpy.display.layout.MultiBox(layout='fixed')
        seen = set()
        for layer in renpy.config.layers + renpy.config.top_layers:
            if layer == 'uds_panel_layer' or layer in seen:
                continue
            seen.add(layer)
            properties = renpy.game.interface.layer_properties.get(layer, {})
            widget = scene.make_layer(layer, properties)
            root.add(scene.transform_layer(layer, widget))
        render = renpy.render(root, renpy.config.screen_width, renpy.config.screen_height, 0, 0)
        return renpy.display.draw.screenshot(render)

    def screenshot_without_panel(filename=None, raise_errors=False):
        try:
            surface = capture_without_panel()
            with io.BytesIO() as data:
                renpy.display.module.save_png(surface, data, 0)
                png = data.getvalue()
            if filename is None:
                stamp = time.strftime('%Y%m%d_%H%M%S')
                index = 1
                while True:
                    candidate = os.path.join(renpy.config.basedir, 'uds_shot_%s_%03d.png' % (stamp, index))
                    try:
                        descriptor = os.open(candidate, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, 'O_BINARY', 0))
                        filename = candidate
                        break
                    except OSError as error:
                        if error.errno != 17:
                            raise
                        index += 1
            else:
                descriptor = os.open(filename, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, 'O_BINARY', 0))
            with os.fdopen(descriptor, 'wb') as output:
                output.write(png)
            return filename
        except Exception as error:
            if raise_errors:
                raise IOError('Не удалось сохранить скриншот:\n' + unicode(error))
            return None

    def current_source_location():
        engine = []
        for context in reversed(renpy.game.contexts):
            node = renpy.game.script.namemap.get(context.current)
            if node is None:
                continue
            path = node.filename.replace('\\', '/')
            if 'Ultimate-Debug-System/' in path:
                continue
            if path.startswith('renpy/') or '/renpy/common/' in path:
                engine.append((node.filename, node.linenumber))
                continue
            return node.filename, node.linenumber
        if engine:
            return engine[0]
        raise ValueError('Нет активной строки сценария.')

    def read_source_line(filename, line):
        path = filename.replace('\\', '/')
        try:
            if os.path.isabs(path):
                with open(path, 'rb') as source:
                    data = source.read()
            else:
                if path.startswith('renpy/common/'):
                    path = path[len('renpy/common/'):]
                    physical = os.path.join(renpy.config.commondir or '', path)
                    if os.path.isfile(physical):
                        with open(physical, 'rb') as source:
                            data = source.read()
                    else:
                        with renpy.file(path) as source:
                            data = source.read()
                else:
                    if path.startswith('game/'):
                        path = path[5:]
                    with renpy.file(path) as source:
                        data = source.read()
        except IOError:
            raise ValueError('Исходник "%s" недоступен. Возможно, в сборке оставлен только скомпилированный сценарий.' % filename)
        lines = data.decode('utf-8').lstrip('\ufeff').splitlines()
        if not 1 <= line <= len(lines):
            raise ValueError('Строка %s недоступна в исходнике "%s".' % (line, filename))
        return '%s:%d\n%s' % (filename, line, lines[line - 1])

    def current_source_line():
        return read_source_line(*current_source_location())

    def copy_source_line(raise_errors=False):
        try:
            text = current_source_line()
            pygame = renpy.display.core.pygame
            pygame.scrap.put(pygame.SCRAP_TEXT, text.encode('utf-8'))
            return text
        except Exception as error:
            if raise_errors:
                raise
            return None

    def show_panel():
        if not state.enabled:
            renpy.hide_screen('uds_panel_overlay', layer='uds_panel_layer')
        elif renpy.get_screen('uds_panel_overlay', layer='uds_panel_layer') is None:
            renpy.show_screen('uds_panel_overlay', _layer='uds_panel_layer')
