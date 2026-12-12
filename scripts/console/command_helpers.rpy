init -75 python in uds_console:
    import sys, threading
    from store import uds_panel
    import renpy.exports as renpy

    class CommandStream(object):
        def __init__(self, original, error=False):
            self.original = original
            self.error = error
            self.thread = threading.current_thread()
            self.buffer = ''
            self.softspace = 0

        def __getattr__(self, name):
            return getattr(self.original, name)

        def write(self, value):
            if threading.current_thread() is not self.thread:
                return self.original.write(value)
            lines = (self.buffer + uds_panel.to_text(value)).split('\n')
            for line in lines[:-1]:
                self.capture(line)
            self.buffer = lines[-1][:32768]
            return len(value)

        def writelines(self, lines):
            for line in lines:
                self.write(line)

        def capture(self, value):
            capture_output(value, self.error, '[STDERR] ' if self.error else '[STDOUT] ')

        def finish(self):
            if self.buffer:
                self.capture(self.buffer)
                self.buffer = ''

        def flush(self):
            if threading.current_thread() is self.thread:
                self.finish()
            self.original.flush()

    class CommandOutput(object):
        def __enter__(self):
            self.original = sys.stdout, sys.stderr
            self.stdout = CommandStream(self.original[0])
            self.stderr = CommandStream(self.original[1], True)
            sys.stdout, sys.stderr = self.stdout, self.stderr
            return self

        def __exit__(self, kind, value, traceback):
            sys.stdout, sys.stderr = self.original
            self.stdout.finish()
            self.stderr.finish()
            return False

    def _screenshot_dib(image):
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
        if sys.platform != 'win32':
            raise RuntimeError('Копирование изображения поддерживается только в Windows.')
        import ctypes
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
        handle = kernel.GlobalAlloc(0x0002, len(data))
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
            if not user.EmptyClipboard() or not user.SetClipboardData(8, handle):
                raise ctypes.WinError(ctypes.get_last_error())
            handle = None
        finally:
            if opened:
                user.CloseClipboard()
            if handle:
                kernel.GlobalFree(handle)
