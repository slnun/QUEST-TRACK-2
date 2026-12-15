"""키를 '눌렀다'는 신호만 받아서 알려 주는 부분.

설치 없이 Python 기본 기능(ctypes)으로 Windows 의 키보드 감시 기능을 쓴다.
(pynput 도 Windows 에서는 안에서 같은 기능을 쓴다.)

지키는 것:
- 어떤 키를 눌렀는지는 읽지 않는다. 키 정보가 들어 있는 l_param 은 열어 보지 않고
  그대로 다음 프로그램에 넘긴다.
- 아무것도 저장하거나 보내지 않는다. 눌릴 때마다 on_press() 를 부를 뿐이다.
- 키는 막지 않고 원래 가던 프로그램으로 그대로 보낸다.

알아 둘 것: 키를 꾹 누르고 있으면 Windows 가 키를 반복해서 보내므로 그만큼 센다.
"""

import ctypes
from ctypes import wintypes

WH_KEYBOARD_LL = 13     # "모든 프로그램의 키보드 신호를 듣겠다" 는 번호
HC_ACTION = 0           # 진짜 키 신호일 때의 값
WM_KEYDOWN = 0x0100     # 키를 누름
WM_SYSKEYDOWN = 0x0104  # Alt 와 함께 누름

LRESULT = ctypes.c_ssize_t
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
user32.SetWindowsHookExW.restype = wintypes.HHOOK
user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
user32.CallNextHookEx.restype = LRESULT
user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
user32.UnhookWindowsHookEx.restype = wintypes.BOOL
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE


class KeyPressCounter:
    """키가 눌릴 때마다 on_press() 를 부른다. 어떤 키인지는 알려 주지 않는다."""

    def __init__(self, on_press):
        self.on_press = on_press
        self.hook = None
        # Windows 가 부를 함수. 변수에 들고 있어야 사라지지 않는다.
        self._proc = HOOKPROC(self._handle)

    def _handle(self, n_code, w_param, l_param):
        # w_param 은 '누름 / 뗌' 종류만 알려 준다. 어떤 키인지는 l_param 에 있는데 보지 않는다.
        if n_code == HC_ACTION and w_param in (WM_KEYDOWN, WM_SYSKEYDOWN):
            self.on_press()
        # 키를 원래 가던 곳으로 그대로 보낸다 (막지 않음)
        return user32.CallNextHookEx(None, n_code, w_param, l_param)

    def start(self):
        """듣기 시작. Qt 프로그램의 메인 스레드에서 불러야 한다 (Qt 가 신호를 받아 줌)."""
        self.hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc,
                                             kernel32.GetModuleHandleW(None), 0)
        if not self.hook:
            raise ctypes.WinError(ctypes.get_last_error())

    def stop(self):
        """듣기 끝."""
        if self.hook:
            user32.UnhookWindowsHookEx(self.hook)
            self.hook = None
