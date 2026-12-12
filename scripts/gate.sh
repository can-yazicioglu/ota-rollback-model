#!/usr/bin/env bash
# Run every check of phases 0 to N, print PASS or FAIL per check and append a
# dated entry to docs/verification-log.md. Exit status 1 if any check fails.
#
# Usage: scripts/gate.sh N
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 1
N="${1:?usage: scripts/gate.sh N}"
LOG="$ROOT/docs/verification-log.md"
mkdir -p build
STAMP="$(date -u '+%Y-%m-%d %H:%M UTC')"
# Environments checked inline. E0, E1 and E2 finish in about a minute. The heavy torn-write (E1t)
# and adversary (E3) sweeps are resumable and run with GATE_ENVS=E1t,E3 (CI runs the full set).
GATE_ENVS="${GATE_ENVS:-E0,E1,E2}"
RESULTS=()
FAILED=0

py() {
  python3 -I "$@"
}

run() {
  local name="$1"
  shift
  local out last
  # Strip the absolute repository path so the log stays relative and carries no local directory.
  if out="$("$@" 2>&1)"; then
    last="$(printf '%s' "$out" | tail -n 1 | sed "s|$ROOT/||g" | tr '|' '/')"
    RESULTS+=("| $name | PASS | $last |")
    echo "PASS $name"
  else
    last="$(printf '%s' "$out" | tail -n 1 | sed "s|$ROOT/||g" | tr '|' '/')"
    RESULTS+=("| $name | FAIL | $last |")
    echo "FAIL $name"
    printf '%s\n' "$out" | tail -n 20 | sed "s|$ROOT/||g;s/^/    /"
    FAILED=1
  fi
}

tlc_selftest() {
  java -XX:+UseParallelGC -cp tools/tla2tools.jar tlc2.TLC -workers 1 -metadir build/tlc-selftest \
    -config scripts/selftest/Tiny.cfg scripts/selftest/Tiny.tla 2>&1 | grep -q "Model checking completed. No error has been found." \
    && echo "TLC 1.7.4 runs"
}

# Phase 0: sources, model, expected results, tools
if [ "$N" -ge 0 ]; then
  run "0.upstream pinned" scripts/fetch_upstream.sh
  run "0.tla2tools pinned" scripts/fetch_tools.sh
  run "0.TLC runs" tlc_selftest
  run "0.sources marked" py scripts/check_docs.py sources
  run "0.model citations" py scripts/check_citations.py
  run "0.expected written" py scripts/check_docs.py expected
  run "0.prose style" scripts/check_prose.sh --commits
  run "0.British spelling" py scripts/check_spelling.py
  run "0.codespell" codespell --skip "./third_party,./tools,./build,./.git" .
  run "0.shellcheck" bash -c 'shellcheck scripts/*.sh && echo "shellcheck clean"'
  run "0.ruff" bash -c 'ruff check --quiet scripts refmodel && echo "ruff clean"'
fi

# Phase 1: reference model and explorer
if [ "$N" -ge 1 ]; then
  run "1.hand-worked traces" py -m unittest discover -s refmodel/tests
  run "1.explorer planted faults" py scripts/planted_faults.py explorer
fi

# Phase 2: TLA+ specification against the explorer
if [ "$N" -ge 2 ]; then
  run "2.checkers agree ($GATE_ENVS)" py scripts/run_checks.py --envs "$GATE_ENVS"
  run "2.non-vacuity" py scripts/nonvacuity.py
  run "2.spec planted faults" py scripts/planted_faults.py spec
fi

# Phase 3: conformance with the upstream C code
if [ "$N" -ge 3 ]; then
  run "3.conformance ($GATE_ENVS)" py scripts/conformance.py --envs "$GATE_ENVS" --fast --show 0
  run "3.sanitizers clean" py scripts/conformance.py --rows R1A1S1 --envs E0,E1 --variants 0 --show 0
  run "3.shim planted faults" py scripts/planted_faults.py shim
fi

# Phase 4: configuration table and readable traces
if [ "$N" -ge 4 ]; then
  run "4.traces replay" py scripts/trace.py
  run "4.configuration table" py scripts/sweep_summary.py
fi

# Phase 5: liveness and the inductive invariant for S1
if [ "$N" -ge 5 ]; then
  run "5.liveness L1 ($GATE_ENVS)" py scripts/run_liveness.py --envs "$GATE_ENVS"
  run "5.liveness non-vacuity" py scripts/run_liveness.py --nonvacuity
  run "5.S1 invariant (z3)" py proofs/s1_invariant.py prove
  run "5.S1 invariant non-vacuity" py proofs/s1_invariant.py nonvacuity
  run "5.S1 invariant cross-check ($GATE_ENVS)" py proofs/s1_invariant.py crosscheck --envs "$GATE_ENVS"
  run "5.extended boot conformance (E0)" py scripts/conformance_ext.py --envs E0 --fast --variants 0 --show 0
  run "5.normal-form soundness (E0)" py scripts/check_normalform.py --env E0
  run "5.MCUboot trailer model" py mcuboot/run.py
  run "5.phase-5 planted faults" py scripts/planted_faults.py liveness proof
fi

{
  echo ""
  echo "## Gate $N, $STAMP"
  echo ""
  echo "| Check | Result | Last line of output |"
  echo "|---|---|---|"
  printf '%s\n' "${RESULTS[@]}"
  echo ""
  if [ "$FAILED" -eq 0 ]; then echo "Gate $N: PASS"; else echo "Gate $N: FAIL"; fi
} >> "$LOG"

if [ "$FAILED" -eq 0 ]; then echo "Gate $N: PASS"; else echo "Gate $N: FAIL"; exit 1; fi
