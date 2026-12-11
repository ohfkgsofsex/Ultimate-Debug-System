init -70 python in uds_console:
    @console.register(('exec',), 'Выполнить Python-код в Store игры. Весь текст после exec передаётся как код, без внешних кавычек. Для вывода используйте print.', (unicode,))
    def exec_command(code):
        renpy.python.py_exec(code)
        return 'Код выполнен.'

    @console.register(('watch',), 'Следить за Python-выражением в разделе «Наблюдение». Выражение с пробелами заключайте в кавычки.', (unicode,))
    def watch_command(expression):
        added = uds_panel.add_watch(expression)
        return ('Добавлено наблюдение: ' if added else 'Уже отслеживается: ') + expression.strip()

    @console.register(('unwatch',), 'Удалить наблюдение по выражению. Без аргумента или с * — удалить все наблюдения.', (unicode,), 1)
    def unwatch_command(expression=None):
        count = uds_panel.remove_watch(expression)
        return 'Удалено наблюдений: %d.' % count

    @console.register(('help', 'h'), 'Выводит список доступных команд или справку о конкретной команде.', (unicode,), 1)
    def help_command(name=None):
        parts = []
        if name is not None:
            command = console.commands.get(name.lower())
            if command is None:
                raise ValueError('Команда не найдена: ' + name)
            commands = [command]
        else:
            parts.append(('Список доступных команд консоли:\n', 'success'))
            commands = sorted(set(console.commands.values()), key=lambda item: item[0][0])
        for item in commands:
            parts.append((console.syntax(item) + '\n', 'command'))
            parts.append(('  ' + item[1] + '\n', 'info'))
            if len(item[0]) > 1:
                parts.append(('  Псевдонимы: ' + ', '.join(item[0][1:]) + '\n', 'path'))
        if not name:
            parts.append(('<...> — обязательный аргумент; [...] — необязательный.\nint — целое число, float — число с плавующей точкой, str — текст, boolean — выкл./вкл.', 'warning'))
        return Message(*parts)

    @console.register(('reload', 'rld'), 'Перезагружает скрипты.')
    def reload_command():
        renpy.reload_script()

    @console.register(('mainmenu',), 'Возвращает игрока в главное меню.')
    def mainmenu_command():
        renpy.full_restart(transition=None)

    @console.register(('quit',), 'Выключает игру.')
    def quit_command():
        renpy.quit()

    @console.register(('forcequit','ragequit','fuckit','vpizdu'), 'Завершает процесс игры.')
    def forcequit_command():
        uds_panel.os._exit(0)

    @console.register(('clear', 'cls'), 'Очищает вывод консоли.')
    def clear_command():
        console.output[:] = []
        console.revision += 1

    @console.register(('loglimit',), 'Показывает или задаёт лимит строк (1–2000).', (int,), 1)
    def loglimit_command(count=None):
        if count is not None:
            console.set_output_limit(count)
        return 'Лимит строк: %d.' % console.output_limit

    @console.register(('autoreload',), 'Выводит состояние автоматической перезагрузки скриптов или изменяет его.', (boolean,), 1)
    def autoreload_command(value=None):
        if value is not None:
            renpy.set_autoreload(value)
        return 'Автоперезагрузка: ' + ('вкл.' if renpy.get_autoreload() else 'выкл.')

    @console.register(('windowsize',), 'Выводит текущий размер окна или изменяет его.', (int, int), 2)
    def window_command(width=None, height=None):
        if width is None and height is None:
            return 'Размер окна: %d×%d' % renpy.get_physical_size()
        if width is None or height is None:
            raise ValueError('Неверное количество аргументов: укажите ширину и высоту вместе.')
        if not (320 <= width <= 16384 and 240 <= height <= 16384):
            raise ValueError('Размер окна: от 320x240 до 16384x16384.')
        if not renpy.get_renderer_info().get('resizable', False):
            raise ValueError('Текущий режим отрисовки не поддерживает изменение размера окна.')
        preferences = renpy.game.preferences
        previous = preferences.fullscreen, preferences.physical_size
        try:
            preferences.fullscreen = False
            renpy.set_physical_size((width, height))
        except Exception:
            preferences.fullscreen, preferences.physical_size = previous
            raise
        return 'Размер окна: %dx%d' % (width, height)

    @console.register(('pause',), 'Приостанавливает воспроизведение на указанном или на всех активных каналах.', (unicode,), 1)
    def pause_command(channel=None, paused=True):
        registry = renpy.audio.audio.channels
        if channel is not None and channel not in registry:
            raise ValueError('Канал не найден: ' + channel)
        if channel is not None and not renpy.music.get_playing(channel):
            raise ValueError('Канал "%s" сейчас ничего не воспроизводит.' % channel)
        names = [channel] if channel is not None else [name for name in registry
            if isinstance(name, basestring) and not name.startswith('audio') and renpy.music.get_playing(name)]
        if not names:
            raise ValueError('Нет активных аудиоканалов для этой команды.')
        previous = dict((name, renpy.music.get_pause(name)) for name in names)
        try:
            for name in names:
                renpy.music.set_pause(paused, channel=name)
                if renpy.music.get_pause(name) != paused:
                    raise ValueError('Не удалось изменить паузу канала "%s".' % name)
        except Exception:
            for name in names:
                try:
                    renpy.music.set_pause(previous[name], channel=name)
                except Exception:
                    pass
            raise
        return ('Пауза: ' if paused else 'Возобновлено: ') + (', '.join(names) or 'нет активных каналов')

    @console.register(('unpause',), 'Возобновляет воспроизведение на указанном или на всех активных каналах.', (unicode,), 1)
    def unpause_command(channel=None):
        return pause_command(channel, False)

    @console.register(('fullscreen',), 'Выводит режим экрана или изменить его.', (boolean,), 1)
    def fullscreen_command(value=None):
        if value is not None:
            renpy.game.preferences.fullscreen = value
            renpy.restart_interaction()
        return 'Полный экран: ' + ('вкл.' if renpy.game.preferences.fullscreen else 'выкл.')

    @console.register(('sound',), 'Выводит состояния заглушения звука игры или изменяет их.', (boolean,), 1)
    def sound_command(value=None):
        if not uds_panel.available_mixers():
            raise ValueError('Нет доступных микшеров.')
        if value is not None and value == uds_panel.sound_is_muted():
            uds_panel.toggle_sound()
        return 'Звук: ' + ('выкл.' if uds_panel.sound_is_muted() else 'вкл.')

    def _screenshot_dib(image):
        # CF_DIB: BITMAPINFOHEADER followed by top-down BGRX pixels (32-bit BI_RGB).
        import ctypes, struct
        pygame = renpy.display.core.pygame
        width, height = image.get_size()
        bitmap = pygame.Surface((width, height), 0, 32, (0xff0000, 0xff00, 0xff, 0))
        bitmap.blit(image, (0, 0))
        bitmap.lock()
        try:
            pixels = ctypes.string_at(bitmap._pixels_address, bitmap.get_pitch() * height)
        finally:
            bitmap.unlock()
        return struct.pack('<IiiHHIIiiII', 40, width, -height, 1, 32, 0, len(pixels), 0, 0, 0, 0) + pixels

    def _set_image_clipboard(data):
        if uds_panel.sys.platform != 'win32':
            raise RuntimeError('Копирование изображения поддерживается только в Windows.')
        import ctypes
        # Explicit pointer-sized signatures support both 32- and 64-bit Ren'Py.
        user = ctypes.WinDLL('user32', use_last_error=True)
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        signatures = (
            (kernel.GlobalAlloc, [ctypes.c_uint, ctypes.c_size_t], ctypes.c_void_p),
            (kernel.GlobalLock, [ctypes.c_void_p], ctypes.c_void_p),
            (kernel.GlobalUnlock, [ctypes.c_void_p], ctypes.c_int),
            (kernel.GlobalFree, [ctypes.c_void_p], ctypes.c_void_p),
            (user.GetActiveWindow, [], ctypes.c_void_p),
            (user.OpenClipboard, [ctypes.c_void_p], ctypes.c_int),
            (user.EmptyClipboard, [], ctypes.c_int),
            (user.SetClipboardData, [ctypes.c_uint, ctypes.c_void_p], ctypes.c_void_p),
            (user.CloseClipboard, [], ctypes.c_int))
        for function, arguments, result in signatures:
            function.argtypes, function.restype = arguments, result
        handle = kernel.GlobalAlloc(0x0002, len(data))  # GMEM_MOVEABLE
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        opened = False
        try:
            address = kernel.GlobalLock(handle)
            if not address:
                raise ctypes.WinError(ctypes.get_last_error())
            try:
                ctypes.memmove(address, data, len(data))
            finally:
                kernel.GlobalUnlock(handle)
            window = user.GetActiveWindow()
            if not window:
                raise RuntimeError('Не найдено окно игры.')
            if not user.OpenClipboard(window):
                raise ctypes.WinError(ctypes.get_last_error())
            opened = True
            if not user.EmptyClipboard() or not user.SetClipboardData(8, handle):  # CF_DIB
                raise ctypes.WinError(ctypes.get_last_error())
            handle = None  # Ownership has passed to Windows.
        finally:
            if opened:
                user.CloseClipboard()
            if handle:
                kernel.GlobalFree(handle)

    @console.register(('screenshot', 'shot'), 'Создаёт снимок экрана и помещает его в буфер обмена. На данный момент поддерживается только в ОС Windows.')
    def screenshot_command():
        try:
            _set_image_clipboard(_screenshot_dib(uds_panel.capture_without_panel()))
        except Exception as error:
            raise ValueError('Не удалось скопировать скриншот в буфер обмена:\n' + unicode(error))
        return 'Скриншот скопирован в буфер обмена.'

    @console.register(('savescreenshot',), 'Создаёт снимок экрана и помещает его в файлы игры.')
    def savescreenshot_command():
        filename = uds_panel.screenshot_without_panel(raise_errors=True)
        return Message(('Файл: ' + uds_panel.os.path.abspath(filename), 'path'))

    @console.register(('lineno',), 'Выводит текущую строку сценария. Сохраняет результат в буфер обмена если параметр равен 1.', (boolean,), 1)
    def lineno_command(copy=False):
        try:
            text = uds_panel.copy_source_line(raise_errors=True) if copy else uds_panel.current_source_line()
        except Exception as error:
            raise ValueError(('Не удалось скопировать строку:\n' if copy else 'Не удалось прочитать строку:\n') + unicode(error))
        location, source = text.split('\n', 1)
        return Message(
            (('Строка сценария скопирована в буфер обмена.\n' if copy else 'Текущая строка сценария:\n'), 'success'),
            (location + '\n', 'path'),
            (source, 'info'))

    @console.register(('volume', 'vol'), 'Отображает или устанавливает громкость микшера (0.0...1.0).', (unicode, float), 2)
    def volume_command(mixer=None, value=None):
        preferences = renpy.game.preferences
        mixers = uds_panel.available_mixers()
        if not mixers:
            raise ValueError('Нет доступных микшеров.')
        if mixer is not None and mixer not in mixers:
            raise ValueError('Неизвестный микшер: %s. Доступны: %s' % (mixer, ', '.join(mixers)))
        if value is not None:
            if math.isnan(value) or math.isinf(value) or not 0 <= value <= 1:
                raise ValueError('Громкость должна быть числом от 0 до 1.')
            previous = dict(preferences.volumes), dict(preferences.mute)
            try:
                preferences.set_volume(mixer, value)
            except Exception:
                preferences.volumes, preferences.mute = previous
                raise
        names = [mixer] if mixer is not None else mixers
        return Message(('Громкость микшеров\n', 'success' if value is not None else 'command'),
            ('\n'.join('%s: %.3f' % (name, preferences.get_volume(name)) for name in names), 'info'))
