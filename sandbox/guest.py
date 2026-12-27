"""Compiled into WebAssembly only. Never import this in the web process."""
import io
import math
import sys
import wit


class Output(io.StringIO):
    def write(self, text):
        if self.tell() + len(text) > 4096:
            raise ValueError("Output limit exceeded (4096 characters)")
        return super().write(text)


@wit.guest
class Runner(wit.WorldExports):
    def run(self, source, data):
        sys.stdin = io.StringIO(data)
        output = sys.stdout = sys.stderr = Output()
        try:
            exec(compile(source, "<student>", "exec"), {"__name__": "__main__"})
            return True, output.getvalue()
        except BaseException as exc:
            line = getattr(exc, "lineno", None)
            tb = exc.__traceback__
            while tb:
                if tb.tb_frame.f_code.co_filename == "<student>":
                    line = tb.tb_lineno
                tb = tb.tb_next
            where = f"Line {line} · " if line else ""
            return False, f"{where}{type(exc).__name__}: {exc}"[:1024]
