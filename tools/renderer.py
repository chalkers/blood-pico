"""Remove optional hosted TLS prologues from the two heapless raster calls.
Blood 0.0.21 sometimes emits the arena wrapper for larger functions even
when the code doesn't allocate. Preserve its actual slice/disjointness checks.
The normal static link will still reject any code using an arena or TLS.
"""
from pathlib import Path
import re
import sys

path = Path(sys.argv[1])
ir = path.read_text()
for symbol, impl in [('afterlight', 'paint'), ('prepare_world', 'prepare')]:
    matches = re.findall(rf'(?ms)^define void @{symbol}\(.*?^\}}', ir)
    if len(matches) != 1:
        raise SystemExit(f'Expected one definition of {symbol}')
    fn = matches[0]
    if '@__blood_export_enter' not in fn:
        continue
    # Only the pinned compiler's known wrapper, including the FFI checks.
    begin = fn.index('  %plen64_0 = zext')
    end = fn.index('\n', fn.index(f'  %r = call fastcc i8 @"blood$afterlight_afterlight.{impl}$'))
    guard = fn[begin:end]
    if 'call void @__blood_trap_assertion_failed_id' not in guard or '@__blood_export_leave' not in fn[end:]:
        raise SystemExit(f'Unexpected export frame in {symbol}')
    ir = ir.replace(fn, fn.splitlines()[0] + '\nentry:\n  %pa0 = alloca { ptr, i64 }, align 8\n' + guard + '\n  ret void\n}')
path.write_text(ir)
