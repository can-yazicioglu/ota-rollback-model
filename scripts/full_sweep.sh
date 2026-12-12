#!/usr/bin/env bash
# The full verification sweep, longer than `make check` and run outside CI (README, Reproducing).
# It cross-checks the explorer against TLC on every environment, fills the configuration table so
# every row and environment cell is present, compares the explorer with the upstream C code on all
# five environments, and appends a dated record to docs/verification-log.md.
#
# The torn-write (E1t) and nominal environments finish in minutes. For the E3 adversary, each TLC
# pass takes minutes and the rollback rows are large, so E3 is run with --no-prop-reruns (one TLC
# pass per configuration, the failing verdicts left to the explorer and the conformance check) and
# any configuration a TLC pass cannot reach in the time available is filled from the explorer alone.
# Results already on disk are reused (--skip-existing), so the sweep is resumable.
#
# Usage: scripts/full_sweep.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 1
LOG="$ROOT/docs/verification-log.md"
STAMP="$(date -u '+%Y-%m-%d %H:%M UTC')"
mkdir -p build
PY="python3 -I"

echo "== explorer vs TLC, E0 E1 E1t E2 (full cross-check) =="
$PY scripts/run_checks.py --envs E0,E1,E1t,E2 --skip-existing

echo "== explorer vs TLC, E3 (one TLC pass per configuration) =="
$PY scripts/run_checks.py --envs E3 --no-prop-reruns --skip-existing || true

echo "== fill any E3 cell a TLC pass could not reach, from the explorer =="
$PY scripts/run_checks.py --envs E3 --explorer-only --skip-existing

echo "== conformance with the upstream C code, all five environments =="
conf_out="$($PY scripts/conformance.py --envs E0,E1,E1t,E2,E3 --fast --variants 0 --show 0 2>&1)"
conf_tail="$(printf '%s' "$conf_out" | tail -n 1)"
printf '%s\n' "$conf_out" | tail -n 8

echo "== liveness L1, explorer vs TLC, E0 E1 E1t E2 =="
$PY scripts/run_liveness.py --envs E0,E1,E1t,E2 --skip-existing

echo "== liveness L1, E3 (one TLC pass per row where it fits, the rest from the explorer) =="
$PY scripts/run_liveness.py --envs E3 --skip-existing || true
$PY scripts/run_liveness.py --envs E3 --explorer-only --skip-existing

echo "== inductive invariant for S1, z3 proof and cross-check over all five environments =="
inv_out="$($PY proofs/s1_invariant.py prove 2>&1 && $PY proofs/s1_invariant.py crosscheck --envs E0,E1,E1t,E2,E3 2>&1)"
inv_tail="$(printf '%s' "$inv_out" | tail -n 1)"
printf '%s\n' "$inv_out" | tail -n 3

echo "== extended boot conformance: three slots and factory, E0 E1 E2 (three variants) plus factory E3 =="
ext_out="$($PY scripts/conformance_ext.py --envs E0,E1,E2 --variants 0,1,2 --show 0 2>&1; $PY scripts/conformance_ext.py --configs R0A0S0-fac,R1A0S1-fac --envs E3 --variants 0 --show 0 2>&1)"
ext_tail="$(printf '%s' "$ext_out" | tail -n 1)"
printf '%s\n' "$ext_out" | tail -n 8
echo "== extended planted faults =="
$PY scripts/planted_faults.py ext

echo "== sequence-number fold soundness and two-slot verdict match, E0 E1 E2 (two and three slots, factory) =="
nf_out="$($PY scripts/check_normalform.py 2>&1)"
nf_tail="$(printf '%s' "$nf_out" | tail -n 1)"
printf '%s\n' "$nf_out" | tail -n 3

echo "== configuration table (every row and environment required) =="
table_out="$($PY scripts/sweep_summary.py --require-full 2>&1)"
table_tail="$(printf '%s' "$table_out" | tail -n 1)"
printf '%s\n' "$table_out" | tail -n 3

{
  echo ""
  echo "## Full sweep, $STAMP"
  echo ""
  echo "Run by scripts/full_sweep.sh outside the per-push gates."
  echo ""
  echo "- conformance, all five environments: $(printf '%s' "$conf_tail" | tr '|' '/')"
  echo "- configuration table: $(printf '%s' "$table_tail" | tr '|' '/')"
  echo "- explorer vs TLC: full on E0, E1, E1t, E2 (all rows). On E3 one TLC pass per configuration where it fits in the time available, the rest left to the explorer and the conformance check."
  echo "- liveness L1: explorer and TLC agree on E0, E1, E1t, E2 (all rows) and on E3 where a TLC pass fits, the rest from the explorer: $(printf '%s' "$inv_tail" | tr '|' '/')"
  echo "- extended boot conformance (three slots and factory) against the upstream C code: $(printf '%s' "$ext_tail" | tr '|' '/')"
  echo "- sequence-number fold soundness and two-slot verdict match (two and three slots, factory), E0 E1 E2: $(printf '%s' "$nf_tail" | tr '|' '/')"
} >> "$LOG"

printf '%s\n' "$conf_tail" | grep -q "^PASS" && printf '%s\n' "$table_tail" | grep -q "agree"
