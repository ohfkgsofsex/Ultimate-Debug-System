init -80 python in uds_console:
    import shlex, inspect, math, re, difflib, traceback
    from collections import deque
    from store import uds_panel

    COLORS = dict(command='#80cfff', success='#80ef98', info='#ffffff',
        path='#80dfff', warning='#ffd080', error='#ff8080')
    DEFAULT_OUTPUT_LIMIT = 200

    def output_text(value):
        # A final newline terminates the last line; additional newlines are
        # real blank lines. Color parts are separate blocks in the renderer.
        value = value.replace('\r\n', '\n').replace('\r', '\n')
        return value[:-1] if value.endswith('\n') else value

    class Message(renpy.python.NoRollback):
        def __init__(self, *parts):
            self.parts = parts

        def __unicode__(self):
            return ''.join(text for text, level in self.parts)

    class Console(renpy.python.NoRollback):
        def __init__(self):
            self.commands = {}
            self.input_history = []
            self.output = []
            self.output_limit = DEFAULT_OUTPUT_LIMIT
            self.revision = 0
            self.started = False

        def register(self, aliases, description, arguments=(), optional=0):
            if not isinstance(aliases, (tuple, list)) or not aliases:
                raise ValueError('UDS: aliases must be a non-empty list or tuple')
            if any(not isinstance(alias, basestring) or not re.match(r'^[A-Za-z][A-Za-z0-9_-]*$', alias) for alias in aliases):
                raise ValueError('UDS: aliases must be command names without spaces or quotes')
            aliases = tuple(alias.lower() for alias in aliases)
            if len(set(aliases)) != len(aliases):
                raise ValueError('UDS: duplicate aliases in command')
            if not isinstance(description, basestring) or not description.strip():
                raise ValueError('UDS: description must be non-empty text')
            if not isinstance(arguments, (tuple, list)) or any(not callable(kind) for kind in arguments):
                raise ValueError('UDS: argument converters must be callable')
            if isinstance(optional, bool) or not isinstance(optional, (int, long)) or not 0 <= optional <= len(arguments):
                raise ValueError('UDS: optional must be between zero and argument count')
            def decorate(callback):
                if not callable(callback):
                    raise ValueError('UDS: command callback must be callable')
                try:
                    spec = inspect.getargspec(callback)
                except TypeError:
                    spec = None
                if spec is not None:
                    count = len(spec.args) - int(inspect.ismethod(callback))
                    required = count - len(spec.defaults or ())
                    if len(arguments) - optional < required or (not spec.varargs and len(arguments) > count):
                        raise ValueError('UDS: registered arguments do not match callback signature')
                command = (tuple(aliases), description, callback, tuple(arguments), optional)
                for alias in aliases:
                    if alias.lower() in self.commands:
                        raise ValueError('UDS: duplicate command: ' + alias)
                for alias in aliases:
                    self.commands[alias.lower()] = command
                return callback
            return decorate

        def start(self):
            if not self.started:
                self.started = True
                self.log(Message(('Добро пожаловать в консоль UDS.\n', 'command'),
                    ('%s\nPython %s\nВерсия игры: %s\n' % (
                        renpy.version(), '.'.join(str(i) for i in uds_panel.sys.version_info[:3]),
                        renpy.config.version), 'info'),
                    ('Введите help для списка команд.', 'warning')))

        def suggestions(self, value):
            if not value:
                return []
            return sorted(name for name in self.commands if name.startswith(value.lower()) and name != value.lower())[:12]

        def syntax(self, command, name=None):
            aliases, description, callback, types, optional = command
            try:
                names = inspect.getargspec(callback).args if types else []
            except TypeError:
                names = []
            if inspect.ismethod(callback):
                names = names[1:]
            result = [name or aliases[0]]
            for index, kind in enumerate(types):
                label = names[index] if index < len(names) else 'arg%d' % (index + 1)
                typename = 'str' if kind is unicode else getattr(kind, '__name__', type(kind).__name__)
                item = '%s:%s' % (label, typename)
                result.append(('[%s]' if index >= len(types) - optional else '<%s>') % item)
            return ' '.join(result)

        def syntax_hint(self, value):
            if not value.strip():
                return ''
            name = value.split(None, 1)[0].lower()
            command = self.commands.get(name)
            if command is not None:
                return self.syntax(command, name)
            matches = set(item for alias, item in self.commands.items() if alias.startswith(name))
            return self.syntax(matches.pop()) if len(matches) == 1 else ''

        def row(self, values, width):
            fitted = []
            used = 0
            for value in values:
                text = renpy.text.text.Text(uds_panel.safe(value), style='uds_console_button_text', substitute=False)
                size = renpy.render(text, 100000, 16, 0, 0).get_size()[0]
                if used + size > width:
                    break
                fitted.append(value)
                used += size + 8
            return fitted

        def trim_history(self):
            self.input_history[:] = list(reversed(self.row(
                list(reversed(self.input_history)), max(0, renpy.config.screen_width - 112))))

        def set_output_limit(self, count):
            if isinstance(count, bool) or not isinstance(count, (int, long)) or not 1 <= count <= 2000:
                raise ValueError('Лимит строк: целое число от 1 до 2000.')
            self.output_limit = count
            self.trim_output()
            self.revision += 1

        def trim_output(self):
            remaining = self.output_limit
            kept = []
            for entry in reversed(self.output):
                if remaining <= 0:
                    break
                value, error = entry[:2]
                parts = entry[2] if len(entry) > 2 else ((value, 'error' if error else 'info'),)
                count = sum(output_text(text).count('\n') + 1 for text, level in parts)
                if count <= remaining:
                    kept.append(entry)
                    remaining -= count
                    continue
                tail = []
                for text, level in reversed(parts):
                    text = output_text(text)
                    count = text.count('\n') + 1
                    if count > remaining:
                        text = '\n'.join(text.rsplit('\n', remaining)[-remaining:])
                    # Keep an explicit terminator so a retained blank last
                    # line survives subsequent trims and rendering.
                    tail.append((text + '\n', level))
                    remaining -= min(count, remaining)
                    if not remaining:
                        break
                tail = tuple(reversed(tail))
                kept.append(('\n'.join(output_text(text) for text, level in tail), error, tail))
            self.output[:] = reversed(kept)

        def log(self, value, error=False, level=None):
            parts = value.parts if isinstance(value, Message) else (
                (unicode(value), level or ('error' if error else 'info')),)
            parts = parts or (('', level or ('error' if error else 'info')),)
            self.output.append((unicode(value), error, parts))
            self.trim_output()
            self.revision += 1

        def __call__(self, value):
            self.start()
            drain_output()
            if isinstance(value, basestring) and not value.strip():
                return
            command = None
            name = None
            executing = False
            try:
                if not isinstance(value, basestring):
                    raise ValueError('Команда должна быть текстом.')
                if any((ord(char) < 32 and char != '\t') or char in '\x7f\u2028\u2029' for char in value):
                    raise ValueError('Введите одну строку без управляющих символов.')
                if value in self.input_history:
                    self.input_history.remove(value)
                self.input_history.append(value)
                self.trim_history()
                self.log('> ' + value, level='command')
                # Python owns the quotes and backslashes in exec's raw tail.
                raw = value.split(None, 1)
                if raw[0].lower() == 'exec':
                    tokens = raw
                else:
                    try:
                        tokens = shlex.split(value.encode('utf-8'))
                    except ValueError as error:
                        reason = 'Не закрыта кавычка.' if 'quotation' in str(error).lower() else 'После обратной косой черты нужен символ.'
                        raise ValueError(reason)
                    tokens = [token.decode('utf-8') for token in tokens]
                if not tokens or not tokens[0]:
                    raise ValueError('Не указано имя команды. Введите help для списка команд.')
                name = tokens[0].lower()
                command = self.commands.get(name)
                if command is None:
                    matches = difflib.get_close_matches(name, sorted(self.commands), n=3, cutoff=.6)
                    hint = (' Возможно: %s.' % ', '.join(matches)) if matches else ''
                    raise ValueError('Команда "%s" не существует.%s Введите help для списка команд.' % (name, hint))
                aliases, description, callback, types, optional = command
                args = tokens[1:]
                if not len(types) - optional <= len(args) <= len(types):
                    minimum, maximum = len(types) - optional, len(types)
                    expected = str(maximum) if minimum == maximum else '%d-%d' % (minimum, maximum)
                    raise ValueError('Неверное количество аргументов: ожидается %s, получено %d.' % (expected, len(args)))
                converted = []
                for index, (kind, arg) in enumerate(zip(types, args)):
                    try:
                        parsed = kind(arg)
                    except (ValueError, TypeError, OverflowError) as error:
                        expected = {int: 'целое число', float: 'число', boolean: '0 или 1'}.get(kind, 'допустимое значение')
                        detail = '\n' + unicode(error) if kind not in (int, float) else ''
                        raise ValueError('Аргумент %d: ожидается %s, получено "%s".%s' % (index + 1, expected, arg, detail))
                    if isinstance(parsed, float) and (math.isnan(parsed) or math.isinf(parsed)):
                        raise ValueError('Аргумент %d: число должно быть конечным; NaN и бесконечность недопустимы.' % (index + 1))
                    converted.append(parsed)
                args = converted
                executing = True
                result = callback(*args)
                drain_output()
                if result is not None:
                    self.log(result, level='info' if command[0][0] == 'help' else 'success')
            except renpy.game.CONTROL_EXCEPTIONS:
                raise
            except Exception as error:
                drain_output()
                if executing:
                    self.log(traceback.format_exc().decode('utf-8', 'replace'), True)
                message = unicode(error)
                if command is not None:
                    message += '\nСинтаксис: ' + self.syntax(command, name)
                self.log('Ошибка: ' + message, True)
            renpy.restart_interaction()

    console = Console()

    # Callbacks can run in worker threads. Only the interaction thread touches
    # console history or requests a redraw; the queue also bounds hidden output.
    pending_output = deque(maxlen=DEFAULT_OUTPUT_LIMIT)

    def capture_output(value, error=False):
        if not isinstance(value, unicode):
            value = value.decode('utf-8', 'replace')
        pending_output.append((value[:32768], error))

    def stdout_line(value):
        capture_output('[STDOUT] ' + value)

    def stderr_line(value):
        capture_output('[STDERR] ' + value, True)

    def drain_output():
        changed = False
        # A fixed batch avoids starving the UI when a worker logs continuously.
        for index in range(DEFAULT_OUTPUT_LIMIT):
            try:
                value, error = pending_output.popleft()
            except IndexError:
                break
            console.log(value, error)
            changed = True
        return changed

    def refresh_output():
        if drain_output():
            renpy.restart_interaction()

    previous_exception_handler = renpy.config.exception_handler

    def exception_handler(short, full, traceback_file):
        capture_output(full, True)
        if previous_exception_handler is not None:
            return previous_exception_handler(short, full, traceback_file)
        return False

    renpy.config.stdout_callbacks.append(stdout_line)
    renpy.config.stderr_callbacks.append(stderr_line)
    renpy.config.exception_handler = exception_handler
    renpy.config.interact_callbacks.append(drain_output)

    def boolean(value):
        if value not in ('0', '1'):
            raise ValueError('Ожидается 0 или 1.')
        return value == '1'

    def submit(value, adjustment):
        console(value)
        adjustment.value = float('inf')

    class Output(renpy.Displayable):
        """Keep short output at the bottom, and long output scrollable."""
        def __init__(self, minimum_height, adjustment):
            super(Output, self).__init__()
            self.minimum_height = minimum_height
            self.adjustment = adjustment

        def render(self, width, height, st, at):
            if getattr(self.adjustment, 'uds_revision', -1) != console.revision:
                self.adjustment.value = float('inf')
                self.adjustment.uds_revision = console.revision
            rows = console.output or [('UDS - Консоль. Список команд: help.', False)]
            rendered = []
            for entry in rows:
                value, error = entry[:2]
                parts = entry[2] if len(entry) > 2 else ((value, 'error' if error else 'info'),)
                for value, level in parts:
                    # Match the logical lines counted by trim_output, including
                    # blank lines, and escape text before assigning colors.
                    text = renpy.text.text.Text(uds_panel.safe(output_text(value), limit=32768),
                        style='uds_console_text', color=COLORS[level], substitute=False)
                    rendered.append(renpy.render(text, width, 100000, st, at))
            total = sum(row.get_size()[1] for row in rendered)
            result = renpy.Render(width, max(self.minimum_height, total))
            y = max(0, self.minimum_height - total)
            for row in rendered:
                result.blit(row, (0, y))
                y += row.get_size()[1]
            return result

