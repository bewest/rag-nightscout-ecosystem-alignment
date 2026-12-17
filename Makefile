# Nightscout Alignment Workspace Makefile
# Convenience wrapper for common operations

.PHONY: gate-modules site serve site-check site-clean site-venv site-publish queue queue-status queue-validate queue-fidelity queue-check bootstrap refresh status freeze clean help validate conformance conformance-algorithms conformance-ci coverage inventory ci check submodules verify verify-refs verify-coverage verify-terminology verify-assertions verify-images sdqctl-verify-refs sdqctl-verify-all query trace traceability validate-json validate-telemetry openapi-lint workflow cli venv sdqctl-verify sdqctl-verify-parallel sdqctl-gen sdqctl-analysis sdqctl-cycle sdqctl-cycle-multi conversions hygiene-tests hygiene-unit hygiene-all verify-unit unit-tests mock-nightscout extract-vectors conformance-oref0 cgmencode-tests ns2parquet-tests terrarium terrarium-info terrarium-tiny terrarium-tiny-smoke mlflow-ui mlflow-server

# Default target
help:
	@echo "Nightscout Alignment Workspace"
	@echo ""
	@echo "Available targets:"
	@echo ""
	@echo "Repository management:"
	@echo "  make bootstrap  - Clone/update all external repositories"
	@echo "  make refresh    - Advance clean repos to latest tracked upstream commits"
	@echo "  make submodules - Checkout submodules for repos with submodules flag"
	@echo "  make status     - Show status of all repositories"
	@echo "  make freeze     - Pin all repos to current commit SHAs"
	@echo "  make clean      - Remove all external checkouts (DESTRUCTIVE)"
	@echo ""
	@echo "Validation & Testing:"
	@echo "  make validate   - Validate fixtures against shape specs"
	@echo "  make conformance- Run conformance assertions (offline)"
	@echo "  make conformance-algorithms - Run algorithm conformance suite (oref0, etc.)"
	@echo "  make conformance-ci - Run all conformance in CI mode (strict exit codes)"
	@echo "  make conversions- Run unit conversion tests"
	@echo "  make hygiene-unit  - Run hygiene tool unit tests (isolated)"
	@echo "  make verify-unit   - Run verification tool unit tests (isolated)"
	@echo "  make unit-tests    - Run all unit tests (hygiene + verify)"
	@echo "  make cgmencode-tests - Run cgmencode ML pipeline tests (66 tests)"
	@echo "  make ns2parquet-tests - Run ns2parquet pipeline tests"
	@echo "  make hygiene-tests - Run hygiene tool integration tests (real files)"
	@echo "  make hygiene-all   - Run all hygiene tests (unit + integration)"
	@echo "  make coverage   - Generate coverage matrix"
	@echo "  make inventory  - Generate workspace inventory"
	@echo "  make check      - Run all checks (linkcheck + validate + conformance)"
	@echo "  make ci         - Run full CI pipeline locally"
	@echo "  make mock-nightscout - Start mock Nightscout server (port 5555)"
	@echo ""
	@echo "Static Verification:"
	@echo "  make verify     - Run all static verification tools"
	@echo "  make verify-refs        - Verify code references resolve to files"
	@echo "  make verify-coverage    - Analyze requirement/gap coverage"
	@echo "  make verify-terminology - Sample and verify terminology matrix (15 terms)"
	@echo "  make verify-assertions  - Trace assertions to requirements"
	@echo "  make verify-images      - Check embedded markdown image links"
	@echo "  make verify-gap-duplicates - Find duplicate GAP definitions"
	@echo "  make verify-gap-freshness - Check if gaps are still open (10 sample)"
	@echo "  make verify-mapping-coverage - Check mapping doc coverage (5 sample)"
	@echo ""
	@echo "New Tools (Enhanced Traceability):"
	@echo "  make query TERM=<term>  - Search documentation for term"
	@echo "  make trace ID=<id>      - Trace requirement or gap"
	@echo "  make traceability       - Generate full traceability matrix"
	@echo "  make validate-json      - Validate JSON/YAML files"
	@echo "  make validate-telemetry - Validate Nightscout telemetry schema fixtures"
	@echo "  make workflow TYPE=<type> - Run automated workflow (quick/full/validation/verification)"
	@echo "  make cli                - Launch interactive workspace CLI"
	@echo "  make efficiency-dashboard - Show productivity metrics (last 7 days)"
	@echo ""
	@echo "sdqctl Workflows:"
	@echo "  make sdqctl-verify      - Run full verification (sequential)"
	@echo "  make sdqctl-verify-parallel - Run verification checks (parallel)"
	@echo "  make sdqctl-cycle       - Run single backlog cycle"
	@echo "  make sdqctl-cycle-multi N=5 - Run N backlog cycles"
	@echo "  make sdqctl-gen         - Run generation workflows"
	@echo "  make sdqctl-analysis    - Run analysis workflows"
	@echo ""
	@echo "Data Terrarium:"
	@echo "  make terrarium      - Build parquet data store (externals/ns-parquet/)"
	@echo "  make terrarium-info - Show summary of terrarium contents"
	@echo "  make terrarium-tiny - Build tiny smoke-test terrarium (~800KB)"
	@echo "  make terrarium-tiny-smoke - Smoke test: load tiny + verify"
	@echo "  make mlflow-ui      - Launch MLflow UI against externals/mlflow/mlflow.db"
	@echo "  make mlflow-server  - Launch local MLflow tracking server on port 5000"
	@echo ""
	@echo "Work queue (one queue, all programmes — see queue/README.md):"
	@echo "  make queue          - Regenerate queue/QUEUE.md from the manifest"
	@echo "  make queue-validate - Schema-check queue/work-queue.yaml"
	@echo "  make queue-fidelity - Prove no YAML value was silently truncated or retyped"
	@echo "  make queue-status   - Run the gates; ID=/PARCEL=/STATE= select a subset,"
	@echo "                        INTEGRATION=1 adds gates that need MongoDB"
	@echo "  make queue-coverage - Prove the manifest covers every open register entry"
	@echo "  make queue-check    - Prove QUEUE.md is not stale AND the register is covered (CI)"
	@echo "  make queue-vacuity  - Run each gate's negative control; report gates that"
	@echo "                        cannot fail. SLOW=1 adds the branch ablations"
	@echo ""
	@echo "Static site (MkDocs Material, local only, noindex — see tools/site/README.md):"
	@echo "  make site          - Stage git-tracked docs and build build/site/"
	@echo "                        (key: SITE_PSEUDONYM_KEY, or ~/.config/nightscout-alignment/pseudonym.key)"
	@echo "  make serve         - Build, then serve build/site/ on 127.0.0.1:$(SITE_PORT)"
	@echo "                        (SITE_PORT= to change)"
	@echo "  make site-check    - Build, then fail unless every page is noindex and"
	@echo "                        robots.txt disallows all"
	@echo "  make site-clean    - Remove the site build output"
	@echo "  make site-publish  - Build, check, and commit build/site on top of origin/gh-pages"
	@echo "  make diagrams-check - Parse every mermaid block in tracked docs with the"
	@echo "                        mermaid version the site pins (headless Chrome)"
	@echo "                        in ../rag-alignment-gh-pages; prints a plain push command."
	@echo "                        DRY_RUN=1 stages without committing; PURGE=1 makes a fresh"
	@echo "                        one-commit orphan instead (needs a force-push, with a lease)"
	@echo ""
	@echo "  make help       - Show this help message"
	@echo ""
	@echo "To add a new repo:"
	@echo "  ./tools/bootstrap.py add <name> <url> [ref]"
	@echo ""
	@echo "To remove a repo:"
	@echo "  ./tools/bootstrap.py remove <name> [--delete]"

