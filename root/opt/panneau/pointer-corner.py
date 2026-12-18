import ctypes
from ctypes.util import find_library
x = ctypes.CDLL(find_library('X11'))
x.XOpenDisplay.argtypes = [ctypes.c_char_p]
x.XOpenDisplay.restype = ctypes.c_void_p
x.XDefaultScreen.argtypes = [ctypes.c_void_p]
x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x.XDefaultRootWindow.restype = ctypes.c_ulong
x.XDisplayWidth.argtypes = [ctypes.c_void_p, ctypes.c_int]
x.XDisplayHeight.argtypes = [ctypes.c_void_p, ctypes.c_int]
x.XWarpPointer.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint, ctypes.c_int, ctypes.c_int]
x.XFlush.argtypes = [ctypes.c_void_p]
x.XCloseDisplay.argtypes = [ctypes.c_void_p]
d = x.XOpenDisplay(None)
if not d:
    raise SystemExit('Affichage X inaccessible')
screen = x.XDefaultScreen(d)
x.XWarpPointer(d, 0, x.XDefaultRootWindow(d), 0, 0, 0, 0, x.XDisplayWidth(d, screen)-1, x.XDisplayHeight(d, screen)-1)
x.XFlush(d)
x.XCloseDisplay(d)