style uds_console_text is uds_panel_text:
    font 'Ultimate-Debug-System/assets/vga.ttf'
    size 16
style uds_console_button is uds_panel_button:
    keyboard_focus True
style uds_console_button_text is uds_console_text:
    color '#000'
style uds_console_input is uds_console_text
style uds_console_hbox:
    spacing 8
style uds_console_vbox:
    spacing 0

# Tile the font's native cells; never stretch the terminal glyphs.
style uds_console_bar_glyph is uds_panel_text:
    antialias False
style uds_console_vbar_glyph is uds_console_text:
    antialias False
style uds_console_bar is default:
    ysize 8
    xminimum 24
    bar_vertical False
    bar_resizing False
    left_gutter 8
    right_gutter 8
    base_bar Frame(Text('▐═▌', style='uds_console_bar_glyph'), 8, 0, tile=True)
    thumb Text('█', style='uds_console_bar_glyph')
    hover_thumb Text('█', style='uds_console_bar_glyph', color='#999')
    thumb_shadow None
    thumb_offset 0
    unscrollable 'insensitive'
style uds_console_vbar is default:
    xsize 8
    yminimum 48
    bar_vertical True
    bar_resizing False
    top_gutter 16
    bottom_gutter 16
    base_bar Frame(Text('▄\n║\n▀', style='uds_console_vbar_glyph'), 0, 16, tile=True)
    thumb Text('█', style='uds_console_vbar_glyph')
    hover_thumb Text('█', style='uds_console_vbar_glyph', color='#999')
    thumb_shadow None
    thumb_offset 0
    unscrollable 'insensitive'
