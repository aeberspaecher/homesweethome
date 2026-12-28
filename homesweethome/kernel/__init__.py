"""The time loop of `homesweethome.hygrothermal.simulate`, compiled to WebAssembly.

A year of heat and moisture takes some ten thousand small systems of equations.
In Python the calls of NumPy cost far more than the arithmetic, above all in
the browser. The same loop in C (``hygrothermal.c``, some 250 lines without any
library) is compiled in advance to ``hygrothermal.wasm``, a few kilobytes that
run on every machine:

- in the browser (Pyodide) through the WebAssembly of the browser itself;
- elsewhere with the package ``wasmtime``, if it is installed.

Without either, or if loading fails, `load` returns None and `simulate` uses its loop in
Python. That loop is the reference: both give the same numbers up to rounding
(``test/test_kernel.py``).

After a change of the C code run ``scripts/build_kernel.sh`` and commit the result.
"""

import atexit
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

_WASM = Path(__file__).with_name("hygrothermal.wasm")
_PAGE = 65536


class _Browser:
    """The kernel in the browser."""

    def __init__(self, code):
        import js
        from pyodide.ffi import to_js
        self.js = js
        module = js.WebAssembly.Module.new(to_js(code))
        self.f = js.WebAssembly.Instance.new(module, js.Object.new()).exports

    def call(self, name, *args):
        return getattr(self.f, name)(*args)

    def reserve(self, size):
        missing = size - self.f.memory.buffer.byteLength
        if missing > 0:
            self.f.memory.grow(-(-missing//_PAGE))

    def write(self, at, values):
        self.js.Float64Array.new(self.f.memory.buffer, at, values.size).assign(values)

    def read(self, at, size):
        out = np.empty(size)
        self.js.Float64Array.new(self.f.memory.buffer, at, size).assign_to(out)
        return out


class _Wasmtime:
    """The kernel in the package wasmtime."""

    def __init__(self, code):
        import wasmtime
        self.store = wasmtime.Store()
        self.f = wasmtime.Instance(self.store, wasmtime.Module(self.store.engine, code), []).exports(self.store)

    def call(self, name, *args):
        return self.f[name](self.store, *args)

    def reserve(self, size):
        missing = size - self.f["memory"].data_len(self.store)
        if missing > 0:
            self.f["memory"].grow(self.store, -(-missing//_PAGE))

    def write(self, at, values):
        self.f["memory"].write(self.store, values.tobytes(), at)

    def read(self, at, size):
        return np.frombuffer(self.f["memory"].read(self.store, at, at + 8*size)).copy()


class Kernel:
    """Calls of the compiled loop."""

    def __init__(self, host):
        self.host = host
        self.start = (host.call("heap") + 15)//16*16
        self.max_cells = host.call("max_cells")

    def run(self, steps, store_every, iterations, liquid, capillary, params, cells, knots, leak_cell, climate, theta, w):
        """One run of ``run`` in ``hygrothermal.c``, where the arguments are explained.

        Parameters
        ----------
        params : sequence of float
        cells, knots, climate : ndarray
            One row per quantity.
        theta, w : ndarray
            Start; they are not changed.

        Returns
        -------
        ndarray, shape (states, 3, cells)
            theta, w and phi of the stored states without the start.
        """
        blocks = [np.ascontiguousarray(b, float).ravel() for b in (params, cells, knots, climate, theta, w)]
        at = self.start + 8*np.cumsum([0] + [b.size for b in blocks])
        n, states = len(w), steps//store_every
        self.host.reserve(int(at[-1]) + 8*3*n*states)
        for a, b in zip(at, blocks, strict=False):
            if b.size:
                self.host.write(int(a), b)
        p, c, k, cl, t, m, out = (int(a) for a in at)
        if self.host.call("run", n, steps, store_every, iterations, liquid, int(capillary), p, c, k, np.shape(knots)[1],
                          leak_cell, cl, t, m, out):
            raise FloatingPointError("the moisture calculation gave a value that is no number")
        return self.host.read(out, 3*n*states).reshape(states, 3, n)


@lru_cache(maxsize=1)
def load():
    """The `Kernel`, or None where nothing can run it."""
    try:
        return Kernel((_Browser if sys.platform == "emscripten" else _Wasmtime)(_WASM.read_bytes()))
    except Exception:           # no wasmtime, or a browser that refuses: Python does the work
        return None


# wasmtime cannot free its objects any more once the interpreter takes its modules apart
atexit.register(load.cache_clear)
