# Host acceptance of the depth-5 supervisor ownership fix

**Accept `301a6d369cb3ae6f4847f7ba72fc29eb3fed1867` for the
controlled case supervisor.** The delivery's three supervisor test failures
came from fixtures that omitted the current supervisor options or patched an
obsolete limit constant. The same delivery allowed concurrent `--resume`
supervisors to write the same status and case roots. The fix restores the
tests and serializes writers to each resolved `parallel-cases` root.

The supervisor resolves and checks its output path before taking the existing
runner's exclusive filesystem lock. It takes the lock before creating logs,
reading prior status or starting workers. It holds ownership through worker
cleanup and final status publication. The lock handle closes when the
supervisor returns or raises. The native runner's per-case locks remain in
effect. The durable campaign records the original supervisor as interrupted
before resume, and the extra supervisor used separate log paths. The review
found no campaign evidence of the concurrent supervisor race. [Custody review](W4_CONTROLLED_DEPTH5_CUSTODY_REVIEW.md)

I ran `python -B -m pytest -p no:cacheprovider -q
research/wave4/parallel_execution/test_parallel_cases.py` from the exact fix
checkout with the project's Windows process error handling enabled.
**Five tests passed**, including concurrent resume rejection, successful
resume after ownership is released, preservation of prior supervisor status,
release after a synthetic launch error, and descendant shutdown when the disk
watchdog fires.

A separate Windows process check used a synthetic runner and paused the
owning supervisor at final status publication, after its workers completed.
A second invocation of the actual CLI with `--resume` exited **2** with
the expected lock diagnostic, preserved the existing status bytes, and
created no resume log directory. The owner then finished with exit **0**.
A later CLI resume exited **0** and saved an exact copy of the owner's
completed status in the new resume log. The probe and outputs are in
`E:/cropsim_wt/depth5-host-custody/out/host-review/`.

These checks exercise supervisor ownership and recovery with synthetic
workers. The custody and interpretation of the original depth-5 matrix use
the retained native receipts, archives and separate scientific review.
