# Build and verification entry points. See README.md and docs/verification-log.md.
#
# The dev tools (codespell, shellcheck, ruff) must be on PATH. Install them pinned with
#   pip install --require-hashes -r requirements-dev.lock
# and fetch the model checker and the upstream sources with `make tools`.

PY := python3 -I
GATE_ENVS ?= E0,E1,E2

.PHONY: help tools test checkers conformance conformance-ext normalform nonvacuity faults traces table claims liveness invariant mcuboot check sweep clean

help:
	@echo "make tools        fetch the pinned model checker and the upstream ESP-IDF sources"
	@echo "make test         run the hand-worked trace tests"
	@echo "make checkers     run the explorer and TLC on $(GATE_ENVS) and check they agree"
	@echo "make conformance  compare the explorer with the upstream C code on $(GATE_ENVS)"
	@echo "make liveness     check the liveness property L1 with both checkers on $(GATE_ENVS)"
	@echo "make invariant    prove the inductive invariant for S1 with z3 and cross-check it"
	@echo "make mcuboot      check the MCUboot trailer model (a second model, see mcuboot/)"
	@echo "make normalform   check the sequence-number fold is sound (folded vs unfolded), E0"
	@echo "make check        run every gate (0 to 5) and append to docs/verification-log.md"
	@echo "make sweep        the full cross-check over all five environments (long, run outside CI)"
	@echo "make clean        remove build artefacts (not the fetched sources or tools)"

tools:
	scripts/fetch_tools.sh
	scripts/fetch_upstream.sh

test:
	$(PY) -m unittest discover -s refmodel/tests

checkers:
	$(PY) scripts/run_checks.py --envs $(GATE_ENVS)

conformance:
	$(PY) scripts/conformance.py --envs $(GATE_ENVS) --fast

conformance-ext:
	$(PY) scripts/conformance_ext.py --envs $(GATE_ENVS) --fast

normalform:
	$(PY) scripts/check_normalform.py --env E0

nonvacuity:
	$(PY) scripts/nonvacuity.py

faults:
	$(PY) scripts/planted_faults.py

traces:
	$(PY) scripts/trace.py

table:
	$(PY) scripts/sweep_summary.py

claims:
	$(PY) scripts/check_claims.py

liveness:
	$(PY) scripts/run_liveness.py --envs $(GATE_ENVS)

invariant:
	$(PY) proofs/s1_invariant.py prove
	$(PY) proofs/s1_invariant.py crosscheck --envs $(GATE_ENVS)

mcuboot:
	$(PY) mcuboot/run.py

# The one command to verify everything. It regenerates the checkers' results, compares them with
# the upstream C code, checks the liveness property and the inductive invariant, checks every claim
# in docs/claims.md against those results, and fails if any differs.
check:
	scripts/gate.sh 5
	$(PY) scripts/check_claims.py

# The full sweep: every environment, both checkers, the C comparison and the whole table. Long.
sweep:
	scripts/full_sweep.sh

clean:
	rm -rf build