# Clone/update all repositories from lockfile
bootstrap:
	@echo "Bootstrapping workspace..."
	@python3 tools/bootstrap.py bootstrap

# Show status of all repositories
status:
	@python3 tools/bootstrap.py status

# Advance repos to latest tracked upstream commits and update lockfile
refresh:
	@echo "Refreshing repository states..."
	@python3 tools/bootstrap.py refresh

# Checkout submodules for repos with submodules flag
submodules:
	@echo "Checking out submodules..."
	@python3 tools/checkout_submodules.py all

# Freeze current SHAs to lockfile
freeze:
	@echo "Freezing repository states..."
	@python3 tools/bootstrap.py freeze

# Remove all external checkouts
clean:
	@echo "This will delete all cloned repositories in externals/"
	@read -p "Are you sure? [y/N] " confirm && [ "$$confirm" = "y" ] || exit 1
	@rm -rf externals/*
	@touch externals/.keep
	@echo "Cleaned externals/"

# Validate fixtures against shape specs
validate:
	@echo "Validating fixtures..."
	@python3 tools/validate_fixtures.py

# Run conformance assertions (offline mode)
conformance:
	@echo "Running conformance tests..."
	@python3 tools/run_conformance.py

# Run algorithm conformance suite (oref0, aaps, loop)
conformance-algorithms:
	@echo "Running algorithm conformance suite..."
	@python3 tools/conformance_suite.py

# Run all conformance in CI mode (strict exit codes)
conformance-ci:
	@echo "Running conformance suite in CI mode..."
	@python3 tools/run_conformance.py
	@python3 tools/conformance_suite.py --ci

# Generate coverage matrix
coverage:
	@echo "Generating coverage matrix..."
	@python3 tools/gen_coverage.py

# Generate workspace inventory
inventory:
	@echo "Generating workspace inventory..."
	@python3 tools/gen_inventory.py

# Run all checks (quick validation)
check: validate conformance
	@echo "Running link check..."
	@python3 tools/linkcheck.py
	@echo ""
	@echo "All checks passed!"

# Run unit conversion tests
conversions:
	@echo "Running unit conversion tests..."
	@python3 tools/test_conversions.py

# Test hygiene tools (integration tests against real files)
hygiene-tests:
	@echo "Running hygiene tool integration tests..."
	@python3 tools/test_hygiene_tools.py

# Unit tests for hygiene tools (isolated parsing logic)
hygiene-unit:
	@echo "Running hygiene tool unit tests..."
	@python3 tools/test_hygiene_tools_unit.py

# Unit tests for verification tools (isolated parsing logic)
verify-unit:
	@echo "Running verification tool unit tests..."
	@python3 tools/test_verify_tools_unit.py

# All hygiene tests (unit + integration)
hygiene-all:
	@echo "Running all hygiene tests..."
	@python3 tools/test_hygiene_tools_unit.py
	@python3 tools/test_hygiene_tools.py

# All unit tests (hygiene + verify)
unit-tests:
	@echo "Running all unit tests..."
	@python3 tools/test_hygiene_tools_unit.py
	@python3 tools/test_verify_tools_unit.py
	@python3 tools/cgmencode/test_cgmencode.py

# cgmencode ML pipeline tests (schema, data, models, training, evaluation)
cgmencode-tests:
	@echo "Running cgmencode ML pipeline tests..."
	@python3 tools/cgmencode/test_cgmencode.py

mlflow-ui:
	@echo "Starting MLflow UI at http://127.0.0.1:5001"
	@mkdir -p externals/mlflow/artifacts
	@python3 -m mlflow ui --backend-store-uri "sqlite:///$$(pwd)/externals/mlflow/mlflow.db" --host 127.0.0.1 --port 5001

mlflow-server:
	@echo "Starting MLflow server at http://127.0.0.1:5000"
	@mkdir -p externals/mlflow/artifacts
	@python3 -m mlflow server \
		--backend-store-uri "sqlite:///$$(pwd)/externals/mlflow/mlflow.db" \
		--artifacts-destination "$$(pwd)/externals/mlflow/artifacts" \
		--host 127.0.0.1 --port 5000

# Production-pipeline tests, partitioned by speed (see
# tools/cgmencode/production/conftest.py for the unit/integration split).
production-tests-unit:
	@echo "Running production unit tests (~1 min)..."
	@python3 -m pytest tools/cgmencode/production/ -m unit -q

production-tests-integration:
	@echo "Running production integration tests (~4 min)..."
	@python3 -m pytest tools/cgmencode/production/ -m integration -q

production-tests:
	@echo "Running full production test suite (~5 min)..."
	@python3 -m pytest tools/cgmencode/production/ -q

ns2parquet-tests:
	@echo "Running ns2parquet tests..."
	@python3 -m pytest tools/ns2parquet/test_ns2parquet.py -v

# Start mock Nightscout server
mock-nightscout:
	@echo "Starting mock Nightscout server on port 5555..."
	@python3 tools/mock_nightscout.py --port 5555

# Extract conformance vectors from AAPS
extract-vectors:
	@echo "Extracting conformance vectors from AAPS..."
	@python3 tools/extract_vectors.py --limit 85

conformance-oref0:
	@echo "Running oref0 conformance tests..."
	@cd externals/oref0 && npm install --silent 2>/dev/null || true
	@node conformance/runners/oref0-runner.js --quiet

# Full CI pipeline
ci: check coverage verify hygiene-all
	@echo ""
	@echo "Checking Python syntax..."
	@python3 -m compileall tools/
	@echo ""
	@echo "CI pipeline complete!"

# Static verification tools (no external runtime required)
# Uses - prefix to continue even if individual tools find issues
verify:
	@echo "Running static verification suite..."
	@echo ""
	@echo "=== Verifying code references ==="
	-@python3 tools/verify_refs.py
	@echo ""
	@echo "=== Analyzing coverage ==="
	-@python3 tools/verify_coverage.py
	@echo ""
	@echo "=== Checking terminology consistency ==="
	-@python3 tools/verify_terminology.py
	@echo ""
	@echo "=== Tracing assertions ==="
	-@python3 tools/verify_assertions.py
	@echo ""
	@echo "=== Finding duplicate GAP definitions ==="
	-@python3 tools/find_gap_duplicates.py
	@echo ""
	@echo "Verification complete. See traceability/*.md for detailed reports."

# Individual verification targets (will fail on issues for CI use)
verify-refs:
	@echo "Verifying code references..."
	@python3 tools/verify_refs.py

verify-coverage:
	@echo "Analyzing coverage..."
	@python3 tools/verify_coverage.py

verify-assertions:
	@echo "Tracing assertions..."
	@python3 tools/verify_assertions.py

verify-gap-duplicates:
	@echo "Finding duplicate GAP definitions..."
	@python3 tools/find_gap_duplicates.py

verify-terminology:
	@echo "Sampling terminology matrix for verification..."
	@python3 tools/sample_terminology.py --sample-size 15

verify-gap-freshness:
	@echo "Checking gap freshness (sample of 10)..."
	@python3 tools/verify_gap_freshness.py --sample 10

verify-mapping-coverage:
	@echo "Checking mapping doc coverage (sample of 5)..."
	@python3 tools/verify_mapping_coverage.py --sample 5

verify-images:
	@echo "Checking embedded markdown image links..."
	@python3 tools/check_markdown_images.py

efficiency-dashboard:
	@python3 tools/efficiency_dashboard.py --days 7

# sdqctl-based verification (preferred when sdqctl available)
sdqctl-verify-refs:
	@echo "Verifying code references (sdqctl)..."
	@. ./activate-sdqctl.sh && sdqctl verify refs -v

sdqctl-verify-all:
	@echo "Running full verification suite (sdqctl)..."
	@. ./activate-sdqctl.sh && sdqctl verify all -v

# New tooling targets

# Interactive query tool
query:
	@python3 tools/query_workspace.py --search "$(TERM)"

# Trace requirement or gap
trace:
	@python3 tools/query_workspace.py --req "$(ID)" || python3 tools/query_workspace.py --gap "$(ID)"

# Generate full traceability matrix
traceability:
	@echo "Generating traceability matrix..."
	@python3 tools/gen_traceability.py

# Validate JSON and YAML files
validate-json:
	@echo "Validating JSON/YAML files..."
	@python3 tools/validate_json.py

validate-telemetry:
	@echo "Validating Nightscout telemetry schema fixtures..."
	@python3 tools/validate_telemetry_schema.py

# Lint specs/openapi/*.yaml and specs/openapi/proposed/*.yaml against the OpenAPI specification and Redocly's
# recommended rules (config: redocly.yaml). validate-json only checks that
# the top-level keys exist. Needs Node; npx fetches the pinned CLI.
REDOCLY_CLI ?= npx -y @redocly/cli@1.34.0
OPENAPI_SPECS ?= $(wildcard specs/openapi/*.yaml specs/openapi/proposed/*.yaml)
openapi-lint:
	@$(REDOCLY_CLI) lint --format=summary $(OPENAPI_SPECS)

# Run automated workflows
workflow:
	@echo "Running $(TYPE) workflow..."
	@python3 tools/run_workflow.py --workflow $(TYPE)

# Interactive CLI
cli:
	@python3 tools/workspace_cli.py

# Python venv with sdqctl
venv:
	@if [ ! -d .venv ]; then \
		echo "Creating venv..."; \
		python3 -m venv .venv; \
		.venv/bin/pip install --quiet click pyyaml rich pydantic; \
	fi
	@echo "Activate with: source activate-sdqctl.sh"

# sdqctl workflow targets
sdqctl-verify:
	@echo "Running verification workflows..."
	@source activate-sdqctl.sh && sdqctl run workflows/full-verification.conv

sdqctl-verify-parallel:
	@echo "Running verification workflows (parallel)..."
	@source activate-sdqctl.sh && sdqctl flow workflows/verify-*.conv --parallel 4

sdqctl-gen:
	@echo "Running generation workflows..."
	@source activate-sdqctl.sh && sdqctl flow workflows/gen-*.conv

sdqctl-analysis:
	@echo "Running analysis workflows..."
	@source activate-sdqctl.sh && sdqctl flow workflows/gap-detection.conv workflows/cross-project-alignment.conv

sdqctl-cycle:
	@echo "Running single backlog cycle..."
	@source activate-sdqctl.sh && sdqctl iterate workflows/orchestration/backlog-cycle-v2.conv

sdqctl-cycle-multi:
	@echo "Running $(N) backlog cycles..."
	@source activate-sdqctl.sh && sdqctl iterate workflows/orchestration/backlog-cycle-v2.conv -n $(N)


# Algorithm conformance runners
.PHONY: aaps-runner aaps-runner-deps

KOTLIN_VERSION=2.0.21
JSON_VERSION=20231013

aaps-runner-deps:
	@echo "Setting up Kotlin build dependencies..."
	@mkdir -p .build
	@if [ ! -d ".build/kotlinc" ]; then \
		echo "Downloading Kotlin $(KOTLIN_VERSION)..."; \
		curl -sL https://github.com/JetBrains/kotlin/releases/download/v$(KOTLIN_VERSION)/kotlin-compiler-$(KOTLIN_VERSION).zip -o .build/kotlin.zip; \
		unzip -q .build/kotlin.zip -d .build; \
		rm .build/kotlin.zip; \
	fi
	@if [ ! -f ".build/json-$(JSON_VERSION).jar" ]; then \
		echo "Downloading org.json $(JSON_VERSION)..."; \
		curl -sL https://repo1.maven.org/maven2/org/json/json/$(JSON_VERSION)/json-$(JSON_VERSION).jar -o .build/json-$(JSON_VERSION).jar; \
	fi
	@echo "Dependencies ready in .build/"

aaps-runner: aaps-runner-deps
	@echo "Compiling aaps-runner.kt..."
	.build/kotlinc/bin/kotlinc conformance/runners/aaps-runner.kt \
		-include-runtime -cp .build/json-$(JSON_VERSION).jar \
		-d .build/aaps-runner.jar
	@echo "Built: .build/aaps-runner.jar"
	@echo "Run with: java -cp .build/aaps-runner.jar:.build/json-$(JSON_VERSION).jar app.aaps.conformance.Aaps_runnerKt"


# ── Test Harness ─────────────────────────────────────────────────────

HARNESS_DIR := tools/test-harness
HARNESS := cd $(HARNESS_DIR) && node harness.js

harness-deps:
	@cd $(HARNESS_DIR) && npm install --quiet 2>/dev/null

harness-validate: harness-deps ## Layer 0: Validate vectors, adapters, input assembly
	$(HARNESS) --layer validate

harness-equivalence: harness-deps ## Layer 1: Algorithm equivalence testing
	$(HARNESS) --layer equivalence

harness-benchmark: harness-deps ## Layer 2: Cross-algorithm benchmarking
	$(HARNESS) --layer benchmark

harness-research: harness-deps ## Layer 3: R&D with agent effects
	$(HARNESS) --layer research --agents exercise

harness-quick: harness-deps ## Quick: L0 validate + L1 equivalence (10 vectors)
	$(HARNESS) --layer validate
	$(HARNESS) --layer equivalence --limit 10

harness-ci: harness-deps ## Full harness CI pipeline
	$(HARNESS) --layer validate
	$(HARNESS) --layer equivalence --json > $(HARNESS_DIR)/results/equivalence.json || true
	@echo "Results: $(HARNESS_DIR)/results/equivalence.json"

# ── In-Silico Simulation Targets ─────────────────────────────────────
INSIL_DIR  := tools/aid-autoresearch
INSIL_VECS := conformance/in-silico/vectors

in-silico-cgmsim: ## Generate SIM-* vectors using CGMSIM engine (default)
	@echo "Generating CGMSIM vectors..."
	@node $(INSIL_DIR)/in-silico-bridge.js --scenario all --mode both --vectors
	@echo "Vectors written to $(INSIL_VECS)/"

in-silico-uva: ## Generate SIM-* vectors using UVA/Padova engine
	@echo "Generating UVA/Padova vectors..."
	@node $(INSIL_DIR)/in-silico-bridge.js --engine uva-padova --scenario all --mode both --vectors
	@echo "Vectors written to $(INSIL_VECS)/"

in-silico-uva-noisy: ## Generate UVA/Padova vectors with Facchinetti sensor noise
	@echo "Generating UVA/Padova + Facchinetti sensor noise vectors..."
	@node $(INSIL_DIR)/in-silico-bridge.js --engine uva-padova --sensor facchinetti --scenario all --mode both --vectors
	@echo "Vectors written to $(INSIL_VECS)/"

sweep-uva-250: ## Generate 250 virtual patients with wide parameter ranges (UVA/Padova)
	@echo "Generating 250 virtual patients (UVA/Padova, wide parameter sweep)..."
	@mkdir -p externals/sweep-uva-250
	python3 -m tools.cgmencode.generate_training_data \
		--n-patients 250 --engine uva-padova --scenarios all --modes both \
		--output-dir externals/sweep-uva-250
	@echo "Sweep data written to externals/sweep-uva-250/"

# ── Gen-2 Multi-Task Training Targets ────────────────────────────────

train-gen2-pretrain: ## Stage 1: Pre-train 16-feature GroupedEncoder on synthetic data (forecast-only)
	@echo "Gen-2 Stage 1: Synthetic pre-training (16-feat, forecast-only)..."
	python3 -m tools.cgmencode.train --model grouped --epochs 50 --batch 64 \
		--window 24 --patience 15 --lr 1e-3 \
		--source conformance --data externals/sweep-uva-250 \
		--output checkpoints/gen2_pretrain.pth
	@echo "Stage 1 checkpoint: checkpoints/gen2_pretrain.pth"

train-gen2-finetune: ## Stage 2: Multi-task fine-tune on real patient data (all 4 heads)
	@echo "Gen-2 Stage 2: Multi-task fine-tuning on real data..."
	python3 -m tools.cgmencode.train --model grouped --multitask \
		--epochs 50 --batch 32 --lr 3e-4 --patience 15 --window 24 \
		--patients-dir externals/ns-data/patients \
		--pretrained checkpoints/gen2_pretrain.pth \
		--output checkpoints/gen2_multitask.pth
	@echo "Stage 2 checkpoint: checkpoints/gen2_multitask.pth"

train-gen2: train-gen2-pretrain train-gen2-finetune ## Full Gen-2 training pipeline (Stage 1 + Stage 2)

eval-gen2: ## Evaluate Gen-2 model on all 4 validation suites
	@echo "Evaluating Gen-2 model on verification data..."
	python3 -m tools.cgmencode.run_experiment gen2-eval \
		--patients-dir externals/ns-data/patients
	@echo "Results in externals/experiments/exp_gen2_eval.json"

score-in-silico: ## Score algorithms against SIM-* vectors
	@echo "Scoring algorithms against in-silico vectors..."
	@node $(INSIL_DIR)/score-in-silico.js
	@echo ""

in-silico-smoke: ## Quick smoke test: assert BG ranges across all engines
	@node $(INSIL_DIR)/smoke-test-engines.js

# ── Cross-Validation Targets ─────────────────────────────────────────
XVAL_ADAPTERS := adapters/oref0-js,adapters/t1pal-oref0-swift
XVAL_VECTORS  := ../../conformance/t1pal/vectors/oref0-endtoend

xval-iob: harness-deps ## IOB curve isolation: compare IOB calculations across implementations
	@cd $(HARNESS_DIR) && node iob-isolation.js \
		--adapters $(XVAL_ADAPTERS) --vectors $(XVAL_VECTORS) --limit 10

xval-predictions: harness-deps ## Prediction trajectory alignment across implementations
	@cd $(HARNESS_DIR) && node prediction-alignment.js \
		--adapters $(XVAL_ADAPTERS) --vectors $(XVAL_VECTORS) --limit 10

xval-ground-truth: harness-deps ## Compare adapter output against captured ground-truth predBGs
	@cd $(HARNESS_DIR) && node prediction-alignment.js \
		--adapters adapters/oref0-js --vectors $(XVAL_VECTORS) --ground-truth --limit 10

xval-converge: harness-deps ## Autonomous convergence loop (run until stable)
	@cd $(HARNESS_DIR) && node convergence-loop.js \
		--adapters $(XVAL_ADAPTERS) --vectors $(XVAL_VECTORS) \
		--max-iterations 5 --target-convergence 0.95

xval-quick: harness-deps ## Quick cross-validation: IOB + predictions (10 vectors)
	@cd $(HARNESS_DIR) && node iob-isolation.js \
		--adapters $(XVAL_ADAPTERS) --vectors $(XVAL_VECTORS) --limit 10
	@cd $(HARNESS_DIR) && node prediction-alignment.js \
		--adapters $(XVAL_ADAPTERS) --vectors $(XVAL_VECTORS) --limit 10

xval-full: harness-deps ## Full cross-validation: all vectors, all comparisons, JSON reports
	@mkdir -p $(HARNESS_DIR)/results
	@cd $(HARNESS_DIR) && node iob-isolation.js \
		--adapters $(XVAL_ADAPTERS) --vectors $(XVAL_VECTORS) --json \
		> results/iob-isolation.json || true
	@cd $(HARNESS_DIR) && node prediction-alignment.js \
		--adapters $(XVAL_ADAPTERS) --vectors $(XVAL_VECTORS) --json \
		> results/prediction-alignment.json || true
	@cd $(HARNESS_DIR) && node convergence-loop.js \
		--adapters $(XVAL_ADAPTERS) --vectors $(XVAL_VECTORS) \
		--json --report-dir results/convergence \
		> results/convergence-summary.json || true
	@echo "Results in $(HARNESS_DIR)/results/"

# ── Focused Swift Algorithm Validation ──────────────────────────
# Build adapter + run cross-validation without full swift test suite

ADAPTER_CLI := tools/t1pal-adapter-cli

xval-build: ## Rebuild Swift adapter CLI (incremental, ~2s)
	@echo "Building Swift adapter..."
	@cd $(ADAPTER_CLI) && swift build 2>&1 | tail -3

xval-validate: xval-build ## Build adapter + run full cross-validation (100 vectors)
	@echo ""
	@echo "Running cross-validation (100 vectors)..."
	@cd $(HARNESS_DIR) && node prediction-alignment.js \
		--adapters $(XVAL_ADAPTERS) --vectors $(XVAL_VECTORS) || true
	@echo ""
	@echo "Decision metrics:"
	@cd $(HARNESS_DIR) && node prediction-alignment.js \
		--adapters $(XVAL_ADAPTERS) --vectors $(XVAL_VECTORS) --json \
		> /tmp/xval-results.json 2>/dev/null; \
	node summarize-xval.js /tmp/xval-results.json || true

xval-smoke: xval-build ## Build adapter + quick 10-vector smoke test
	@echo ""
	@echo "Smoke test (10 vectors)..."
	@cd $(HARNESS_DIR) && node prediction-alignment.js \
		--adapters $(XVAL_ADAPTERS) --vectors $(XVAL_VECTORS) --limit 10 || true

.PHONY: aaps-xval aaps-smoke
aaps-xval: ## Run AAPS-JS vs oref0-JS cross-validation (100 vectors)
	@echo ""
	@echo "AAPS cross-validation (100 vectors)..."
	@cd $(HARNESS_DIR) && node aaps-xval.js

aaps-smoke: ## Quick AAPS-JS vs oref0-JS smoke test (10 vectors)
	@echo ""
	@echo "AAPS smoke test (10 vectors)..."
	@cd $(HARNESS_DIR) && node aaps-xval.js --count 10

.PHONY: three-way-xval three-way-smoke
three-way-xval: xval-build ## Run 3-way cross-validation: oref0-JS vs AAPS-JS vs Swift (100 vectors)
	@echo ""
	@echo "3-way cross-validation (100 vectors)..."
	@cd $(HARNESS_DIR) && node three-way-xval.js

three-way-smoke: xval-build ## Quick 3-way smoke test (10 vectors)
	@echo ""
	@echo "3-way smoke test (10 vectors)..."
	@cd $(HARNESS_DIR) && node three-way-xval.js --count 10

.PHONY: loop-xval loop-smoke
loop-xval: xval-build ## Run Loop cross-validation: Loop-Community vs Loop-Tidepool vs oref0 (100 vectors)
	@echo ""
	@echo "Loop cross-validation (100 vectors)..."
	@cd $(HARNESS_DIR) && node loop-xval.js

loop-smoke: xval-build ## Quick Loop smoke test (10 vectors)
	@echo ""
	@echo "Loop smoke test (10 vectors)..."
	@cd $(HARNESS_DIR) && node loop-xval.js --count 10

# ── Data Terrarium ──────────────────────────────────────────────────
NS_DATA     ?= externals/ns-data/patients
NS_PARQUET  ?= externals/ns-parquet
ODC_DATA    ?= /home/bewest/Downloads/openaps-data-commons-2023-samples

terrarium: ## Build parquet data store from ns-data JSON
	@echo "Building data terrarium → $(NS_PARQUET)/"
	@python3 -m tools.ns2parquet convert-all \
		--patients-dir $(NS_DATA) \
		--subset both \
		--output $(NS_PARQUET)
	@if [ -d "$(ODC_DATA)" ]; then \
		echo "Appending OpenAPS Data Commons patients..."; \
		python3 -m tools.ns2parquet convert-odc \
			--odc-dir "$(ODC_DATA)" \
			--output $(NS_PARQUET)/training; \
	fi
	@cp tools/ns2parquet/terrarium-README.md $(NS_PARQUET)/README.md
	@python3 -c "\
import json, datetime, subprocess, os; \
sha = subprocess.check_output(['git', 'rev-parse', 'HEAD']).decode().strip(); \
patients = sorted(d for d in os.listdir('$(NS_DATA)') if os.path.isdir(os.path.join('$(NS_DATA)', d))); \
json.dump({'built': datetime.datetime.utcnow().isoformat() + 'Z', 'git_sha': sha, 'source': '$(NS_DATA)', 'patients': patients}, \
  open('$(NS_PARQUET)/manifest.json', 'w'), indent=2); \
print('  Wrote manifest.json')"
	@echo ""
	@python3 -m tools.ns2parquet info -i $(NS_PARQUET)/training --detail
	@echo ""
	@echo "Terrarium ready: $(NS_PARQUET)/"

terrarium-info: ## Show summary of terrarium contents
	@echo "Training:"
	@python3 -m tools.ns2parquet info -i $(NS_PARQUET)/training --detail
	@echo ""
	@echo "Verification:"
	@python3 -m tools.ns2parquet info -i $(NS_PARQUET)/verification --detail

NS_PARQUET_TINY ?= externals/ns-parquet-tiny

terrarium-tiny: ## Build tiny terrarium for smoke tests (~800KB, 2 patients, 7 days)
	@echo "Building tiny terrarium → $(NS_PARQUET_TINY)/"
	@python3 -m tools.ns2parquet.tiny_terrarium \
		--input $(NS_PARQUET)/training \
		--output $(NS_PARQUET_TINY)/training \
		--patients a,b --days 7

terrarium-tiny-smoke: ## Smoke test: load tiny terrarium + build PK features
	@python3 -c "\
import time, sys; sys.path.insert(0, 'tools'); \
from cgmencode.real_data_adapter import load_parquet_patients; \
t0 = time.perf_counter(); \
patients = load_parquet_patients('$(NS_PARQUET_TINY)/training', verbose=False); \
elapsed = time.perf_counter() - t0; \
ok = all(p['grid'].shape[1]==8 and p['pk'].shape[1]==8 and p['df'].attrs.get('isf_schedule') for p in patients); \
n_rows = sum(len(p['df']) for p in patients); \
print(f'  {len(patients)} patients, {n_rows:,} rows, {elapsed*1000:.0f}ms — {\"PASS\" if ok else \"FAIL\"}')"

# ─── Schema evidence pipeline (tools/nsschema) ──────────────────────────
# Measures what the Nightscout document model actually is, reconciles that
# against specs/openapi/, and generates every typed artifact from the one
# reconciled model. See tools/nsschema/README.md.
.PHONY: schema schema-census schema-reconcile schema-model schema-emit \
        schema-impact schema-impact-smoke schema-drift schema-verify \
        schema-scan-pii schema-sanitize schema-attribute \
        schema-quirks schema-quirks-check schema-decompose \
        schema-nocturne schema-dosing schema-vendors schema-observability \
        schema-sync-model schema-sync-cost schema-effects schema-sensitivity \
        schema-primitives schema-settings \
        schema-code-model schema-code-drift schema-vendor-drift \
        schema-test schema-clean schema-postgres-report

PY ?= python3
NSSCHEMA = PYTHONPATH=tools $(PY) -m nsschema

## schema: full pipeline — census, reconcile, model, emit, impact, drift
schema: schema-census schema-reconcile schema-sensitivity schema-code-model \
        schema-model schema-quirks schema-emit schema-coercion-drift \
        schema-impact schema-drift schema-code-drift schema-vendor-drift

## schema-census: walk the raw corpus (~4 min over ~2.5 GB of JSON)
schema-census:
	@echo "Censusing raw Nightscout corpus..."
	@$(NSSCHEMA).census

## schema-reconcile: compare the census against specs/openapi/
schema-reconcile:
	@$(NSSCHEMA).diff

## schema-code-model: models for the five collections with no census, read
## from the server source. Also emits specs/nsschema/server-indexes.json,
## which schema-model needs. Requires a cgm-remote-monitor checkout: it looks
## in externals/work/crm-seam then externals/cgm-remote-monitor-official, and
## honours NSSCHEMA_SERVER_SOURCE or --source.
schema-code-model:
	@$(NSSCHEMA).code_model

## schema-code-drift: fail if the server source no longer declares what the
## code-derived models record. The counterpart of schema-verify: that checks
## emitters against models, this checks models against the code.
schema-code-drift:
	@$(NSSCHEMA).code_model --check --cross-check

## schema-vendor-drift: fail if the PostgreSQL DDL the server SHIPS is not the
## DDL this repo emits. The server cannot depend on this repo at runtime, so
## T2.5 vendored a copy -- and a copy with nothing checking it is a schema that
## drifts silently.
schema-vendor-drift:
	@$(NSSCHEMA).vendor_drift

## schema-model: merge spec + evidence into the reconciled model
schema-model:
	@$(NSSCHEMA).model

## schema-emit: generate JSON Schema, mongoose, zod/TS, Arrow, coercion and docs
schema-emit:
	@$(NSSCHEMA).emit.jsonschema_emit
	@$(NSSCHEMA).emit.mongoose_emit
	@$(NSSCHEMA).emit.zod_emit
	@$(NSSCHEMA).emit.pyarrow_emit
	@$(NSSCHEMA).emit.coercion_emit
	@$(NSSCHEMA).emit.fieldref_emit
	@$(NSSCHEMA).emit.postgres_emit

## schema-coercion-drift: where the shipping query walkers disagree with the model
schema-coercion-drift:
	@$(NSSCHEMA).emit.coercion_emit --drift

## schema-coercion-vendor: refresh the copy of the coercion table that ships
## inside a cgm-remote-monitor checkout. cgm-remote-monitor has to carry the
## table to load it at runtime while this repo owns the emitter (decision D12),
## so the two copies need re-syncing whenever a model changes. Point CRM at the
## checkout; tools/nsschema/test_coercion.py fails if the copies diverge.
CRM ?= externals/work/crm-bf-coercion
schema-coercion-vendor:
	@$(NSSCHEMA).emit.coercion_emit --bundle $(CRM)/lib/server/query-coercion.json

## schema-postgres-report: emitted index set vs {M} §6.7, and the type divergences
schema-postgres-report:
	@$(NSSCHEMA).emit.postgres_emit --report

## schema-impact: replay the corpus through every strictness policy (Ajv)
schema-impact:
	@cd tools/nsschema && npm install --silent --no-audit --no-fund
	@node --max-old-space-size=12288 tools/nsschema/replay.js \
		--out reports/schema-census/impact.json

## schema-impact-smoke: same, capped at 3000 documents per source
schema-impact-smoke:
	@node tools/nsschema/replay.js --max-docs 3000 \
		--out reports/schema-census/impact-smoke.json

## nsprobe-test: the external-data probe kit, on synthetic data only
.PHONY: nsprobe-test nsprobe-baseline
nsprobe-test:
	@$(PY) -m pytest tools/nsprobe/test_nsprobe.py -q

## nsprobe-baseline: run the probes over this repo's 2026-04-01 snapshot and
## refresh reports/nsprobe/baseline/ (the numbers a data holder compares with).
## The pseudonymised copy and its site key go to NSPROBE_WORK, never the repo.
NSPROBE_WORK ?= $(or $(TMPDIR),/tmp)/nsprobe-baseline
nsprobe-baseline:
	@rm -rf $(NSPROBE_WORK) && mkdir -p $(NSPROBE_WORK)/src
	@for d in externals/ns-data/patients/*/; do \
		ln -s "$(CURDIR)/$${d}raw" $(NSPROBE_WORK)/src/$$(basename $$d); done
	@PYTHONPATH=tools $(PY) -m nsprobe layout --src $(NSPROBE_WORK)/src \
		--dest $(NSPROBE_WORK)/corpus --key $(NSPROBE_WORK)/private/key.json >/dev/null
	@PYTHONPATH=tools $(PY) -m nsprobe run --root $(NSPROBE_WORK)/corpus \
		--out $(NSPROBE_WORK)/out --contributor alignment-11 2>/dev/null
	@rm -f reports/nsprobe/baseline/*.json && mkdir -p reports/nsprobe/baseline
	@cp $(NSPROBE_WORK)/out/nsprobe/*.json reports/nsprobe/baseline/
	@PYTHONPATH=tools $(PY) -m nsprobe check reports/nsprobe/baseline

## schema-verify: fail if a committed generated artifact drifted from its model
schema-verify:
	@$(NSSCHEMA).verify_generated

## schema-scan-pii: check committed captured-document files for personal data
SANITIZE_TARGETS = $(shell git ls-files 'tools/ns2parquet/fixtures/*.json' \
	'tools/ns2parquet/fixtures/**/*.json' 'conformance/**/*.json' \
	'specs/fixtures/**/*.json')

