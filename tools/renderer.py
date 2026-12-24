"""Remove optional hosted TLS prologues from heapless framebuffer calls.
Blood 0.0.21 sometimes emits the arena wrapper for larger functions even
when the code doesn't allocate. Preserve its actual slice/disjointness checks.
The normal static link will still reject any code using an arena or TLS.
"""
from pathlib import Path
import re
import sys

path = Path(sys.argv[1])
ir = path.read_text()
pkg = sys.argv[2]
exports = {'afterlight': [('afterlight', 'paint', 'void'), ('prepare_world', 'prepare', 'void')],
           'dmg': [('boy_frame','frame','i32')]}
for symbol, impl, result in exports[pkg]:
    matches = re.findall(rf'(?ms)^define {result} @{symbol}\(.*?^\}}', ir)
    if len(matches) != 1:
        raise SystemExit(f'Expected one definition of {symbol}')
    fn = matches[0]
    if '@__blood_export_enter' not in fn:
        continue
    # Only the pinned compiler's known wrapper, including the FFI checks.
    begin = fn.index('  %plen64_0 = zext')
    inner_type = 'i8' if result == 'void' else result
    end = fn.index('\n', fn.index(f'  %r = call fastcc {inner_type} @"blood${pkg}_{pkg}.{impl}$'))
    guard = fn[begin:end]
    if 'call void @__blood_trap_assertion_failed_id' not in guard or '@__blood_export_leave' not in fn[end:]:
        raise SystemExit(f'Unexpected export frame in {symbol}')
    args = re.findall(r'(?m)^  %pa\d+ = alloca \{ ptr, i64 \}, align 8$', fn[:begin])
    if len(args) != (2 if pkg == 'dmg' else 1):
        raise SystemExit('Unexpected number of mutable slices')
    ret = '  ret void' if result == 'void' else '  ret i32 %r'
    ir = ir.replace(fn, '\n'.join([fn.splitlines()[0], 'entry:', *args, guard, ret, '}']))
path.write_text(ir)
