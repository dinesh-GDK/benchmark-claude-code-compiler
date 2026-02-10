# GCC vs Claude's C Compiler Benchmark Suite

Benchmarking suite for comparing GCC and Claude's C compiler (ccc) using a Turing machine simulator as the test program.

## Quick Start

Clone the repositories and set the path in `benchmark.sh`
- Turing machine - [Link](https://github.com/dinesh-GDK/turing_machine)
- Claude C Compiler - [Link](https://github.com/anthropics/claudes-c-compiler)

```bash
# Run the complete benchmark suite
./benchmark.sh

# Generate the report
python3 report.py
```

The report will be saved to `results/report.md` and displayed in the terminal.

## What Gets Measured

### 1. Correctness Verification
- Runs multiple test cases (Busy Beaver 3, 4, 5, and unary addition)
- Compares MD5 hashes of outputs to ensure all compilers produce identical results

### 2. Execution Performance
- Statistical timing using hyperfine (3 warmups, 5+ runs)
- Compares execution time across three configurations:
  - `gcc -O0` (baseline unoptimized)
  - `gcc -O2` (production optimized)
  - `ccc` (Claude's compiler)

### 3. Microarchitectural Analysis
- Hardware performance counters via `perf stat`:
  - CPU cycles and instructions
  - Instructions per cycle (IPC)
  - Cache references and miss rates
  - Branch predictions and miss rates

### 4. Binary Analysis
- Code size (.text, .data, .bss sections)
- Symbol table analysis
- Assembly line and instruction counts

## Output Structure

```
results/
├── report.md              # Final comprehensive report
├── metadata.json          # System info and compiler versions
├── binaries/
│   ├── gcc-O0
│   ├── gcc-O2
│   └── ccc
├── hyperfine/
│   ├── benchmark.json     # Raw timing data
│   └── benchmark.md       # Quick timing table
├── perf/
│   ├── gcc-O0.txt
│   ├── gcc-O2.txt
│   └── ccc.txt
├── size/
│   ├── gcc-O0.txt
│   ├── gcc-O2.txt
│   └── ccc.txt
├── assembly/
│   ├── gcc-O0.s
│   ├── gcc-O2.s
│   ├── ccc.s
│   └── *_stats.txt
└── correctness/
    ├── summary.txt
    └── *.md5
```

## Requirements

- GCC compiler
- Claude's C compiler
- `hyperfine` (for benchmarking)
- `perf` (for performance counters)
- Python 3 (for report generation)

## Benchmark Program

The test program is a Turing machine simulator. The heavy benchmark runs the Busy Beaver 5 problem which:
- Exercises various C features (structs, pointers, linked lists, file I/O)
- Produces non-trivial machine code for comparison

## Interpreting Results

### Performance Metrics
- **Mean time**: Lower is better
- **Relative**: Shown as multiples of the fastest configuration
- **IPC**: Higher means better CPU utilization
- **Cache miss rate**: Lower is better

### Code Quality
- **Binary size**: Smaller .text section indicates better code generation
- **Instruction count**: Fewer instructions generally means better optimization

## Example Results

Based on the latest run:

| Metric | gcc -O2 | ccc | Ratio |
|--------|---------|-----|-------|
| Execution Time | 0.137s | 0.379s | 2.77x slower |
| Instructions | 2.3B | 7.5B | 3.30x more |
| Binary Size | 6,768B | 11,295B | 1.67x larger |

**Key Finding**: Claude's compiler produces correct but unoptimized code, similar to `gcc -O0` in performance characteristics.

## Customization

To modify the benchmark, edit `benchmark.sh`:

- **Test cases**: Modify the `CORRECTNESS_CASES` array
- **Benchmark workload**: Change `BENCH_CARD`, `BENCH_TAPE`, or `BENCH_MAX`
- **Hyperfine settings**: Adjust `WARMUP` and `MIN_RUNS`
- **Perf counters**: Modify `PERF_EVENTS` string

## Troubleshooting

**Permission denied on perf**:
```bash
sudo sysctl kernel.perf_event_paranoid=-1
```

**Hyperfine not found**:
```bash
# Debian/Ubuntu
sudo apt install hyperfine

# Or download from https://github.com/sharkdp/hyperfine
```
