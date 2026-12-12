#!/usr/bin/env bash
# Release audit (phase 8). Run from a clone of the repository. It checks the things a release must
# get right that the gates do not: the git history carries no upstream source, no secret and no
# private file, the licence and notice are present, internal links resolve, and then it runs every
# gate from scratch. It does not modify the repository.
#
# Usage: scripts/release_audit.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 1
FAILED=0

note() { printf '%s %s\n' "$1" "$2"; }
ok() { note "PASS" "$1"; }
bad() { note "FAIL" "$1"; FAILED=1; }

echo "== history: no upstream source file ever committed =="
# Any path under an esp-idf component tree would be a committed upstream source.
if git log --all --name-only --pretty=format: | sort -u | grep -E "third_party/esp-idf/|components/.*\.(c|h)$" | grep -v "conformance/shim/" >/tmp/audit_upstream 2>/dev/null; then
  bad "upstream-looking paths in history:"; sed 's/^/    /' /tmp/audit_upstream
else
  ok "no upstream source paths in history"
fi

echo "== history: no private working file committed =="
if git log --all --name-only --pretty=format: | sort -u | grep -Ei "FINDINGS|PROGRESS|LEARN|REPORT|/builds/|/private/" >/tmp/audit_private 2>/dev/null; then
  bad "private-looking paths in history:"; sed 's/^/    /' /tmp/audit_private
else
  ok "no private working files in history"
fi

echo "== history: no AI-use line, co-author trailer or session link =="
# Search commit messages, and patch content excluding this audit script, which names the markers on
# purpose (it is the detector pattern itself).
marker="co-authored-by|claude-session|generated with|assisted by (an )?ai|anthropic|openai"
msgs="$(git log --all --format='%H %s%n%b' | grep -nEi "$marker" || true)"
patches="$(git log --all -p -- . ':!scripts/release_audit.sh' | grep -nEi "^\+.*($marker)" || true)"
if [ -n "$msgs$patches" ]; then
  bad "forbidden markers in history:"; printf '%s\n' "$msgs" "$patches" | grep -vE '^$' | head -5 | sed 's/^/    /'
else
  ok "no AI-use, co-author or session markers in commit messages or added content"
fi

echo "== licence and notice =="
if grep -q "Apache License" LICENSE && grep -q "Version 2.0" LICENSE && grep -q "Apache License, Version 2.0" NOTICE; then
  ok "Apache-2.0 LICENSE and NOTICE present"
else
  bad "LICENSE or NOTICE missing or not Apache-2.0"
fi

echo "== internal links resolve =="
# A repo-internal link starts with a repo top-level directory. Bare file names (util.c) and paths
# into other repositories (components/..., results/...) are citations, checked by reading, not here.
# docs/sources.md is a bibliography of other repositories and is skipped for the same reason.
missing=0
# shellcheck disable=SC2016  # the backticks are literal markdown, not a command substitution
pattern='`(spec|refmodel|scripts|conformance|docs|\.github)/[a-zA-Z0-9_./-]+\.(md|py|tla|sh|c|h|yml)`'
while IFS= read -r path; do
  case "$path" in docs/method-analysis.md) continue ;; esac  # a census-repo doc, cited in sources.md
  [ -e "$path" ] || { echo "    missing: $path"; missing=1; }
done < <(grep -rhoE "$pattern" README.md docs/model.md docs/assumptions.md docs/claims.md docs/primer.md docs/expected.md | tr -d '`' | sort -u)
if [ "$missing" -eq 0 ]; then ok "every repo-internal link resolves"; else bad "some internal links are broken"; fi

echo "== external links (listed for manual review, not fetched) =="
grep -rhoE 'https?://[a-zA-Z0-9./_-]+' README.md docs/ CITATION.cff | sort -u | sed 's/^/    /'

echo "== secret scan over the whole history =="
if command -v gitleaks >/dev/null 2>&1; then
  if gitleaks detect --no-banner --log-opts="--all" >/tmp/audit_leaks 2>&1; then
    ok "gitleaks found no secrets in history"
  else
    bad "gitleaks reported secrets:"; tail -5 /tmp/audit_leaks | sed 's/^/    /'
  fi
else
  bad "gitleaks not on PATH"
fi

echo "== prose and spelling over the tree =="
if scripts/check_prose.sh >/dev/null 2>&1; then ok "prose style clean"; else bad "prose style"; fi
if python3 -I scripts/check_spelling.py >/dev/null 2>&1; then ok "British spelling clean"; else bad "British spelling"; fi

echo "== every gate from scratch =="
if GATE_ENVS="${GATE_ENVS:-E0,E1,E2}" scripts/gate.sh 5 >/tmp/audit_gate 2>&1; then
  ok "gates 0 to 5 pass"
else
  bad "a gate failed:"; tail -5 /tmp/audit_gate | sed 's/^/    /'
fi

echo
if [ "$FAILED" -eq 0 ]; then echo "RELEASE AUDIT: PASS"; else echo "RELEASE AUDIT: FAIL"; exit 1; fi
