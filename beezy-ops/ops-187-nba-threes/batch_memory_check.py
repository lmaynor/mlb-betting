"""Peak-memory + parity check for the mini-batched PMF path (ITEM 2).

Runs threes_pmf_batch over a dev-sized frame (10,271 rows cycled from the
test sample) and reports: max |batched - unbatched| on the first 300 rows,
tracemalloc peak for the batched run, and the process RSS high-water mark
(resource.ru_maxrss). The unbatched reference is computed row-by-row on the
300-row sample only, so this check itself stays small.
"""
from __future__ import annotations
import resource, sys, tracemalloc
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent / "tests"))
import model
from test_ops187 import _sample_rows, PARAMS

def main(n_rows=10271):
    sample = _sample_rows(300)
    rows = [sample[i % len(sample)] for i in range(n_rows)]
    ref = np.array([model.threes_pmf(r, PARAMS, 0.0) for r in sample])
    tracemalloc.start()
    pmfs = model.threes_pmf_batch(rows, PARAMS, 0.0, batch_size=model.BATCH_SIZE)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    parity = float(np.abs(pmfs[:len(sample)] - ref).max())
    rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"rows={n_rows} batch_size={model.BATCH_SIZE} parity_max_abs_diff={parity:.3e}")
    print(f"tracemalloc_peak_mb={peak/1e6:.1f} process_rss_high_water_mb={rss_mb:.1f}")
    print(f"pmf_matrix_mb={pmfs.nbytes/1e6:.2f} row_sums_max_err={float(np.abs(pmfs.sum(1)-1).max()):.3e}")
    assert parity < 1e-12
    return 0

if __name__ == "__main__":
    sys.exit(main())
