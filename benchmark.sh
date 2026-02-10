#!/usr/bin/env bash
set -euo pipefail

# ============================================================================
# Professional Benchmarking Suite: GCC vs Claude's C Compiler
# ============================================================================

# --- Configuration ---
PROJECT_DIR="./"
TM_SRC="~/projects/turing_machine/main.c"
TM_DIR="~/projects/turing_machine"
CCC="~/projects/claudes-c-compiler/target/release/ccc"
RESULTS_DIR="${PROJECT_DIR}/results"

# Compiler configurations: name, compiler, flags
declare -a NAMES=("gcc-O0" "gcc-O2" "ccc")
declare -a COMPILERS=("gcc" "gcc" "$CCC")
declare -a FLAGS=("-O0" "-O2" "")

# Test cases for correctness verification (name:card:tape:max_steps)
CORRECTNESS_CASES=(
    "bb3:cards/bb3.txt:tapes/bb.txt:1000"
    "bb4:cards/bb4.txt:tapes/bb.txt:100000"
    "unary_add:cards/unary_addition.txt:tapes/unary_addition.txt:1000"
)

# Heavy benchmark case
BENCH_CARD="cards/bb5.txt"
BENCH_TAPE="tapes/bb.txt"
BENCH_MAX="999999999"

# Hyperfine settings
WARMUP=3
MIN_RUNS=5

# Perf counters
PERF_EVENTS="cycles,instructions,cache-references,cache-misses,branches,branch-misses,task-clock"

# --- Setup ---
echo "🚀 Starting benchmark suite..."
echo ""

rm -rf "$RESULTS_DIR"
mkdir -p "$RESULTS_DIR"/{hyperfine,perf,size,assembly,correctness,binaries}

# --- Metadata Collection ---
echo "📋 Collecting system metadata..."

CPU_MODEL=$(grep "model name" /proc/cpuinfo | head -1 | cut -d: -f2 | xargs)
KERNEL=$(uname -r)
HOSTNAME=$(hostname)
GCC_VERSION=$(gcc --version | head -1)
CCC_VERSION=$("$CCC" --version 2>/dev/null | head -1 || echo "Unknown")
DATE=$(date -u +"%Y-%m-%d %H:%M:%S UTC")

# Use python to generate proper JSON to avoid escaping issues
cat > /tmp/gen_metadata.py << 'PYEOF'
import json
import os

metadata = {
    "date": os.environ.get("DATE", ""),
    "hostname": os.environ.get("HOSTNAME", ""),
    "kernel": os.environ.get("KERNEL", ""),
    "cpu": os.environ.get("CPU_MODEL", ""),
    "gcc_version": os.environ.get("GCC_VERSION", ""),
    "ccc_version": os.environ.get("CCC_VERSION", "")
}

print(json.dumps(metadata, indent=2))
PYEOF

DATE="$DATE" HOSTNAME="$HOSTNAME" KERNEL="$KERNEL" CPU_MODEL="$CPU_MODEL" \
GCC_VERSION="$GCC_VERSION" CCC_VERSION="$CCC_VERSION" \
python3 /tmp/gen_metadata.py > "$RESULTS_DIR/metadata.json"

echo "✓ Metadata saved"
echo ""

# --- Compilation Loop ---
for i in "${!NAMES[@]}"; do
    NAME="${NAMES[$i]}"
    COMPILER="${COMPILERS[$i]}"
    FLAG="${FLAGS[$i]}"

    echo "🔨 Compiling $NAME..."

    # Compile binary
    (cd "$TM_DIR" && $COMPILER $FLAG main.c -o "$RESULTS_DIR/binaries/$NAME")
    echo "  ✓ Binary compiled"

    # Generate assembly
    if [ "$NAME" = "ccc" ]; then
        (cd "$TM_DIR" && $COMPILER -S main.c -o "$RESULTS_DIR/assembly/$NAME.s")
    else
        (cd "$TM_DIR" && $COMPILER -S $FLAG main.c -o "$RESULTS_DIR/assembly/$NAME.s")
    fi
    echo "  ✓ Assembly generated"

    # Collect binary size
    size "$RESULTS_DIR/binaries/$NAME" > "$RESULTS_DIR/size/$NAME.txt"
    echo "  ✓ Binary size collected"

    # Collect symbol sizes
    nm -S --size-sort "$RESULTS_DIR/binaries/$NAME" > "$RESULTS_DIR/size/${NAME}_symbols.txt" 2>/dev/null || true
    echo "  ✓ Symbol table collected"

    echo ""
done

# --- Assembly Stats ---
echo "📊 Analyzing assembly code..."

for NAME in "${NAMES[@]}"; do
    ASM_FILE="$RESULTS_DIR/assembly/$NAME.s"
    STATS_FILE="$RESULTS_DIR/assembly/${NAME}_stats.txt"

    TOTAL_LINES=$(wc -l < "$ASM_FILE")
    # Count instruction lines (not directives starting with . or labels ending with :)
    INSN_COUNT=$(grep -cE '^\s+(mov|add|sub|push|pop|call|jmp|je|jne|jg|jl|jle|jge|cmp|lea|xor|ret|test|set|imul|idiv|shr|shl|and|or|not|neg|inc|dec|nop|ud2|cdq|cqto|movs|pxor|movups|mul|div|sal|sar)' "$ASM_FILE" || echo "0")

    cat > "$STATS_FILE" <<EOF
