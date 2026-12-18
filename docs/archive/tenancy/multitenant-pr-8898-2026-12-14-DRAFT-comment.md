<!-- DRAFT, not sent. #8898 comment for the push efc6b883b -> 79a96ca3a. Prepared 2026-12-14 by lane EXIT-PACKET. -->

The branch moved from `efc6b883b` to `79a96ca3a` (fast-forward, two commits), and the description now covers the exit
of the design and implementation phase.

- `e87db52b0` **Evaluator shutdown ordering.** The 3,000-tenant run on `efc6b883b` passed every outcome gate but logged
  two untyped failures when an evaluator slice closed during the planned restart: cycles in flight met resources the
  close had already fenced. The scheduler now stops admitting work in the same turn as the fence, and a cycle that ends
  after close began is neither logged nor counted; its work stays owed to the next owner. New tests fail on `efc6b883b`
  and pass on `e87db52b0`.
- `79a96ca3a` **Treatment BG fit.** `lib/data/treatmenttocurve.js` builds the usable curve once per call and finds the
  neighbouring readings by binary search when times are sorted. Output is identical (a property test against the old
  function); a window of 576 readings and 585 treatments went from about 1.9 ms to 0.08–0.17 ms per call. A single site
  runs this code through the data loader.

The run's slower evaluator lag compared with an earlier 3k run is data shape: full windows cost 2.6–3.3 times the CPU
of mostly empty ones, with no like-for-like code regression (details in the description).

Next: this PR stays as the reference while the work is cut into a series of reviewable PRs; it is closed with links when
the series reaches the same tree.
