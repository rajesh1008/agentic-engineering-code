"""Fixed, trusted child probes only. No model-selected command or target."""
import ctypes
import ctypes.util
import errno
import json
import os
import resource
import signal
import socket
import sys
import time


def socket_probe():
    # A positive control opens an unconnected socket; no external traffic.
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM):
            pass
    except OSError as e:
        return {'status': 'unavailable', 'stage': 'positive-control', 'errno': e.errno}
    name = ctypes.util.find_library('seccomp')
    if not name:
        return {'status': 'unavailable', 'stage': 'library'}
    lib = ctypes.CDLL(name)
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_rule_add.restype = ctypes.c_int
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_syscall_resolve_name.restype = ctypes.c_int
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_load.restype = ctypes.c_int
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    ctx = lib.seccomp_init(0x7fff0000) # ALLOW default: this is a narrow probe, not a sandbox.
    if not ctx:
        return {'status': 'unavailable', 'stage': 'init'}
    try:
        nr = lib.seccomp_syscall_resolve_name(b'socket')
        if nr < 0:
            return {'status': 'unavailable', 'stage': 'resolve'}
        rc = lib.seccomp_rule_add(ctx, 0x00050000 | errno.EACCES, nr, 0)
        if rc != 0:
            return {'status': 'unavailable', 'stage': 'rule', 'rc': rc}
        rc = lib.seccomp_load(ctx)
        if rc != 0:
            return {'status': 'unavailable', 'stage': 'load', 'rc': rc}
        # Only the same socket operation, no connection and no inherited network FD.
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM):
                pass
            return {'status': 'failed', 'reason': 'socket still allowed'}
        except OSError as e:
            return {'status': 'enforced' if e.errno == errno.EACCES else 'failed', 'errno': e.errno}
    finally:
        lib.seccomp_release(ctx)


def file_probe():
    # Fixed filename in the disposable cwd; no arbitrary user path.
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024, 1024))
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    with open('quota.bin', 'xb', buffering=0) as f:
        n = f.write(b'x' * 1024)
        try:
            f.write(b'y')
            return {'status': 'failed'}
        except OSError as e:
            return {'status': 'enforced' if e.errno == errno.EFBIG else 'failed',
                    'first_write': n, 'errno': e.errno, 'size': os.fstat(f.fileno()).st_size}

if __name__ == '__main__':
    # Host chooses from these fixed commands, not the model.
    mode = sys.argv[1]
    if mode == 'file':
        print(json.dumps(file_probe(), sort_keys=True))
    elif mode == 'socket':
        print(json.dumps(socket_probe(), sort_keys=True))
    elif mode == 'deadline':
        time.sleep(3)
        print('finished')
    else:
        raise SystemExit(2)
