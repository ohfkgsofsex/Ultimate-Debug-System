init -95 python in uds_panel:
    import time
    import renpy.exports as renpy
    from collections import OrderedDict

    watches = OrderedDict()
    started = time.time()

    def section_content(section_id):
        section = section_registry[section_id]
        now = time.time()
        if section['updated'] is None or now - section['updated'] >= section['interval']:
            try:
                value = section['provider']()
                section['value'] = value if isinstance(value, renpy.display.core.Displayable) else panel_text('    ' + safe(value))
            except renpy.game.CONTROL_EXCEPTIONS:
                raise
            except Exception as error:
                section['value'] = panel_text('    Недоступно: ' + safe(error))
            section['updated'] = now
        return section['value']

    class DebugDisplay(renpy.Displayable, renpy.python.NoRollback):
        def __init__(self, section, enabled=True):
            super(DebugDisplay, self).__init__()
            self.section = section
            self.enabled = enabled

        def render(self, width, height, st, at):
            if not state.enabled or not state.active.get(self.section, False):
                return renpy.Render(0, 0)
            section = section_registry[self.section]
            if self.enabled:
                renpy.redraw(self, section['interval'])
                content = renpy.display.layout.MultiBox(layout='vertical', spacing=0)
                content.add(panel_text(section['title'] + ':'))
                content.add(section_content(self.section))
            else:
                content = panel_text(section['title'] + ': ...')
            return renpy.render(content, width, height, st, at)

    def toggle_section(section, setting='sections'):
        if section not in section_registry or setting not in ('sections', 'active'):
            return
        values = getattr(state, setting)
        values[section] = not values[section]
        save_settings()
        renpy.restart_interaction()

    def cleanup_section_settings():
        restore_section_settings(state, {})
        save_settings()

    def active_sections():
        return [key for key in state.order if state.active[key]]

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
        expression = expression.strip() if expression is not None else None
        if expression in (None, '*'):
            count = len(watches)
            watches.clear()
            return count
        if expression not in watches:
            raise ValueError('Нет такого наблюдения: ' + expression)
        del watches[expression]
        return 1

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

    def frame_intervals():
        frames = list(getattr(renpy.display.interface, 'frame_times', ()))
        return [b - a for a, b in zip(frames, frames[1:]) if b > a]

    def perf_compact(st, at):
        intervals = frame_intervals()[-10:]
        value = 'Ожидание данных о кадрах...'
        if intervals:
            value = '%s FPS, %s мс' % (
                perf_colorer(len(intervals) / sum(intervals)),
                perf_colorer(intervals[-1] * 1000, 'delay'))
        return panel_text(value), .1
