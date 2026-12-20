"""Automatic game attachment and a small JSON-over-named-pipe client.

The native bootstrap loads ``GlassForgeAgent-v3.dll`` into the game's Mono runtime.
All game access is then done by the managed agent on Unity's main thread.
No manual memory address scanning is needed.
"""

from __future__ import annotations

import ctypes
import json
import os
import struct
import time
from ctypes import wintypes as wt
from pathlib import Path

from .memory import MemoryScanner

NATIVE_DIR = Path(__file__).resolve().parent / "native"
BRIDGE_DLL = NATIVE_DIR / "GlassForgeBridge.dll"
AGENT_DLL = NATIVE_DIR / "GlassForgeAgent-v3.dll"
PIPE_NAME = "GlassForgeAgent-v3"
PIPE_PATH = rf"\\.\pipe\{PIPE_NAME}"
PROCESS_NAME = "scam center simulator underkingdom.exe"

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

kernel32.OpenProcess.restype = wt.HANDLE
kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
kernel32.CloseHandle.restype = wt.BOOL
kernel32.CloseHandle.argtypes = [wt.HANDLE]
kernel32.VirtualAllocEx.restype = wt.LPVOID
kernel32.VirtualAllocEx.argtypes = [wt.HANDLE, wt.LPVOID, ctypes.c_size_t, wt.DWORD, wt.DWORD]
kernel32.VirtualFreeEx.restype = wt.BOOL
kernel32.VirtualFreeEx.argtypes = [wt.HANDLE, wt.LPVOID, ctypes.c_size_t, wt.DWORD]
kernel32.WriteProcessMemory.restype = wt.BOOL
kernel32.WriteProcessMemory.argtypes = [wt.HANDLE, wt.LPVOID, wt.LPCVOID, ctypes.c_size_t,
                                        ctypes.POINTER(ctypes.c_size_t)]
kernel32.GetModuleHandleW.restype = wt.HMODULE
kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
kernel32.GetProcAddress.restype = ctypes.c_void_p
kernel32.GetProcAddress.argtypes = [wt.HMODULE, ctypes.c_char_p]
kernel32.CreateRemoteThread.restype = wt.HANDLE
kernel32.CreateRemoteThread.argtypes = [wt.HANDLE, wt.LPVOID, ctypes.c_size_t, wt.LPVOID,
                                       wt.LPVOID, wt.DWORD, ctypes.POINTER(wt.DWORD)]
kernel32.WaitForSingleObject.restype = wt.DWORD
kernel32.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
kernel32.GetExitCodeThread.restype = wt.BOOL
kernel32.GetExitCodeThread.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
kernel32.WaitNamedPipeW.restype = wt.BOOL
kernel32.WaitNamedPipeW.argtypes = [wt.LPCWSTR, wt.DWORD]
psapi.EnumProcessModulesEx.restype = wt.BOOL
psapi.EnumProcessModulesEx.argtypes = [wt.HANDLE, ctypes.POINTER(wt.HMODULE), wt.DWORD,
                                       ctypes.POINTER(wt.DWORD), wt.DWORD]
psapi.GetModuleBaseNameW.restype = wt.DWORD
psapi.GetModuleBaseNameW.argtypes = [wt.HANDLE, wt.HMODULE, wt.LPWSTR, wt.DWORD]

PROCESS_ALL = 0x1F0FFF
MEM_COMMIT, MEM_RESERVE, MEM_RELEASE = 0x1000, 0x2000, 0x8000
PAGE_READWRITE = 0x04
LIST_MODULES_ALL = 0x03


class BridgeError(RuntimeError):
    pass


def find_game_process():
    """Return (pid, name) for the running UnderKingdom game, if any."""
    try:
        for pid, name in MemoryScanner().list_processes():
            if name.lower() == PROCESS_NAME:
                return pid, name
    except Exception:
        pass
    return None


def _remote_write(handle, data):
    address = kernel32.VirtualAllocEx(handle, None, len(data), MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE)
    if not address:
        raise BridgeError("无法在游戏进程中分配内存")
    written = ctypes.c_size_t(0)
    buf = ctypes.create_string_buffer(data, len(data))
    if not kernel32.WriteProcessMemory(handle, address, buf, len(data), ctypes.byref(written)) or written.value != len(data):
        kernel32.VirtualFreeEx(handle, address, 0, MEM_RELEASE)
        raise BridgeError("无法写入游戏进程")
    return address


def _run_remote(handle, start, argument, timeout=15):
    tid = wt.DWORD(0)
    thread = kernel32.CreateRemoteThread(handle, None, 0, start, argument, 0, ctypes.byref(tid))
    if not thread:
        raise BridgeError("无法创建远程线程（错误 %d）" % ctypes.get_last_error())
    try:
        if kernel32.WaitForSingleObject(thread, int(timeout * 1000)) != 0:
            raise BridgeError("等待游戏初始化超时")
        code = wt.DWORD(0)
        if not kernel32.GetExitCodeThread(thread, ctypes.byref(code)):
            raise BridgeError("无法读取远程线程结果")
        value = code.value
        return value - 0x100000000 if value & 0x80000000 else value
    finally:
        kernel32.CloseHandle(thread)