schema-scan-pii:
	@$(NSSCHEMA).scan_pii --count \
		--baseline tools/nsschema/pii-baseline.tsv \
		$(or $(FILES),$(SANITIZE_TARGETS))

## schema-sanitize: mask personal data in captured-document files
schema-sanitize:
	@$(NSSCHEMA).sanitize --write $(or $(FILES),$(SANITIZE_TARGETS))

## schema-attribute: which ecosystem projects serialize each field (slow, ~10 min)
schema-attribute:
	@$(NSSCHEMA).attribute

## schema-quirks: measure the quirks registry against the corpus
schema-quirks:
	@$(NSSCHEMA).quirks

## schema-quirks-check: fail if a quirks registry claim no longer holds
schema-quirks-check:
	@$(NSSCHEMA).quirks --check

## schema-decompose: can a granular-primitive model express the corpus?
schema-decompose:
	@$(NSSCHEMA).decompose

## schema-nocturne: what Nocturne's typed model retains, captures or drops
schema-nocturne:
	@$(NSSCHEMA).nocturne_model

## schema-dosing: which dosing inputs are recoverable from Nightscout
schema-dosing:
	@$(NSSCHEMA).dosing_inputs --check

## schema-vendors: what each AID system declares it can write to devicestatus
schema-vendors:
	@$(NSSCHEMA).vendor_surface

