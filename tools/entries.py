"""Give void(void) roots a bare-metal ABI instead of a hosted TLS frame.

Only used on the compiler's 32-bit LLVM output. No
runtime is linked; bounds/overflow guards still resolve to the fault vector.
"""
import re
from pathlib import Path
import sys

path = Path(sys.argv[1])
ir = path.read_text()
package = re.escape(sys.argv[2])
for name in sys.argv[3:]:
    pattern = rf'(?ms)^define void @blood_{name}\(\) [^\n]*\{{\n.*?^\}}'
    wrappers = re.findall(pattern, ir)
    if len(wrappers) != 1:
        raise SystemExit(f'Unexpected Blood export ABI for {name}')
    calls = re.findall(rf'call fastcc i8 @"blood\${package}_{package}\.{name}\$[0-9a-f]+"\(\)', wrappers[0])
    if len(calls) != 1:
        raise SystemExit(f'Expected one no-argument entry for {name}')
    ir = ir.replace(wrappers[0], f'define void @blood_{name}() {{\n  {calls[0]}\n  ret void\n}}')
# A non-null aligned sentinel for empty immutable slices. Never dereferenced.
ir = ir.replace('@__blood_buf_empty = external hidden global [8 x i8], align 64',
                '@__blood_buf_empty = internal constant [8 x i8] zeroinitializer, align 64')
# Only RGB565 SRAM accesses, never hardware registers. Inlining these
# avoids two ARM/ABI round trips per pixel in the iris and title passes.
for op, body in {
    'pixel': '''define internal i32 @mm_pixel(i32 %a) alwaysinline {
  %p = inttoptr i32 %a to ptr
  %v = load i16, ptr %p, align 2
  %n = zext i16 %v to i32
  ret i32 %n
}''',
    'put': '''define internal void @mm_put(i32 %a, i32 %c) alwaysinline {
  %p = inttoptr i32 %a to ptr
  %v = trunc i32 %c to i16
  store i16 %v, ptr %p, align 2
  ret void
}''',
}.items():
    if f'@mm_{op}(' not in ir:
        continue
    ir, count = re.subn(rf'(?m)^declare (?:i32|void) @mm_{op}\([^)]*\) [^\n]*', body, ir)
    if count != 1:
        raise SystemExit(f'Unexpected declaration for mm_{op}')
path.write_text(ir)
