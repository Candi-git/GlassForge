import ctypes
import struct
from ctypes import wintypes as wt
from pathlib import Path

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

kernel32.OpenProcess.restype = wt.HANDLE
kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
kernel32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
kernel32.ReadProcessMemory.restype = wt.BOOL
kernel32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(ctypes.c_char),
                                       ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
kernel32.WriteProcessMemory.restype = wt.BOOL
kernel32.WriteProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(ctypes.c_char),
                                        ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
kernel32.VirtualQueryEx.restype = ctypes.c_size_t
kernel32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]


class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", wt.DWORD), ("PartitionId", wt.WORD),
                ("RegionSize", ctypes.c_size_t), ("State", wt.DWORD),
                ("Protect", wt.DWORD), ("Type", wt.DWORD)]


PROCESS_ALL = 0x1F0FFF
MEM_COMMIT = 0x1000
PAGE_GUARD = 0x100
READABLE = {0x02, 0x04, 0x20, 0x40, 0x80}
FMT = {"int32": ("i", 4), "float32": ("f", 4), "float64": ("d", 8)}


class MemoryScanner:
    def __init__(self):
        self.pid = None
        self.handle = None
        self.results = []
        self.cancelled = False

    def cancel(self):
        self.cancelled = True

    def list_processes(self):
        arr = (wt.DWORD * 4096)()
        needed = wt.DWORD()
        psapi.EnumProcesses(arr, ctypes.sizeof(arr), ctypes.byref(needed))
        out = []
        for pid in arr[: needed.value // 4]:
            if not pid:
                continue
            h = kernel32.OpenProcess(0x1000, False, pid)
            if not h:
                continue
            buf = ctypes.create_unicode_buffer(512)
            size = wt.DWORD(512)
            try:
                if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                    out.append((pid, Path(buf.value).name))
            finally:
                kernel32.CloseHandle(h)
        return sorted(out, key=lambda x: x[1].lower())

    def open(self, pid):
        self.close()
        self.handle = kernel32.OpenProcess(PROCESS_ALL, False, pid)
        self.pid = pid
        return bool(self.handle)

    def close(self):
        if self.handle:
            kernel32.CloseHandle(self.handle)
            self.handle = None
        self.results = []

    def _read(self, addr, size):
        buf = ctypes.create_string_buffer(size)
        got = ctypes.c_size_t(0)
        ok = kernel32.ReadProcessMemory(self.handle, ctypes.c_void_p(addr), buf, size, ctypes.byref(got))
        if not ok or got.value == 0:
            return None
        return buf.raw[: got.value]

    def scan(self, value, dtype="int32", progress=None, limit=100000):
        if not self.handle:
            return []
        fmt, size = FMT[dtype]
        pat = struct.pack(fmt, value)
        results = []
        mbi = MEMORY_BASIC_INFORMATION()
        addr = 0
        counter = 0
        while addr < 0x7FFFFFFF0000 and len(results) < limit and not self.cancelled:
            if kernel32.VirtualQueryEx(self.handle, ctypes.c_void_p(addr), ctypes.byref(mbi),
                                       ctypes.sizeof(mbi)) == 0:
                break
            region = mbi.RegionSize or 0x1000
            if mbi.State == MEM_COMMIT and mbi.Protect in READABLE and not (mbi.Protect & PAGE_GUARD):
                base = mbi.BaseAddress or 0
                off = 0
                while off < region and len(results) < limit and not self.cancelled:
                    chunk = min(region - off, 4 * 1024 * 1024)
                    data = self._read(base + off, chunk)
                    if data:
                        idx = data.find(pat)
                        while idx != -1 and len(results) < limit:
                            address = base + off + idx
                            if address % size == 0:
                                results.append(address)
                            idx = data.find(pat, idx + 1)
                    off += chunk
                counter += 1
                if progress and counter % 6 == 0:
                    progress(min(99, int(addr * 100 / 0x7FFFFFFF0000)))
            addr += region
        self.results = results
        return results

    def rescan(self, value, dtype="int32", progress=None):
        if not self.handle:
            return []
        fmt, size = FMT[dtype]
        keep = []
        total = max(1, len(self.results))
        for i, address in enumerate(self.results):
            if self.cancelled:
                break
            raw = self._read(address, size)
            if raw is None:
                continue
            current = struct.unpack(fmt, raw)[0]
            if dtype == "int32":
                hit = current == int(value)
            else:
                hit = abs(current - value) <= max(1e-6, abs(value) * 1e-6)
            if hit:
                keep.append(address)
            if progress and i % 500 == 0:
                progress(min(99, i * 100 // total))
        self.results = keep
        return keep

    def read(self, address, dtype="int32"):
        fmt, size = FMT[dtype]
        raw = self._read(address, size)
        return struct.unpack(fmt, raw)[0] if raw else None

    def write(self, address, value, dtype="int32"):
        if not self.handle:
            return False
        fmt, size = FMT[dtype]
        buf = ctypes.create_string_buffer(struct.pack(fmt, value), size)
        got = ctypes.c_size_t(0)
        ok = kernel32.WriteProcessMemory(self.handle, ctypes.c_void_p(address), buf, size, ctypes.byref(got))
        return bool(ok) and got.value == size