def _module_base(handle, basename):
    modules = (wt.HMODULE * 2048)()
    needed = wt.DWORD(0)
    if not psapi.EnumProcessModulesEx(handle, modules, ctypes.sizeof(modules), ctypes.byref(needed), LIST_MODULES_ALL):
        raise BridgeError("无法枚举游戏模块")
    buf = ctypes.create_unicode_buffer(520)
    for mod in modules[: max(1, needed.value // ctypes.sizeof(wt.HMODULE))]:
        if not mod:
            continue
        if psapi.GetModuleBaseNameW(handle, mod, buf, len(buf)) and buf.value.lower() == basename.lower():
            return mod
    return None


def inject_agent(pid):
    """Load the bootstrap and managed agent into the game process."""
    if not BRIDGE_DLL.is_file() or not AGENT_DLL.is_file():
        raise BridgeError("内存助手组件缺失")
    handle = kernel32.OpenProcess(PROCESS_ALL, False, pid)
    if not handle:
        raise BridgeError("无法打开游戏进程（错误 %d）" % ctypes.get_last_error())
    allocs = []
    try:
        # Load the small native bootstrap via LoadLibraryW.
        path_bytes = str(BRIDGE_DLL).encode("utf-16-le") + b"\0\0"
        allocs.append(_remote_write(handle, path_bytes))
        load_lib = kernel32.GetProcAddress(kernel32.GetModuleHandleW("kernel32.dll"), b"LoadLibraryW")
        result = _run_remote(handle, load_lib, allocs[-1])
        if result == 0:
            raise BridgeError("原生桥接组件加载失败")
        local = ctypes.WinDLL(str(BRIDGE_DLL))
        local_base = kernel32.GetModuleHandleW(str(BRIDGE_DLL))
        remote_base = _module_base(handle, BRIDGE_DLL.name)
        if not local_base or not remote_base:
            raise BridgeError("无法定位原生桥接组件")
        offset = ctypes.cast(local.GFStart, ctypes.c_void_p).value - local_base
        start = remote_base + offset

        # Call GFStart(agent_path) in the game's Mono runtime.
        agent_bytes = str(AGENT_DLL).encode("utf-8") + b"\0"
        allocs.append(_remote_write(handle, agent_bytes))
        code = _run_remote(handle, start, allocs[-1], timeout=20)
        if code != 0:
            reasons = {-1: "未找到 Mono 运行时", -2: "Mono 接口不完整", -3: "无法获取 Mono 域",
                       -4: "无法加载内存助手程序集", -5: "无法读取内存助手镜像", -6: "内存助手入口类缺失",
                       -7: "内存助手入口方法缺失", -8: "内存助手启动异常"}
            raise BridgeError(reasons.get(code, "内存助手初始化失败 (%d)" % code))
    finally:
        for address in allocs:
            kernel32.VirtualFreeEx(handle, address, 0, MEM_RELEASE)
        kernel32.CloseHandle(handle)


class GameBridge:
    """Synchronous client. UI code should use a worker thread for blocking calls."""

    def __init__(self):
        self._pipe = None
        self.pid = None
        self.last_status = None

    @property
    def connected(self):
        return self._pipe is not None

    def _try_connect(self, timeout_ms=150):
        ok = kernel32.WaitNamedPipeW(PIPE_PATH, timeout_ms)
        if not ok:
            err = ctypes.get_last_error()
            if err in (2, 3):
                raise FileNotFoundError("agent pipe not created")
            if err == 121:
                raise TimeoutError("agent pipe busy")
            raise OSError(err, "WaitNamedPipeW failed")
        return open(PIPE_PATH, "r+b", buffering=0)

    def attach(self):
        """Connect to an already injected agent, or inject it automatically."""
        if self._pipe is not None:
            return self.request("status")
        # First check whether a previous attach is still alive.
        for _ in range(3):
            try:
                self._pipe = self._try_connect(200)
                break
            except TimeoutError:
                time.sleep(0.1)
            except (FileNotFoundError, OSError):
                break
        if self._pipe is None:
            proc = find_game_process()
            if not proc:
                raise BridgeError("未检测到游戏进程，请先启动《诈骗园区模拟器》")
            self.pid = proc[0]
            inject_agent(self.pid)
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline:
                try:
                    self._pipe = self._try_connect(250)
                    break
                except TimeoutError:
                    continue
                except (FileNotFoundError, OSError):
                    time.sleep(0.08)
            if self._pipe is None:
                raise BridgeError("内存助手已注入，但未能建立通信")
        try:
            status = self.request("status", timeout=5)
        except Exception:
            self.close()
            raise
        if not status.get("ok"):
            self.close()
            raise BridgeError(status.get("error", "内存助手响应异常"))
        self.last_status = status.get("status", {})
        return status

    def _readline(self, deadline):
        data = bytearray()
        while True:
            if time.monotonic() > deadline:
                raise BridgeError("游戏响应超时（可能正在加载或已暂停）")
            chunk = self._pipe.read(1)
            if not chunk:
                self.close()
                raise BridgeError("与游戏的连接已断开")
            if chunk == b"\n":
                return bytes(data).decode("utf-8", errors="replace")
            data.extend(chunk)
            if len(data) > 2 * 1024 * 1024:
                raise BridgeError("游戏返回数据过长")

    def request(self, cmd, timeout=5, **fields):
        if self._pipe is None:
            raise BridgeError("尚未连接游戏")
        payload = {"cmd": cmd}
        payload.update(fields)
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"
        try:
            self._pipe.write(raw)
            response = self._readline(time.monotonic() + timeout)
            data = json.loads(response)
        except BridgeError:
            raise
        except (OSError, ValueError) as exc:
            self.close()
            raise BridgeError("与游戏的通信失败：%s" % exc)
        if isinstance(data, dict) and "status" in data:
            self.last_status = data["status"]
        return data

    def close(self):
        if self._pipe is not None:
            try:
                self._pipe.close()
            except Exception:
                pass
            self._pipe = None
