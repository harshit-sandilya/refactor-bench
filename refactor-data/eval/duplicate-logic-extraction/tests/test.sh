#!/bin/bash
# Grade /app against the task baseline with the refactor-bench graders.
mkdir -p /logs/verifier
cd /tests && PYTHONPATH=/tests/_grader python -m refactoring_environment.harbor_grade \
    --baseline /tests/_baseline --final /app --scenario /tests/scenario.yaml \
    --reference /tests/reference.json --out /logs/verifier/reward.json
[ -s /logs/verifier/reward.json ] || echo '{"reward": -1.0}' > /logs/verifier/reward.json