## schema-observability: score real sites against the observability profile
schema-observability:
	@$(NSSCHEMA).observability

## schema-sync-model: generate controller state-model registrations
schema-sync-model:
	@$(NSSCHEMA).sync_model

## schema-sync-cost: what a controller's Nightscout sync costs on the wire
schema-sync-cost:
	@$(NSSCHEMA).sync_cost

## schema-effects: can a temporary effect be separated from its motivation?
schema-effects:
	@$(NSSCHEMA).effects

## schema-sensitivity: derive field sensitivity labels and projection coverage
schema-sensitivity:
	@$(NSSCHEMA).sensitivity

## schema-primitives: generate the primitive catalogue with evidence grading
schema-primitives:
	@$(NSSCHEMA).primitives

## schema-settings: generate the ControllerSettings document schema
schema-settings:
	@$(NSSCHEMA).settings_schema

## schema-drift: check tools/ns2parquet against the measured wire model
schema-drift:
	@$(NSSCHEMA).emit.ns2parquet_drift

## schema-test: unit tests for the evidence pipeline and the emitters
schema-test:
	@$(PY) -m pytest tools/nsschema/test_nsschema.py tools/nsschema/test_coercion.py -q

schema-clean:
	@rm -rf specs/generated specs/jsonschema/generated reports/schema-census

