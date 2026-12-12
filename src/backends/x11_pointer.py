"""Persistent X11 connection; no subprocess per cursor update."""
import ctypes as C
from ctypes.util import find_library


class X11Pointer:
    def __init__(self):
        self.display = None
        self.held_buttons = set()
        name = find_library('X11') or 'libX11.so.6'
        self.lib = C.CDLL(name)
        self.lib.XOpenDisplay.argtypes = [C.c_char_p]
        self.lib.XOpenDisplay.restype = C.c_void_p
        self.lib.XWarpPointer.argtypes = [C.c_void_p, C.c_ulong, C.c_ulong,
                                          C.c_int, C.c_int, C.c_uint, C.c_uint,
                                          C.c_int, C.c_int]
        self.lib.XWarpPointer.restype = C.c_int
        self.lib.XFlush.argtypes = [C.c_void_p]
        self.lib.XFlush.restype = C.c_int
        self.lib.XSync.argtypes = [C.c_void_p, C.c_int]
        self.lib.XSync.restype = C.c_int
        self.lib.XCloseDisplay.argtypes = [C.c_void_p]
        self.lib.XCloseDisplay.restype = C.c_int
        self.display = self.lib.XOpenDisplay(None)
        if not self.display:
            raise RuntimeError('Cannot open X11 display.')

        try:
            self.xtst = C.CDLL(find_library('Xtst') or 'libXtst.so.6')
            self.xtst.XTestQueryExtension.argtypes = [C.c_void_p] + [C.POINTER(C.c_int)] * 4
            self.xtst.XTestQueryExtension.restype = C.c_int
            self.xtst.XTestFakeButtonEvent.argtypes = [C.c_void_p, C.c_uint, C.c_int, C.c_ulong]
            self.xtst.XTestFakeButtonEvent.restype = C.c_int
            values = [C.c_int() for _ in range(4)]
            if not self.xtst.XTestQueryExtension(self.display, *[C.byref(v) for v in values]):
                raise RuntimeError('XTEST extension is unavailable.')
        except BaseException:
            self.close()
            raise

    def button(self, button, pressed):
        if not self.display:
            raise RuntimeError('X11 pointer connection is closed.')
        if button not in (1, 3, 4, 5, 6, 7):
            raise ValueError('Unsupported mouse button')
        if pressed:
            self.held_buttons.add(button)
        if not self.xtst.XTestFakeButtonEvent(self.display, button, int(pressed), 0):
            raise RuntimeError('XTEST button event failed.')
        self.lib.XFlush(self.display)
        if not pressed:
            self.held_buttons.discard(button)

    def scroll(self, dx, dy):
        """Positive dx scrolls right; positive dy scrolls down."""
        for amount, negative, positive in ((dy, 4, 5), (dx, 6, 7)):
            button = positive if amount > 0 else negative
            for _ in range(abs(amount)):
                self.button(button, True)
                self.button(button, False)

    def move(self, dx, dy):
        if not self.display:
            raise RuntimeError('X11 pointer connection is closed.')
        self.lib.XWarpPointer(self.display, 0, 0, 0, 0, 0, 0, dx, dy)
        self.lib.XFlush(self.display)

    def close(self):
        if self.display:
            error = None
            try:
                for button in sorted(self.held_buttons):
                    try:
                        self.button(button, False)
                    except Exception as exc:
                        if error is None:
                            error = exc
                self.lib.XSync(self.display, 0)
            finally:
                self.lib.XCloseDisplay(self.display)
                self.display = None
            if error is not None:
                raise error

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
