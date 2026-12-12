init -90 python in uds_panel:
    import re, time
    import renpy.exports as renpy
    @register_section(
        'perf',
        'Производительность',
        description='Частота кадров и время кадра в мс',
        interval=.1,
        expanded=True)
    def perf():
        intervals = frame_intervals()
        if not intervals:
            return panel_text('Ожидание данных о кадрах...')
        recent = intervals[-10:]
        mean = sum(intervals) / float(len(intervals))
        fps = (len(recent) / sum(recent), 1.0 / mean, 1.0 / max(intervals), 1.0 / min(intervals))
        delays = (intervals[-1] * 1000, mean * 1000, min(intervals) * 1000, max(intervals) * 1000)
        rows = ['>   Частота экрана: %.1f Гц' % refresh_rate()]
        for label, cells in (
            ('Значение', [title.rjust(8) for title in ('Текущее', 'Среднее', 'Минимум', 'Максимум')]),
            ('FPS', [perf_colorer(v, width=8) for v in fps]),
            ('Время, мс', [perf_colorer(v, 'delay', width=8) for v in delays]),
        ):
            rows.append('>   %-11s | %s' % (label, ' | '.join(cells)))
        return panel_text('\n'.join(rows))

    @register_section(
        'watch',
        'Наблюдение',
        description='Наблюдение за конкретными объектами',
        interval=.1)
    def watch():
        rows = []
        for expression in list(watches):
            try:
                value = repr(eval(expression, vars(renpy.store)))
                value = safe(value)
            except renpy.game.CONTROL_EXCEPTIONS:
                raise
            except Exception as error:
                value = '{color=#f66}%s: %s{/color}' % (safe(type(error).__name__), safe(error))
            rows.append('>   %s = %s' % (safe(expression, decode=False), value))
        return panel_text('\n'.join(rows) or '    Нет наблюдаемых объектов')

    @register_section(
        'layers',
        'Изображения',
        description='Слои, теги изображений и отображаемые объекты',
        interval=.1)
    def layers():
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
        return panel_text('\n'.join(output) or '    Нет отображаемых объектов')

    @register_section(
        'context',
        'Контекст',
        description='Позиции сценария в активных контекстах',
        interval=.1)
    def context():
        output = ['    Уровень вложенности: %s' % renpy.context_nesting_level()]
        for ctx in renpy.game.contexts:
            if ctx.current is None:
                continue
            try:
                node = renpy.game.script.lookup(ctx.current)
                output.append('>   %s:%s\n    контекст: %s\n    %s' % (
                    safe(node.filename), node.linenumber, safe(ctx.current), safe(node.diff_info())))
            except Exception as error:
                output.append('>   ' + safe(error))
        return panel_text('\n'.join(output))

    @register_section(
        'misc',
        'Прочее',
        description='Прочие данные',
        interval=.1)
    def misc():
        x, y = renpy.get_mouse_pos()
        width = max(1, renpy.config.screen_width)
        height = max(1, renpy.config.screen_height)
        physical_width, physical_height = renpy.get_physical_size()
        return panel_text('>   Мышь: %s, %s (%.2f, %.2f)\n>   Физическое разрешение: %s x %s\n>   С загрузки сценария: %s' % (
            x, y, x / float(width), y / float(height), physical_width, physical_height, format_time(time.time() - started)))

    @register_section(
        'channels',
        'Аудиоканалы',
        description='Звуковые дорожки, очереди и позиция воспроизведения',
        interval=.1)
    def channels():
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
        return panel_text('\n'.join(output) or '    Нет воспроизводимых дорожек')