# ─── Work queue (tools/queue) ───────────────────────────────────────────
# ONE executable queue across every programme — Phase 0, the modernization
# release train, the open backfix-register entries and the multitenancy work.
# The maintainer chose a manifest with a generated view over a hand-maintained
# Markdown table for one reason: a hand-maintained `state` column is an
# ASSERTION, and `make queue-status` is a MEASUREMENT. See queue/README.md.
#
# queue/work-queue.yaml  source of truth, hand-edited
# queue/QUEUE.md         GENERATED — never hand-edit, `make queue` rewrites it
# tools/queue/gates/     the gate scripts, one measurement each
.PHONY: queue queue-status queue-validate queue-fidelity queue-check queue-coverage queue-vacuity views views-check packets packets-check docs-links

QUEUE = $(PY) tools/queue

## queue: regenerate queue/QUEUE.md from queue/work-queue.yaml
queue: queue-validate
	@$(QUEUE)/emit.py
	@$(QUEUE)/multitenant_dashboard.py

## views: fill the generated blocks inside docs/00-overview/*.md
##
## HYBRID DOCUMENTS, unlike queue/QUEUE.md which is generated end to end. The
## overview pages carry an ARGUMENT -- which of three horizons matters, what a
## new reviewer should read first -- and an argument cannot be generated from a
## manifest. So the prose is a human's and the counts are the program's, fenced
## by BEGIN/END GENERATED markers. Editing inside a fence is destroyed by the
## next run; views-check is what makes that discoverable rather than surprising.
views: queue-validate
	@$(QUEUE)/emit_views.py