style uds_console_scrollbar is uds_console_bar
style uds_console_vscrollbar is uds_console_vbar:
    bar_invert True

screen uds_console():
    layer 'uds_panel_layer'
    zorder 20000
    modal True
    style_prefix 'uds_console'
    default input_value = ''
    default hint = ''
    default command_input = ScreenVariableInputValue('input_value')
    default output_scroll = ui.adjustment()
    $ output_height = max(48, (config.screen_height - 144) // 16 * 16)
    $ suggestions = uds_console.console.row(uds_console.console.suggestions(input_value), max(0, config.screen_width - 120))
    $ history = list(reversed(uds_console.console.input_history))
    $ autocomplete = suggestions[0] if suggestions else ''
    $ syntax_hint = uds_console.console.syntax_hint(input_value)
    on 'show' action [Function(uds_console.console.start), command_input.Enable()]
    timer .1 repeat True action Function(uds_console.refresh_output, _update_screens=False)
    key 'K_TAB' action [SetScreenVariable('input_value', hint or autocomplete), command_input.Enable()]
    frame:
        background Solid('#000c')
        padding (16, 16)
        xfill True
        yfill True
        vbox:
            yalign 1.0
            xfill True
            hbox:
                viewport:
                    id 'uds_console_output'
                    xsize max(8, config.screen_width - 48)
                    ysize output_height
                    mousewheel True
                    draggable True
                    yadjustment output_scroll
                    yinitial 1.0
                    add uds_console.Output(output_height, output_scroll)
                vbar:
                    id 'uds_console_output_scrollbar'
                    style 'uds_console_vscrollbar'
                    ysize output_height
                    adjustment output_scroll
            null height 16
            fixed:
                id 'uds_console_history'
                ysize 16
                hbox:
                    text 'Команды:' id 'uds_console_row_title' color '#aaa'
                    for suggestion in (suggestions if input_value else history):
                        textbutton uds_panel.safe(suggestion).replace('[', '[['):
                            action [SetScreenVariable('input_value', suggestion), SetScreenVariable('hint', ''), command_input.Enable()]
                            hovered SetScreenVariable('hint', suggestion if input_value else '')
                            unhovered SetScreenVariable('hint', '')
            fixed:
                ysize 16
                text ('Синтаксис: ' + syntax_hint if syntax_hint else ''):
                    id 'uds_console_syntax'
                    color uds_console.COLORS['warning']
                    substitute False
            null height 16
            hbox:
                text '> '
                fixed:
                    ysize 16
                    text uds_panel.safe(hint or autocomplete) color '#888' substitute False
                    input:
                        id 'uds_console_input'
                        value command_input
                        length 228
                        pixel_width max(32, config.screen_width - 48)
                        copypaste True
            null height 16
            hbox:
                textbutton 'Выполнить':
                    id 'uds_console_execute'
                    keysym ['noshift_K_RETURN', 'noshift_K_KP_ENTER']
                    action [Function(uds_console.submit, input_value, output_scroll), SetScreenVariable('input_value', ''), SetScreenVariable('hint', ''), command_input.Enable()]
                textbutton 'Выполнить и закрыть':
                    id 'uds_console_execute_close'
                    keysym ['shift_K_RETURN', 'shift_K_KP_ENTER']
                    action [Function(uds_console.submit, input_value, output_scroll), Hide('uds_console')]
                textbutton 'Закрыть':
                    id 'uds_console_close'
                    keysym 'game_menu'
                    action Hide('uds_console')
