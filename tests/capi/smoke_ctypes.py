"""ctypes smoke test of cropsim_native.dll. Usage: python -I smoke_ctypes.py <path-to-dll>"""

import ctypes
import json
import sys
import threading


class CsBufferView(ctypes.Structure):
    _fields_ = [
        ("struct_size", ctypes.c_uint32),
        ("element_size", ctypes.c_uint32),
        ("element_count", ctypes.c_uint64),
        ("data", ctypes.c_void_p),
        ("lease", ctypes.c_uint64),
    ]


class CsPoint(ctypes.Structure):
    _fields_ = [("x", ctypes.c_float), ("y", ctypes.c_float), ("z", ctypes.c_float), ("rgba", ctypes.c_uint32)]


class CsContextDesc(ctypes.Structure):
    _fields_ = [
        ("struct_size", ctypes.c_uint32),
        ("worker_threads", ctypes.c_uint32),
        ("log_dir", ctypes.c_char_p),
        ("log_level", ctypes.c_int32),
        ("memory_budget_bytes", ctypes.c_uint64),
    ]


LOG_FN = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_int32, ctypes.c_char_p, ctypes.c_char_p)


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: smoke_ctypes.py <cropsim_native.dll>", file=sys.stderr)
        return 1
    dll = ctypes.CDLL(sys.argv[1])

    dll.cs_abi_version.restype = ctypes.c_uint32
    dll.cs_build_info.restype = ctypes.c_char_p
    dll.cs_context_create.argtypes = [ctypes.POINTER(CsContextDesc), ctypes.POINTER(ctypes.c_void_p)]
    dll.cs_context_create.restype = ctypes.c_int32
    dll.cs_context_destroy.argtypes = [ctypes.c_void_p]
    dll.cs_context_destroy.restype = None
    dll.cs_set_log_callback.argtypes = [ctypes.c_void_p, LOG_FN, ctypes.c_void_p]
    dll.cs_set_log_callback.restype = ctypes.c_int32
    dll.cs_debug_make_points.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint64,
        ctypes.c_uint64,
        ctypes.c_int32,
        ctypes.POINTER(CsBufferView),
    ]
    dll.cs_debug_make_points.restype = ctypes.c_int32
    dll.cs_debug_log.argtypes = [ctypes.c_void_p, ctypes.c_int32, ctypes.c_char_p, ctypes.c_int32]
    dll.cs_debug_log.restype = ctypes.c_int32
    dll.cs_lease_release.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
    dll.cs_lease_release.restype = None

    v = dll.cs_abi_version()
    major, minor = v >> 16, v & 0xFFFF
    print(f"abi {major}.{minor}")
    info = json.loads(dll.cs_build_info().decode("utf-8"))
    assert info["abi"] == f"{major}.{minor}", info
    print("core", info["core_version"], info["compiler"])

    desc = CsContextDesc(struct_size=ctypes.sizeof(CsContextDesc), worker_threads=4, log_dir=None, log_level=0)
    ctx = ctypes.c_void_p()
    assert dll.cs_context_create(ctypes.byref(desc), ctypes.byref(ctx)) == 0
    try:
        view = CsBufferView(struct_size=ctypes.sizeof(CsBufferView))
        assert dll.cs_debug_make_points(ctx, 1_000_000, 42, 0, ctypes.byref(view)) == 0
        assert view.element_count == 1_000_000 and view.element_size == 16 and view.data
        pts = (CsPoint * 4).from_address(view.data)
        assert all(abs(p.x) < 100 and abs(p.z) < 100 for p in pts)
        print("points", view.element_count, "ok")
        dll.cs_lease_release(ctx, view.lease)

        received = threading.Event()
        names = []

        def on_log(_user, level, logger, message):
            names.append((level, logger.decode(), message.decode()))
            received.set()

        cb = LOG_FN(on_log)  # keep a reference alive for the whole run
        assert dll.cs_set_log_callback(ctx, cb, None) == 0
        assert dll.cs_debug_log(ctx, 2, b"hello from python", 1) == 0
        assert received.wait(10), "no log callback within 10 s"
        assert (2, "debug", "hello from python") in names, names
        print("log callback ok")
        assert dll.cs_set_log_callback(ctx, LOG_FN(), None) == 0  # clear before the callback object dies
    finally:
        dll.cs_context_destroy(ctx)
    return 0


if __name__ == "__main__":
    sys.exit(main())