## views-check: fail if any generated block in docs/00-overview is stale
views-check:
	@$(QUEUE)/emit_views.py --check

## packets: one bounded review packet per item whose next move is a human
##
## The section that earns this target is "what these gates do NOT prove",
## assembled from the item's `no-gate:` reasons. Those are the author writing
## down what they could not measure; scattered through a 200 KB manifest
## nobody reads them, and gathered per pull request they are the reviewer's
## worklist. Fully generated, unlike `views` -- a packet carries no argument.
packets: queue-validate
	@$(QUEUE)/emit_packets.py

## packets-check: fail if a packet is stale OR orphaned. Orphaned matters as
## much as stale: a packet left behind for an item that no longer wants a
## reviewer points a volunteer at finished work.
packets-check:
	@$(QUEUE)/emit_packets.py --check

## diagrams-svg: draw the figures generated from data (lab results, registrations,
## conformance cases) into docs/30-design/platform/diagrams/ (tools/diagrams/README.md)
.PHONY: diagrams-svg diagrams-svg-check
diagrams-svg:
	@$(PY) tools/diagrams/build.py

## diagrams-svg-check: fail naming each committed figure that differs from what its
## sources generate; the tamper controls show the comparison sees each source
diagrams-svg-check:
	@$(PY) -m pytest tools/diagrams/test_diagrams.py tools/structure-diagrams/test_history_timeline.py -q

