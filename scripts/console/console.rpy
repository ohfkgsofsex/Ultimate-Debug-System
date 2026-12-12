init -80 python in uds_console:
    import shlex, inspect, math, re, difflib, traceback, sys
    import renpy.exports as renpy
    from collections import deque
    from store import uds_panel

    COLORS = dict(command='#80cfff', success='#80ef98', info='#ffffff',
        path='#80dfff', warning='#ffd080', error='#ff8080')
    DEFAULT_OUTPUT_LIMIT = 200
    INPUT_HISTORY_LIMIT = 100
    REGEX_TYPE = type(re.compile(''))

    class CommandSyntaxError(ValueError):
        pass

    def output_text(value):
        value = value.replace('\r\n', '\n').replace('\r', '\n')
        return value[:-1] if value.endswith('\n') else value

    def callback_spec(callback):
        try:
            spec = inspect.getargspec(callback)
        except TypeError:
            return None
        if inspect.ismethod(callback) and getattr(callback, '__self__', None) is not None:
            spec = spec._replace(args=spec.args[1:])
        return spec

    def output_parts(entry):
        return entry[2] if len(entry) > 2 else ((entry[0], 'error' if entry[1] else 'info'),)

    def argument_spec(arguments, optional=0):
        repeated = bool(arguments) and arguments[-1] is Ellipsis
        types = arguments[:-1] if repeated else arguments
        if isinstance(optional, bool) or not isinstance(optional, (int, long)) or not 0 <= optional <= len(types):
            raise ValueError('UDS: optional must be between zero and converter count, excluding Ellipsis')
        return types, repeated, len(types) - optional

    class Message(renpy.python.NoRollback):
        def __init__(self, *parts):
            self.parts = parts

        def __unicode__(self):
            return ''.join(uds_panel.to_text(text) for text, level in self.parts)

    class Console(renpy.python.NoRollback):
        def __init__(self):
            self.commands = {}
            self.base_aliases = frozenset()
            self.input_history = []
            self.output = []
            self.output_limit = DEFAULT_OUTPUT_LIMIT
            self.revision = 0
            self.started = False

        def register(self, aliases, description, arguments=(), optional=0, syntax=None):
            if isinstance(aliases, basestring):
                aliases = (aliases,)
            if not isinstance(aliases, (tuple, list)) or not aliases:
                raise ValueError('UDS: aliases must be a command name or a non-empty list or tuple')
            if any(not isinstance(alias, basestring) or not re.match(r'^[A-Za-z][A-Za-z0-9_-]*\Z', alias) for alias in aliases):
                raise ValueError('UDS: aliases must be command names without spaces or quotes')
            aliases = tuple(alias.lower() for alias in aliases)
            if len(set(aliases)) != len(aliases):
                raise ValueError('UDS: duplicate aliases in command')
            if not isinstance(description, basestring) or not description.strip():
                raise ValueError('UDS: description must be non-empty text')
            if syntax is not None and not isinstance(syntax, basestring):
                raise ValueError('UDS: syntax must be text or None')
            syntax = uds_panel.to_text(syntax) if syntax is not None else None
            if isinstance(arguments, REGEX_TYPE):
                pattern = uds_panel.to_text(arguments.pattern)
                if arguments.flags & re.VERBOSE:
                    pattern += '\n'
                arguments = re.compile('(?:' + pattern + r')\Z', arguments.flags)
                optional = 0
                minimum = maximum = 1
                repeated = False
            else:
                if not isinstance(arguments, (tuple, list)):
                    raise ValueError('UDS: arguments must be a list, tuple or compiled regex')
                arguments = tuple(arguments)
                types, repeated, minimum = argument_spec(arguments, optional)
                if (repeated and not types) or any(not callable(kind) for kind in types):
                    raise ValueError('UDS: converters must be callable; Ellipsis may only follow the last converter')
                maximum = len(types)
                arguments = tuple(boolean if kind is bool else kind for kind in arguments)
            def decorate(callback):
                if not callable(callback):
                    raise ValueError('UDS: command callback must be callable')
                spec = callback_spec(callback)
                if spec is not None:
                    count = len(spec.args)
                    required = count - len(spec.defaults or ())
                    if minimum < required or (repeated and not spec.varargs) or (not repeated and not spec.varargs and maximum > count):
                        raise ValueError('UDS: registered arguments do not match callback signature')
                command = (aliases, description, callback, arguments, optional, syntax)
                for alias in aliases:
                    if alias in self.base_aliases:
                        raise ValueError('UDS: built-in command cannot be replaced: ' + alias)
                replaced = set(self.commands[alias][0][0] for alias in aliases if alias in self.commands)
                removed = [name for name, old in self.commands.items() if old[0][0] in replaced]
                for name in removed:
                    del self.commands[name]
                for alias in aliases:
                    self.commands[alias] = command
                return callback
            return decorate

        def start(self):
            if not self.started:
                self.started = True
                self.log(Message(('Добро пожаловать в консоль UDS.\n', 'command'),
                    ('%s\nPython %s\nВерсия игры: %s\n' % (
                        renpy.version(), '.'.join(str(i) for i in sys.version_info[:3]),
                        renpy.config.version), 'info'),
                    ('Введите help для списка команд.', 'warning')))

        def suggestions(self, value):
            if not value:
                return []
            return sorted(name for name in self.commands if name.startswith(value.lower()) and name != value.lower())[:12]

        def syntax(self, command, name=None):
            aliases, description, callback, types, optional, manual = command
            if manual is not None:
                return manual
            if isinstance(types, REGEX_TYPE):
                return ''
            types, repeated, minimum = argument_spec(types, optional)
            spec = callback_spec(callback) if types else None
            names = spec.args if spec is not None else []
            result = [name or aliases[0]]
            for index, kind in enumerate(types):
                label = names[index] if index < len(names) else 'arg%d' % (index + 1)
                if repeated and index == len(types) - 1 and index >= len(names) and spec is not None and spec.varargs:
                    label = spec.varargs
                typename = 'str' if kind is unicode else ('bool' if kind is boolean else getattr(kind, '__name__', type(kind).__name__))
                if repeated and index == len(types) - 1:
                    typename = '(' + typename + ')'
                item = '%s:%s' % (label, typename)
                result.append(('[%s]' if index >= minimum else '<%s>') % item)
            return ' '.join(result)

        def syntax_hint(self, value):
            if not value.strip():
                return ''
            name = value.split(None, 1)[0].lower()
            command = self.commands.get(name)
            if command is not None:
                return self.syntax(command, name)
            matches = [command for command in self.unique_commands()
                if any(alias.startswith(name) for alias in command[0])]
            return self.syntax(matches[0]) if len(matches) == 1 else ''

        def unique_commands(self):
            return [self.commands[name] for name in sorted(self.commands)
                if name == self.commands[name][0][0]]

        def row(self, values, width):
            fitted = []
            used = 0
            for value in values:
                text = renpy.text.text.Text(uds_panel.safe(value, decode=False), style='uds_console_button_text', substitute=False)
                size = renpy.render(text, 100000, 16, 0, 0).get_size()[0]
                if used + size > width:
                    break
                fitted.append(value)
                used += size + 8
            return fitted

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
                parts = output_parts(entry)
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
                    tail.append((text + '\n', level))
                    remaining -= min(count, remaining)
                    if not remaining:
                        break
                tail = tuple(reversed(tail))
                kept.append(('\n'.join(output_text(text) for text, level in tail), entry[1], tail))
            self.output[:] = reversed(kept)

        def log(self, value, error=False, level=None, decode=True):
            convert = uds_panel.display_text if decode else uds_panel.to_text
            parts = value.parts if isinstance(value, Message) else (
                (value, level or ('error' if error else 'info')),)
            parts = parts or (('', level or ('error' if error else 'info')),)
            parts = tuple((convert(text), status) for text, status in parts)
            if any(status not in COLORS for text, status in parts):
                raise ValueError('UDS: unknown message status')
            self.output.append((''.join(text for text, status in parts), error, parts))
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
                value = uds_panel.to_text(value)
                if any((ord(char) < 32 and char != '\t') or ord(char) in (127, 0x2028, 0x2029) for char in value):
                    raise ValueError('Введите одну строку без управляющих символов.')
                if value in self.input_history:
                    self.input_history.remove(value)
                self.input_history.append(value)
                del self.input_history[:-INPUT_HISTORY_LIMIT]
                self.log('> ' + value, level='command', decode=False)
                raw = value.split(None, 1)
                name = raw[0].lower()
                command = self.commands.get(name)
                if command is None:
                    matches = difflib.get_close_matches(name, sorted(self.commands), n=3, cutoff=.6)
                    hint = (' Возможно: %s.' % ', '.join(matches)) if matches else ''
                    raise ValueError('Команда "%s" не существует.%s Введите help для списка команд.' % (name, hint))
                aliases, description, callback, types, optional, manual = command
                tail = raw[1] if len(raw) > 1 else ''
                if isinstance(types, REGEX_TYPE):
                    match = types.match(tail)
                    if match is None:
                        raise CommandSyntaxError('Аргументы не соответствуют шаблону команды.')
                    args = [match]
                else:
                    try:
                        args = shlex.split(tail.encode('utf-8'))
                    except ValueError as error:
                        reason = 'Не закрыта кавычка.' if 'quotation' in str(error).lower() else 'После обратной косой черты нужен символ.'
                        raise CommandSyntaxError(reason)
                    args = [arg.decode('utf-8') for arg in args]
                    types, repeated, minimum = argument_spec(types, optional)
                    if len(args) < minimum or (not repeated and len(args) > len(types)):
                        maximum = len(types)
                        expected = ('%d+' % minimum) if repeated else (str(maximum) if minimum == maximum else '%d-%d' % (minimum, maximum))
                        raise CommandSyntaxError('Неверное количество аргументов: ожидается %s, получено %d.' % (expected, len(args)))
                    converted = []
                    for index, arg in enumerate(args):
                        kind = types[min(index, len(types) - 1)] if repeated else types[index]
                        try:
                            parsed = kind(arg)
                        except (ValueError, TypeError, OverflowError) as error:
                            expected = {int: 'целое число', float: 'число', boolean: '0/1 или True/False'}.get(kind, 'допустимое значение')
                            detail = '\n' + uds_panel.to_text(error) if kind not in (int, float, boolean) else ''
                            raise CommandSyntaxError('Аргумент %d: ожидается %s, получено "%s".%s' % (index + 1, expected, arg, detail))
                        if isinstance(parsed, float) and (math.isnan(parsed) or math.isinf(parsed)):
                            raise CommandSyntaxError('Аргумент %d: число должно быть конечным; NaN и бесконечность недопустимы.' % (index + 1))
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
                syntax_error = not executing or isinstance(error, CommandSyntaxError)
                if executing and not syntax_error:
                    self.log(traceback.format_exc().decode('utf-8', 'replace'), True)
                message = uds_panel.to_text(error)
                if syntax_error and command is not None:
                    usage = self.syntax(command, name)
                    if usage:
                        message += '\nСинтаксис: ' + usage
                self.log('Ошибка: ' + message, True)
            renpy.restart_interaction()

    console = Console()

    pending_output = deque(maxlen=DEFAULT_OUTPUT_LIMIT)

    def capture_output(value, error=False, prefix=''):
        value = prefix + uds_panel.to_text(value)
        pending_output.append((value[:32768], error))

    def stdout_line(value):
        capture_output(value, prefix='[STDOUT] ')

    def stderr_line(value):
        capture_output(value, True, prefix='[STDERR] ')

    def drain_output():
        changed = False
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
        value = value.lower()
        if value in ('1', 'true'):
            return True
        if value in ('0', 'false'):
            return False
        raise ValueError('Ожидается 0/1 или True/False.')

    class Output(renpy.Displayable):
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
                parts = output_parts(entry)
                for value, level in parts:
                    text = renpy.text.text.Text(uds_panel.safe(output_text(value), limit=32768, decode=False),
                        style='uds_console_text', color=COLORS[level], substitute=False)
                    rendered.append(renpy.render(text, width, 100000, st, at))
            total = sum(row.get_size()[1] for row in rendered)
            result = renpy.Render(width, max(self.minimum_height, total))
            y = max(0, self.minimum_height - total)
            for row in rendered:
                result.blit(row, (0, y))
                y += row.get_size()[1]
            return result