total_lines=$TOTAL_LINES
instruction_count=$INSN_COUNT
EOF

    echo "  ✓ $NAME: $TOTAL_LINES lines, ~$INSN_COUNT instructions"
done

echo ""

# --- Correctness Verification ---
echo "🔍 Verifying correctness..."

declare -A HASHES

for CASE_SPEC in "${CORRECTNESS_CASES[@]}"; do
    IFS=':' read -r CASE_NAME CARD TAPE MAX_STEPS <<< "$CASE_SPEC"

    echo "  Testing $CASE_NAME..."

    for NAME in "${NAMES[@]}"; do
        BIN="$RESULTS_DIR/binaries/$NAME"
        OUTPUT_FILE="$RESULTS_DIR/correctness/${NAME}_${CASE_NAME}_output.txt"
        HASH_FILE="$RESULTS_DIR/correctness/${NAME}_${CASE_NAME}.md5"

        # Run the binary and capture output
        "$BIN" -c "$TM_DIR/$CARD" -t "$TM_DIR/$TAPE" -m "$MAX_STEPS" > "$OUTPUT_FILE" 2>&1

        # Compute MD5 hash
        HASH=$(md5sum "$OUTPUT_FILE" | cut -d' ' -f1)
        echo "$HASH" > "$HASH_FILE"

        HASHES["${CASE_NAME}_${NAME}"]="$HASH"
    done
done

# Generate correctness summary
SUMMARY_FILE="$RESULTS_DIR/correctness/summary.txt"
echo "Correctness Verification Summary" > "$SUMMARY_FILE"
echo "=================================" >> "$SUMMARY_FILE"
echo "" >> "$SUMMARY_FILE"

for CASE_SPEC in "${CORRECTNESS_CASES[@]}"; do
    IFS=':' read -r CASE_NAME CARD TAPE MAX_STEPS <<< "$CASE_SPEC"

    echo "Test Case: $CASE_NAME" >> "$SUMMARY_FILE"

    # Compare all hashes for this case
    HASH_GCC_O0="${HASHES[${CASE_NAME}_gcc-O0]}"
    HASH_GCC_O2="${HASHES[${CASE_NAME}_gcc-O2]}"
    HASH_CCC="${HASHES[${CASE_NAME}_ccc]}"

    if [ "$HASH_GCC_O0" = "$HASH_GCC_O2" ] && [ "$HASH_GCC_O2" = "$HASH_CCC" ]; then
        echo "  Status: PASS (all outputs match)" >> "$SUMMARY_FILE"
        echo "    ✓ $CASE_NAME: PASS"
    else
        echo "  Status: FAIL (outputs differ)" >> "$SUMMARY_FILE"
        echo "    ✗ $CASE_NAME: FAIL"
    fi

    echo "  gcc-O0: $HASH_GCC_O0" >> "$SUMMARY_FILE"
    echo "  gcc-O2: $HASH_GCC_O2" >> "$SUMMARY_FILE"
    echo "  ccc:    $HASH_CCC" >> "$SUMMARY_FILE"
    echo "" >> "$SUMMARY_FILE"
done

echo ""

# --- Hyperfine Benchmarks ---
echo "⏱️  Running performance benchmarks (this will take a few minutes)..."

hyperfine \
    --warmup "$WARMUP" \
    --min-runs "$MIN_RUNS" \
    --export-json "$RESULTS_DIR/hyperfine/benchmark.json" \
    --export-markdown "$RESULTS_DIR/hyperfine/benchmark.md" \
    -n "gcc-O0" "$RESULTS_DIR/binaries/gcc-O0 -c $TM_DIR/$BENCH_CARD -t $TM_DIR/$BENCH_TAPE -m $BENCH_MAX" \
    -n "gcc-O2" "$RESULTS_DIR/binaries/gcc-O2 -c $TM_DIR/$BENCH_CARD -t $TM_DIR/$BENCH_TAPE -m $BENCH_MAX" \
    -n "ccc" "$RESULTS_DIR/binaries/ccc -c $TM_DIR/$BENCH_CARD -t $TM_DIR/$BENCH_TAPE -m $BENCH_MAX"

echo "✓ Benchmarks complete"
echo ""

# --- Perf Stat Collection ---
echo "📈 Collecting performance counters..."

for NAME in "${NAMES[@]}"; do
    echo "  Running perf stat for $NAME..."
    BIN="$RESULTS_DIR/binaries/$NAME"
    PERF_OUT="$RESULTS_DIR/perf/$NAME.txt"

    perf stat -e "$PERF_EVENTS" -o "$PERF_OUT" \
        "$BIN" -c "$TM_DIR/$BENCH_CARD" -t "$TM_DIR/$BENCH_TAPE" -m "$BENCH_MAX" \
        > /dev/null 2>&1 || true

    echo "    ✓ Done"
done

echo ""

# --- Final Message ---
echo "✅ Benchmark suite complete!"
echo ""
echo "Results saved to: $RESULTS_DIR"
echo ""
echo "To generate the report, run:"
echo "  python3 report.py"
echo ""
