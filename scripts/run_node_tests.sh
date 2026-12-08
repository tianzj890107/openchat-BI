#!/bin/sh
# Node test runner for this repo.
#
# The DOM suites boot jsdom with pretendToBeVisual, which keeps animation and
# stream handles alive after the last assertion.  Without --test-force-exit the
# runner waits on those handles forever (observed: >10 minutes, no output),
# with it the same 241 tests finish in ~19s.  Always use this script (or the
# same flag) instead of a bare `node --test`.
set -e
cd "$(dirname "$0")/.."
exec node --test --test-force-exit tests/*.test.mjs