## history-timeline: draw the chronology's rows (tools/structure-diagrams/history/timeline.yaml,
## each tied to a row of docs/00-overview/observations/HISTORY.md) into
## docs/00-overview/observations/diagrams/history-timeline.svg; diagrams-svg-check checks it
.PHONY: history-timeline
history-timeline:
	@$(PY) tools/structure-diagrams/history_timeline.py

## animations: render the animation (tools/animations/README.md) into
## docs/30-design/platform/animations/: <name>.webm, poster <name>.png and <name>.sources.json.
## Needs manim and PyAV (MANIM_PY: a python with both; MANIM: its manim). manim's cache goes to
## ANIM_MEDIA, outside the repository.
MANIM_PY ?= .venv/bin/python
MANIM ?= .venv/bin/manim
ANIM_MEDIA ?= $(or $(TMPDIR),/tmp)/nightscout-alignment-manim
.PHONY: animations animations-check
animations:
	@MANIM=$(MANIM) $(MANIM_PY) tools/animations/render.py --media-dir $(ANIM_MEDIA)

## animations-check: fail naming each committed animation whose scene or inputs changed since it
## was rendered (sha256 sidecars; the tamper controls show the check sees each source)
animations-check:
	@$(PY) -m pytest tools/animations/test_animations.py -q

## docs-links: every path the groomed programme material and the live queue
## tooling cite must resolve. Three detection passes, because the 2026-09-16
## programme-subdirectory move was repaired by a rewrite that missed three
## classes of reference -- and three of the four gates it broke were ALREADY
## expected to fail, so the ENOENT hid inside an intended red.
docs-links:
	@node tools/queue/gates/doc-links.js

## client-corpus-check: schema of conformance/client-corpus/corpus.yaml, a source on every record,
## README summary current (add --verify --externals <dir> to re-read each cited line)
client-corpus-check:
	@python3 tools/client-corpus/validate.py

## queue-validate: schema-check the manifest — unique ids, resolving blocks_on,
## and the rule that every gate is a command or an explicit no-gate marker
queue-validate:
	@$(QUEUE)/validate.py

## queue-fidelity: prove every character written into the queue YAMLs reaches
## the data. Also runs inside queue-validate, so this target is for running it
## alone or against a file that is not one of the two queue YAMLs.
##
## SEPARATE QUESTION FROM queue-validate, AND THAT IS WHY IT EXISTS. The schema
## check takes the parsed document as given and asks whether it is well-formed.
## A value that lost the end of its line to an unquoted `#` is well-formed --
## a truncated string is a perfectly valid string -- so queue-validate passed
## over three of them, one since the day it was written, including the sentence
## in RT-0 naming the two release PRs that needed a reviewer other than their
## author. That sentence was being deleted from QUEUE.md on every regeneration.
queue-fidelity:
	@$(QUEUE)/fidelity.py

## gate-modules: fill the shared node_modules cache that gates load a ref's lib/ against, one
## entry per package-lock.json (tools/queue/gates/_modules.js; GATE_MODULES_ROOT, default
## /mnt/data/nightscout-workspace/cache/node_modules). Gates read it and never install.
REFS ?= official/dev official/master v15.0.9
gate-modules:
	@node tools/queue/gates/_modules.js fill $(REFS)
	@node tools/queue/gates/_modules.js list

