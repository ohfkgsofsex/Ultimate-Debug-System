init -100 python in uds_panel:
    import time, re, sys, os, io
    from collections import OrderedDict

    section_keys = ('perf', 'watch', 'layers', 'context', 'misc', 'channels')
    custom_sections = {}
    # Debug expressions belong to this session, not to saves or persistent.
    watches = OrderedDict()

    def add_watch(expression):
        expression = expression.strip()
        if not expression:
            raise ValueError('Укажите Python-выражение для наблюдения.')
        compile(expression, '<UDS watch>', 'eval')
        if expression in watches:
            return False
        watches[expression] = None
        state.sections['watch'] = True
        state.active['watch'] = True
        refresh_ui()
        return True

    def remove_watch(expression=None):
        if expression is None or expression.strip() == '*':
            count = len(watches)
            watches.clear()
            return count
        expression = expression.strip()
        if expression not in watches:
            raise ValueError('Нет такого наблюдения: ' + expression)
        del watches[expression]
        return 1

    def watch_rows():
        rows = []
        for expression in list(watches):
            try:
                value = repr(eval(expression, vars(renpy.store)))
                if not isinstance(value, unicode):
                    value = value.decode('utf-8', 'replace')
                value = safe(value)
            except renpy.game.CONTROL_EXCEPTIONS:
                raise
            except Exception as error:
                value = '{color=#f66}%s: %s{/color}' % (safe(type(error).__name__), safe(error))
            rows.append('>   %s = %s' % (safe(expression), value))
        return '\n' + ('\n'.join(rows) or '>   Пусто.\n    Используйте консоль, чтобы добавить наблюдение.')

    def refresh_ui():
        if not renpy.game.context().init_phase:
            renpy.restart_interaction()

    class PanelState(renpy.python.NoRollback):
        def __init__(self):
            self.enabled = True
            self.minimized = False
            self.actions_expanded = True
            self.sound_restore = None
            self.sections = dict((key, key == 'perf') for key in section_keys)
            self.order = list(section_keys)
            self.active = dict((key, True) for key in section_keys)
            saved = getattr(renpy.game.persistent, 'uds_panel_settings_v1', None)
            if not isinstance(saved, dict):
                saved = getattr(renpy.game.persistent, 'udm_panel_settings_v1', None)
            if isinstance(saved, dict):
                if isinstance(saved.get('enabled'), bool):
                    self.enabled = saved['enabled']
                for key in ('minimized', 'actions_expanded'):
                    if isinstance(saved.get(key), bool):
                        setattr(self, key, saved[key])
                expanded = saved.get('expanded')
                if isinstance(expanded, dict):
                    for key in section_keys:
                        if isinstance(expanded.get(key), bool):
                            self.sections[key] = expanded[key]
                order = saved.get('order')
                if isinstance(order, (list, tuple)):
                    self.order = []
                    for key in list(order) + list(section_keys):
                        if key in section_keys and key not in self.order:
                            self.order.append(key)
                disabled = saved.get('disabled')
                if isinstance(disabled, (list, tuple)):
                    for key in section_keys:
                        self.active[key] = key not in disabled
                # Apply the new default once, including existing installations.
                # Subsequent user ordering in the settings menu stays intact.
                if saved.get('layout_version', 1) < 2:
                    self.order.remove('watch')
                    self.order.insert(self.order.index('perf') + 1, 'watch')

    state = PanelState()
    started = time.time()

    def safe(value, limit=512):
        try:
            value = unicode(value)
        except Exception:
            value = repr(value).decode('utf-8', 'replace')
        if len(value) > limit:
            value = value[:limit] + '...'
        return value.replace('{', '{{')

    def format_time(seconds):
        if seconds is None:
            return '--:--.---'
        millis = int(max(0.0, seconds) * 1000)
        return '%02d:%02d.%03d' % (millis // 60000, millis // 1000 % 60, millis % 1000)

    def progress_bar(current, duration, length=32):
        ratio = max(0.0, min(float(current or 0) / duration, 1.0)) if duration and duration > 0 else 0.0
        filled = int(ratio * length * 2)
        return '\u258c' + '\u2588' * (filled // 2) + ('\u258c' if filled % 2 else '') + ' ' * (length - (filled + 1) // 2) + '\u2590'

    def refresh_rate():
        try:
            return float(renpy.get_refresh_rate() or 60.0)
        except Exception:
            return 60.0

    def perf_colorer(value, metric='fps', width=None):
        width = width or (5 if metric == 'fps' else 8)
        if value <= 0:
            return '{color=#999}%s{/color}' % '...'.rjust(width)
        color = '#c00'
        if metric == 'fps':
            for fraction, candidate in ((.2, '#f33'), (.4, '#f93'), (.6, '#ff3'), (.8, '#3f3')):
                if value >= refresh_rate() * fraction:
                    color = candidate
            number = '%0*.1f' % (width, min(value, 999.9))
        else:
            for threshold, candidate in ((1000, '#f33'), (250, '#f93'), (100, '#ff3'), (50, '#3f3')):
                if value <= threshold:
                    color = candidate
            number = '%0*.3f' % (width, min(value, 9999.999))
        return '{color=%s}%s{/color}' % (color, number)

    class DebugDisplay(renpy.Displayable, renpy.python.NoRollback):
        INFO = {
            'perf': ('Производительность', 'Частота кадров и время кадра в мс'),
            'perfSmall': ('Производительность', 'Частота кадров и время кадра в мс'),
            'context': ('Контекст', 'Позиции сценария в активных контекстах'),
            'layers': ('Изображения', 'Слои, теги изображений и отображаемые объекты'),
            'misc': ('Прочее', 'Координаты мыши и время с загрузки сценария'),
            'channels': ('Аудиоканалы', 'Звуковые дорожки, очереди и позиция воспроизведения'),
            'watch': ('Наблюдение', 'Python-выражения из команды watch; обновление каждые 0,1 с'),
        }

        def __init__(self, section, enabled=True):
            super(DebugDisplay, self).__init__()
            self.section = section
            self.enabled = enabled

        def render(self, width, height, st, at):
            key = 'perf' if self.section == 'perfSmall' else self.section
            if not state.enabled or not state.active.get(key, False):
                return renpy.Render(0, 0)
            if self.enabled:
                custom = custom_sections.get(self.section)
                renpy.redraw(self, custom['interval'] if custom else .1)
                if custom:
                    now = time.time()
                    if custom['updated'] is None or now - custom['updated'] >= custom['interval']:
                        try:
                            custom['value'] = safe(custom['provider']())
                        except Exception as error:
                            custom['value'] = 'Недоступно: ' + safe(error)
                        custom['updated'] = now
                    value = '\n    ' + custom['value']
                else:
                    try:
                        value = getattr(self, self.section)()
                    except Exception as error:
                        value = '\n    Недоступно: ' + safe(error)
            else:
                value = '...'
            if self.section != 'perfSmall':
                value = self.INFO[self.section][0] + ': ' + value
            return renpy.render(renpy.text.text.Text(value, style='uds_panel_text', substitute=False), width, height, st, at)

        def intervals(self):
            frames = list(getattr(renpy.display.interface, 'frame_times', ()))
            return [b - a for a, b in zip(frames, frames[1:]) if b > a]

        def watch(self):
            return watch_rows()

        def perf(self):
            intervals = self.intervals()
            if not intervals:
                return 'Ожидание данных о кадрах...'
            recent = intervals[-10:]
            mean = sum(intervals) / float(len(intervals))
            fps = (len(recent) / sum(recent), 1.0 / mean, 1.0 / max(intervals), 1.0 / min(intervals))
            delays = (intervals[-1] * 1000, mean * 1000, min(intervals) * 1000, max(intervals) * 1000)
            rows = ['\n>   Частота экрана: %.1f Гц' % refresh_rate()]
            for label, cells in (
                ('Значение', [title.rjust(8) for title in ('Текущее', 'Среднее', 'Минимум', 'Максимум')]),
                ('FPS', [perf_colorer(v, width=8) for v in fps]),
                ('Время, мс', [perf_colorer(v, 'delay', width=8) for v in delays]),
            ):
                rows.append('>   %-11s | %s' % (label, ' | '.join(cells)))
            return '\n'.join(rows)

        def perfSmall(self):
            intervals = self.intervals()[-10:]
            if not intervals:
                return 'Ожидание данных о кадрах...'
            return '%s FPS, %s мс' % (perf_colorer(len(intervals) / sum(intervals)), perf_colorer(intervals[-1] * 1000, 'delay'))

        def context(self):
            output = ['\n    Уровень вложенности: %s' % renpy.context_nesting_level()]
            for ctx in renpy.game.contexts:
                if ctx.current is None:
                    continue
                try:
                    node = renpy.game.script.lookup(ctx.current)
                    output.append('>   %s:%s\n    контекст: %s\n    %s' % (
                        safe(node.filename), node.linenumber, safe(ctx.current), safe(node.diff_info())))
                except Exception as error:
                    output.append('>   ' + safe(error))
            return '\n'.join(output)

        def layers(self):
            output = []
            for layer in renpy.config.layers + renpy.config.top_layers:
                rows = []
                for tag, zorder in renpy.get_zorder_list(layer):
                    attributes = renpy.get_attributes(tag, layer) or ()
                    name = ' '.join([tag] + list(attributes))
                    image = renpy.get_registered_image(name)
                    screen = renpy.get_screen(tag, layer)
                    detail = ''
                    if isinstance(screen, renpy.display.screen.ScreenDisplayable):
                        detail = ' (экран)'
                    elif image is not None:
                        detail = ' (%s)' % safe(image.__class__.__name__)
                        if hasattr(image, 'filename'):
                            detail += ' ' + safe(image.filename)
                        elif hasattr(image, 'color'):
                            detail += ' ' + safe(image.color)
                        elif hasattr(image, 'raw_child'):
                            detail += ' содержимое: ' + safe(image.raw_child)
                        elif hasattr(image, 'text'):
                            detail += ' текст: ' + safe(image.text)
                    rows.append('>>  %s: %s%s' % (zorder, safe(name), detail))
                if rows:
                    output.append('>   %s:\n%s' % (safe(layer), '\n'.join(rows)))
            return '\n' + ('\n'.join(output) or '    Нет отображаемых объектов')

        def persistents(self):
            preferences = renpy.game.preferences
            rows = []
            mixers = available_mixers()
            for mixer, label in (('music', 'Музыка'), ('sfx', 'Звуки'), ('voice', 'Фоновые шумы')):
                if mixer not in mixers:
                    continue
                try:
                    rows.append('>   Громкость: %s = %.2f' % (label, preferences.get_volume(mixer)))
                except (AttributeError, KeyError):
                    pass
            for name, label in (
                ('text_cps', 'Скорость текста'),
                ('afm_time', 'Задержка автоперехода'),
                ('afm_enable', 'Автопереход'),
                ('fullscreen', 'Полный экран'),
                ('skip_unseen', 'Пропуск непрочитанного'),
            ):
                value = getattr(preferences, name, None)
                if isinstance(value, bool):
                    value = '[✓]' if value else '[X]'
                elif value is None:
                    value = '-'
                rows.append('>   %s = %s' % (label, safe(value)))
            return '\n' + '\n'.join(rows)

        def misc(self):
            x, y = renpy.get_mouse_pos()
            width = max(1, renpy.config.screen_width)
            height = max(1, renpy.config.screen_height)
            physical_width, physical_height = renpy.get_physical_size()
            return '\n>   Мышь: %s, %s (%.2f, %.2f)\n>   Физическое разрешение: %s x %s\n>   С загрузки сценария: %s' % (
                x, y, x / float(width), y / float(height), physical_width, physical_height, format_time(time.time() - started))

        def channels(self):
            output = []
            registry = renpy.audio.audio.channels
            for name in sorted(list(registry), key=unicode):
                if not isinstance(name, basestring):
                    continue
                track = renpy.music.get_playing(name)
                if not track:
                    continue
                try:
                    position = renpy.music.get_pos(name)
                    duration = renpy.music.get_duration(name)
                    silence = re.search(r'<silence\s+(\d+(?:\.\d+)?)>', track)
                    if silence:
                        duration = float(silence.group(1))
                    row = '>   %s%s:\n    %s\n    %s / %s' % (
                        safe(name), ' (пауза)' if renpy.music.get_pause(name) else '',
                        safe(track), format_time(position), format_time(duration))
                    if duration and duration > 0:
                        row += '\n    ' + progress_bar(position, duration)
                    queue = list(getattr(registry[name], 'queue', ()))
                    for entry in queue:
                        filename = getattr(entry, 'filename', None)
                        if filename and filename != track:
                            row += '\n>>  ' + safe(filename)
                    output.append(row)
                except Exception as error:
                    output.append('>   %s: %s\n    %s' % (safe(name), safe(track), safe(error)))
            return '\n' + ('\n'.join(output) or '    Нет воспроизводимых дорожек')

    def toggle_minimized():
        state.minimized = not state.minimized
        save_settings()
        renpy.restart_interaction()

    def toggle_section(section):
        state.sections[section] = not state.sections[section]
        save_settings()
        renpy.restart_interaction()

    def toggle_actions():
        state.actions_expanded = not state.actions_expanded
        save_settings()
        renpy.restart_interaction()

    def save_settings():
        renpy.game.persistent.uds_panel_settings_v1 = dict(
            layout_version=2,
            enabled=state.enabled, order=list(state.order),
            minimized=state.minimized, actions_expanded=state.actions_expanded,
            expanded=dict(state.sections),
            disabled=[key for key in section_keys if not state.active[key]])

    def cleanup_section_settings():
        state.order = [key for key in state.order if key in section_keys]
        state.active = dict((key, state.active[key]) for key in section_keys)
        state.sections = dict((key, state.sections[key]) for key in section_keys)
        save_settings()

    def set_enabled(value):
        state.enabled = bool(value)
        save_settings()
        show_panel()
        renpy.restart_interaction()

    def active_sections():
        return [key for key in state.order if state.active[key]]

    def toggle_active(section):
        if section not in section_keys:
            return
        state.active[section] = not state.active[section]
        save_settings()
        renpy.restart_interaction()

    def move_section(section, direction):
        if section not in state.order or direction not in (-1, 1):
            return
        index = state.order.index(section)
        target = index + direction
        if not 0 <= target < len(state.order):
            return
        state.order[index], state.order[target] = state.order[target], state.order[index]
        save_settings()
        renpy.restart_interaction()

    def reset_settings():
        state.enabled = True
        state.minimized = False
        state.actions_expanded = True
        state.order = list(section_keys)
        state.active = dict((key, True) for key in section_keys)
        state.sections = dict((key, key == 'perf') for key in section_keys)
        save_settings()
        show_panel()
        renpy.restart_interaction()

    def toggle_autoreload():
        renpy.set_autoreload(not renpy.get_autoreload())
        renpy.restart_interaction()

    def set_window_1080p():
        renpy.set_physical_size((1920, 1080))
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
            # Also allow unmuting after a restart with all mixers muted.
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

    def screenshot_action():
        # A non-None return from Function would dismiss the current interaction.
        screenshot_without_panel()

    def current_source_location():
        # Prefer gameplay beneath menus. If there is no gameplay (main menu),
        # use the active engine statement, never the UDS menu itself.
        engine = []
        for context in reversed(renpy.game.contexts):
            node = renpy.game.script.namemap.get(context.current)
            if node is None:
                continue
            path = node.filename.replace('\\', '/')
            if 'ultimate_debug_system/' in path:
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
                # Absolute AST paths can point into either game or common.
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
                    # Preserve support for game sources inside RPA archives.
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

    def copy_line_action():
        copy_source_line()

    def show_panel():
        if not state.enabled:
            renpy.hide_screen('uds_panel_overlay', layer='uds_panel_layer')
        elif renpy.get_screen('uds_panel_overlay', layer='uds_panel_layer') is None:
            renpy.show_screen('uds_panel_overlay', _layer='uds_panel_layer')

init 999 python in uds_panel:
    if cleanup_section_settings not in renpy.game.post_init:
        renpy.game.post_init.append(cleanup_section_settings)
    if 'uds_panel_layer' not in renpy.config.top_layers:
        renpy.config.top_layers.append('uds_panel_layer')
    if show_panel not in renpy.config.interact_callbacks:
        renpy.config.interact_callbacks.append(show_panel)
    renpy.store.mods['uds_panel_mod_menu'] = '{font=ultimate_debug_system/assets/cga.ttf}{size=24}[[Ultimate Debug System] Настройки{/size}{/font}'

style uds_panel_text is default:
    font 'ultimate_debug_system/assets/cga.ttf'
    size 8
    color '#fff'
    outlines []
    line_spacing 0
style uds_panel_button is default:
    padding (0, 0)
    margin (0, 0)
    background Solid('#fff')
    hover_background Solid('#999')
    hover_sound 'ultimate_debug_system/assets/hover.mp3'
    activate_sound 'ultimate_debug_system/assets/activate.mp3'
    keyboard_focus False
style uds_panel_button_text is uds_panel_text:
    color '#000'
style uds_panel_frame is default:
    padding (8, 8)
    margin (0, 0)
    background Solid('#0009')
style uds_panel_hbox is default:
    spacing 8
style uds_panel_vbox is default:
    spacing 0
style uds_panel_viewport is default:
    xfill False
    yfill False

screen uds_panel_overlay():
    layer 'uds_panel_layer'
    zorder 10000
    style_prefix 'uds_panel'
    default uds_tooltip = None
    frame:
        align (0.0, 0.0)
        xmaximum config.screen_width
        vbox:
            hbox:
                textbutton ('+' if uds_panel.state.minimized else '-'):
                    action Function(uds_panel.toggle_minimized)
                    hovered SetScreenVariable('uds_tooltip', 'Свернуть или развернуть панель.')
                    unhovered SetScreenVariable('uds_tooltip', None)
                text 'UDS - Панель'
                textbutton 'Консоль':
                    action Show('uds_console')
                    tooltip 'Открыть командную консоль UDS.'
                use uds_panel_controls()
                if uds_panel.state.minimized and uds_panel.state.active['perf']:
                    add uds_panel.DebugDisplay('perfSmall')
            if not uds_panel.state.minimized:
                text (uds_tooltip or GetTooltip() or 'Наведите курсор на кнопку для подсказки.') substitute False
                viewport:
                    ymaximum max(32, config.screen_height - 64)
                    xmaximum max(32, config.screen_width - 16)
                    mousewheel True
                    draggable True
                    vbox:
                        for uds_section in uds_panel.active_sections():
                            hbox:
                                textbutton ('-' if uds_panel.state.sections[uds_section] else '+'):
                                    action Function(uds_panel.toggle_section, uds_section)
                                    hovered SetScreenVariable('uds_tooltip', uds_panel.DebugDisplay.INFO[uds_section][1])
                                    unhovered SetScreenVariable('uds_tooltip', None)
                                add uds_panel.DebugDisplay(uds_section, uds_panel.state.sections[uds_section])

screen uds_panel_controls():
    style_prefix 'uds_panel'
    hbox:
        textbutton '[[R]':
            action Function(renpy.reload_script)
            tooltip 'Перезагрузить все скрипты.'
        textbutton ('[[АВТО]' if renpy.get_autoreload() else '[[РУЧН]'):
            action Function(uds_panel.toggle_autoreload)
            tooltip 'Переключить автоперезагрузку при обновлении файлов.'