## queue-status: run the gates and report per-item pass/fail. Selects a subset
## with ID=, PARCEL= or STATE=; add INTEGRATION=1 for gates that need MongoDB
## (off by default — worktrees share mongod and other sessions may be live).
queue-status:
	@$(QUEUE)/status.py \
	  $(if $(ID),$(foreach i,$(ID),--id $(i))) \
	  $(if $(PARCEL),$(foreach p,$(PARCEL),--parcel $(p))) \
	  $(if $(STATE),$(foreach s,$(STATE),--state $(s))) \
	  $(if $(INTEGRATION),--integration) \
	  $(if $(NETWORK),--network) \
	  $(if $(VERBOSE),--verbose)

## queue-coverage: prove queue/work-queue.yaml covers every not-fixed entry in the
## backfix register, and that §1 / §1b agrees with ships_to_operators_today.
##
## THIS IS THE EDGE THAT MATTERS AND IT HAD NO CHECK. `queue-check` proves the
## GENERATED view is current with its source -- the edge where staleness is
## harmless, because one command regenerates it. The manifest going stale against
## the REGISTER is what actually costs: on 2026-09-15 the manifest was frozen at
## 19:07, the register grew until 19:57, and 29 not-fixed ids ended up in no item,
## 14 of them reaching an operator on today's release. Nothing in the loop noticed.
queue-coverage:
	@node tools/queue/gates/register-queue-coverage.js

## queue-check: for CI. Proves the manifest has not fallen behind the register AND
## that QUEUE.md, the overview views and the reviewer packets are not stale, and
## that every path those documents cite still resolves. All of them, because a
## current view of an incomplete manifest is exactly the shape of a green check
## that means nothing.
##
## COVERAGE RUNS FIRST, DELIBERATELY. Make stops at the first failing recipe line,
## and any manifest edit also makes QUEUE.md stale -- so with the staleness check
## first, the harmless failure masks the one that matters and you are told to run
## `make queue` when the real problem is that a defect reaching operators has no
## queue item. Measured: that is exactly what happened the first time this target
## was ablated.
queue-check: queue-validate
	@node tools/queue/gates/register-queue-coverage.js
	@$(QUEUE)/emit.py --check
	@$(QUEUE)/multitenant_dashboard.py --check
	@$(QUEUE)/emit_views.py --check
	@$(QUEUE)/emit_packets.py --check
	@python3 tools/site/render_tenancy_topologies.py --check
	@node tools/queue/gates/doc-links.js >/dev/null 2>&1 && \
	  echo "OK     every path the programme documents cite resolves" || \
	  { node tools/queue/gates/doc-links.js; exit 1; }

## queue-vacuity: run every gate's NEGATIVE CONTROL and report the gates that
## cannot fail. SLOW=1 adds the branch ablations (a throwaway worktree and a
## test suite each); INTEGRATION=1 and NETWORK=1 as for queue-status.
##
## WHY THIS EXISTS AND WHY IT IS NOT PART OF queue-check. `queue-status` answers
## "did the gates pass?" and cannot answer "would they have failed?". On
## 2026-09-15 two gates were measured green on properties that are FALSE: P0-C
## grepped for `console.log('Loading', opts)` against code that reads
## `console.log('Loading',opts)`, and P0-E's only content gate asserted that the
## branch had at least one commit -- it passed for official/dev, official/master and
## bf/alarms too. Controls live in queue/gate-controls.yaml, keyed by the gate's
## exact command, so editing a gate forces its control to be re-authored.
##
## It is a SEPARATE target because other sessions add gates to this manifest
## hourly, and a new gate with no control yet should be reported UNCONTROLLED by
## an instrument someone runs deliberately -- not break the CI target that a
## different agent is depending on this minute.
queue-vacuity:
	@$(QUEUE)/vacuity.py \
	  $(if $(ID),$(foreach i,$(ID),--id $(i))) \
	  $(if $(PARCEL),$(foreach p,$(PARCEL),--parcel $(p))) \
	  $(if $(SLOW),--slow) \
	  $(if $(INTEGRATION),--integration) \
	  $(if $(NETWORK),--network) \
	  $(if $(VERBOSE),--verbose)

# ---------------------------------------------------------------------------
# Static site (tools/site/README.md). Reads git ls-files only; nothing deploys.
# SITE_VENV_ROOT (for example /mnt/data/nightscout-workspace/cache/venvs) shares one virtualenv per
# requirements.txt content across worktrees; without it each checkout keeps its own tools/site/.venv.
ifneq ($(strip $(SITE_VENV_ROOT)),)
SITE_VENV ?= $(SITE_VENV_ROOT)/site-$(shell sha256sum tools/site/requirements.txt | cut -c1-12)
endif
SITE_VENV ?= tools/site/.venv
export SITE_VENV
SITE_PY := $(SITE_VENV)/bin/python
SITE_PORT ?= 8765
SITE_STAMP := $(SITE_VENV)/.installed
# Participant-ID pseudonym key (tools/site/README.md). Taken from
# SITE_PSEUDONYM_KEY, then NS_PSEUDONYM_KEY, then the private key file; exported
# to the build, never echoed. The key file is outside the repository.
SITE_PSEUDONYM_KEY_FILE ?= $(HOME)/.config/nightscout-alignment/pseudonym.key
ifeq ($(strip $(SITE_PSEUDONYM_KEY)),)
SITE_PSEUDONYM_KEY := $(strip $(NS_PSEUDONYM_KEY))
endif
ifeq ($(strip $(SITE_PSEUDONYM_KEY)),)
SITE_PSEUDONYM_KEY := $(strip $(shell cat '$(SITE_PSEUDONYM_KEY_FILE)' 2>/dev/null))
endif
export SITE_PSEUDONYM_KEY

$(SITE_STAMP): tools/site/requirements.txt
	test -x $(SITE_PY) || python3 -m venv $(SITE_VENV)
	$(SITE_PY) -m pip install -q -r tools/site/requirements.txt
	@touch $(SITE_STAMP)

site-venv: $(SITE_STAMP)

site: $(SITE_STAMP)
	tools/site/with-lock.sh $(SITE_PY) tools/site/build.py

serve: site
	@echo "Serving build/site/ at http://127.0.0.1:$(SITE_PORT)/ (Ctrl-C to stop)"
	$(SITE_PY) -m http.server --bind 127.0.0.1 --directory build/site $(SITE_PORT)

site-check: site
	tools/site/with-lock.sh $(SITE_PY) tools/site/check.py

site-clean:
	rm -rf build/site-src build/site build/site-nav.yaml build/site-report.json build/site-mkdocs.log

.PHONY: diagrams-check
# Parse every ```mermaid block in tracked *.md with the version the site pins
# (tools/site/overrides/main.html);
# fails with file:line. Needs Chrome; the first run per version downloads the
# npm tarball once (integrity-checked) into ~/.cache/nightscout-alignment/.
diagrams-check:
	python3 tools/site/mermaid_check.py

site-publish: $(SITE_STAMP)
	DRY_RUN="$(DRY_RUN)" PURGE="$(PURGE)" tools/site/publish.sh
