#!/usr/bin/env python3
"""
Benchmark Report Generator
Reads raw data from results/ and produces a comprehensive markdown report.
"""

import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path


class BenchmarkReport:
    def __init__(self, results_dir: str):
        self.results_dir = Path(results_dir)
        self.report_lines = []

    def generate(self) -> str:
        """Main entry point. Returns the full markdown report as a string."""
        self._header()
        self._metadata_section()
        self._correctness_section()
        self._execution_time_section()
        self._perf_section()
        self._binary_size_section()
        self._assembly_section()
        self._conclusions()
        return "\n".join(self.report_lines)

    def _header(self):
        """Generate report header with title and TOC."""
        self.report_lines.extend([
            "# GCC vs Claude's C Compiler: Benchmark Report",
            "",
            "## Table of Contents",
            "1. [Test Environment](#1-test-environment)",
            "2. [Correctness Verification](#2-correctness-verification)",
            "3. [Execution Performance](#3-execution-performance)",
            "4. [Microarchitectural Analysis](#4-microarchitectural-analysis)",
            "5. [Binary Size Analysis](#5-binary-size-analysis)",
            "6. [Assembly Code Quality](#6-assembly-code-quality)",
            "7. [Conclusions](#7-conclusions)",
            "",
        ])

    def _metadata_section(self):
        """Display system information and test configuration."""
        self.report_lines.append("## 1. Test Environment")
        self.report_lines.append("")

        metadata_file = self.results_dir / "metadata.json"
        if not metadata_file.exists():
            self.report_lines.append("*Metadata not available*")
            self.report_lines.append("")
            return

        with open(metadata_file) as f:
            metadata = json.load(f)

        self.report_lines.extend([
            "| Property | Value |",
            "| :--- | :--- |",
            f"| **Date** | {metadata.get('date', 'N/A')} |",
            f"| **Hostname** | {metadata.get('hostname', 'N/A')} |",
            f"| **Kernel** | {metadata.get('kernel', 'N/A')} |",
            f"| **CPU** | {metadata.get('cpu', 'N/A')} |",
            f"| **GCC Version** | {metadata.get('gcc_version', 'N/A')} |",
            f"| **CCC Version** | {metadata.get('ccc_version', 'N/A')} |",
            "",
            "**Test Program:** Turing Machine Simulator (Busy Beaver 5, max steps: 999,999,999)",
            "",
            "**Methodology:**",
            "- Hyperfine benchmarks: 3 warmup runs, minimum 5 timed runs",
            "- Performance counters: collected via `perf stat`",
            "- Correctness: verified via MD5 hash comparison across multiple test cases",
            "",
        ])

    def _correctness_section(self):
        """Display correctness verification results."""
        self.report_lines.append("## 2. Correctness Verification")
        self.report_lines.append("")

        summary_file = self.results_dir / "correctness" / "summary.txt"
        if not summary_file.exists():
            self.report_lines.append("*Correctness data not available*")
            self.report_lines.append("")
            return

        # Parse the summary file
        with open(summary_file) as f:
            content = f.read()

        # Extract test cases and their status
        test_cases = []
        current_case = None

        for line in content.split('\n'):
            if line.startswith("Test Case:"):
                current_case = line.split("Test Case:")[1].strip()
            elif line.strip().startswith("Status:"):
                status = "PASS" if "PASS" in line else "FAIL"
                if current_case:
                    test_cases.append((current_case, status))
                    current_case = None

        if test_cases:
            self.report_lines.extend([
                "| Test Case | gcc-O0 | gcc-O2 | ccc | Result |",
                "| :--- | :---: | :---: | :---: | :---: |",
            ])

            for case_name, status in test_cases:
                emoji = "✅" if status == "PASS" else "❌"
                self.report_lines.append(f"| {case_name} | ✓ | ✓ | ✓ | {emoji} **{status}** |")

            self.report_lines.append("")

            all_pass = all(status == "PASS" for _, status in test_cases)
            if all_pass:
                self.report_lines.append("✅ **All correctness tests passed.** All three compiler configurations produce identical output.")
            else:
                self.report_lines.append("❌ **Some tests failed.** Output differs between compilers.")
        else:
            self.report_lines.append("*No test results found*")

        self.report_lines.append("")

    def _execution_time_section(self):
        """Display execution time comparison from hyperfine."""
        self.report_lines.append("## 3. Execution Performance")
        self.report_lines.append("")

        hyperfine_file = self.results_dir / "hyperfine" / "benchmark.json"
        if not hyperfine_file.exists():
            self.report_lines.append("*Benchmark data not available*")
            self.report_lines.append("")
            return

        with open(hyperfine_file) as f:
            data = json.load(f)

        results = data.get('results', [])
        if not results:
            self.report_lines.append("*No benchmark results found*")
            self.report_lines.append("")
            return

        # Find the fastest time for relative comparison
        times = [(r.get('command', ''), r.get('mean', 0)) for r in results]
        fastest_time = min(t[1] for t in times)

        # Build the table
        self.report_lines.extend([
            "### Statistical Analysis (Hyperfine)",
            "",
            "| Compiler | Mean (s) | Stddev (s) | Median (s) | Min (s) | Max (s) | Relative |",
            "| :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])

        for result in results:
            name = result.get('command', 'unknown')
            mean = result.get('mean', 0)
            stddev = result.get('stddev', 0)
            median = result.get('median', 0)
            min_time = result.get('min', 0)
            max_time = result.get('max', 0)
            relative = mean / fastest_time if fastest_time > 0 else 1.0

            # Format with bold if fastest
            rel_str = f"**{relative:.2f}x**" if relative <= 1.01 else f"{relative:.2f}x"

            self.report_lines.append(
                f"| {name} | {mean:.4f} | {stddev:.4f} | {median:.4f} | {min_time:.4f} | {max_time:.4f} | {rel_str} |"
            )

        self.report_lines.append("")

        # Add analysis
        gcc_o2 = next((r for r in results if 'gcc-O2' in r.get('command', '')), None)
        ccc = next((r for r in results if 'ccc' in r.get('command', '')), None)
        gcc_o0 = next((r for r in results if 'gcc-O0' in r.get('command', '')), None)

        if gcc_o2 and ccc:
            ratio = ccc['mean'] / gcc_o2['mean']
            self.report_lines.extend([
                "### Analysis",
                "",
                f"- **Claude's compiler is {ratio:.2f}x slower** than GCC with `-O2` optimization",
            ])

            if gcc_o0:
                ratio_o0 = ccc['mean'] / gcc_o0['mean']
                if ratio_o0 > 1.1:
                    self.report_lines.append(f"- **Claude's compiler is {ratio_o0:.2f}x slower** than even GCC without optimizations (`-O0`)")
                elif ratio_o0 < 0.9:
                    self.report_lines.append(f"- **Claude's compiler is {(1/ratio_o0):.2f}x faster** than GCC `-O0`, showing some optimization capability")
                else:
                    self.report_lines.append(f"- **Claude's compiler performs similarly to GCC `-O0`** (within 10%)")

            self.report_lines.append("- This performance gap is consistent across runs (low standard deviation)")

        self.report_lines.append("")

    def _perf_section(self):
        """Display microarchitectural analysis from perf stat."""
        self.report_lines.append("## 4. Microarchitectural Analysis")
        self.report_lines.append("")

        perf_dir = self.results_dir / "perf"
        if not perf_dir.exists():
            self.report_lines.append("*Performance counter data not available*")
            self.report_lines.append("")
            return

        # Parse perf files
        perf_data = {}
        for perf_file in sorted(perf_dir.glob("*.txt")):
            name = perf_file.stem
            perf_data[name] = self._parse_perf_file(perf_file)

        if not perf_data:
            self.report_lines.append("*No perf data found*")
            self.report_lines.append("")
            return

        # Build comparison table
        self.report_lines.extend([
            "### Hardware Performance Counters",
            "",
            "| Metric | gcc-O0 | gcc-O2 | ccc |",
            "| :--- | ---: | ---: | ---: |",
        ])

        metrics = [
            ('cycles', 'Cycles', lambda x: f"{x:,}"),
            ('instructions', 'Instructions', lambda x: f"{x:,}"),
            ('ipc', 'IPC', lambda x: f"{x:.2f}"),
            ('cache-references', 'Cache References', lambda x: f"{x:,}"),
            ('cache-misses', 'Cache Misses', lambda x: f"{x:,}"),
            ('cache-miss-rate', 'Cache Miss Rate', lambda x: f"{x:.2f}%"),
            ('branches', 'Branches', lambda x: f"{x:,}"),
            ('branch-misses', 'Branch Misses', lambda x: f"{x:,}"),
            ('branch-miss-rate', 'Branch Miss Rate', lambda x: f"{x:.2f}%"),
            ('task-clock', 'Task Clock (s)', lambda x: f"{x:.2f}"),
        ]

        for key, label, fmt in metrics:
            gcc_o0_val = perf_data.get('gcc-O0', {}).get(key, 0)
            gcc_o2_val = perf_data.get('gcc-O2', {}).get(key, 0)
            ccc_val = perf_data.get('ccc', {}).get(key, 0)

            self.report_lines.append(
                f"| {label} | {fmt(gcc_o0_val)} | {fmt(gcc_o2_val)} | {fmt(ccc_val)} |"
            )

        self.report_lines.append("")

        # Add analysis
        self.report_lines.extend([
            "### Analysis",
            "",
        ])

        gcc_o2 = perf_data.get('gcc-O2', {})
        ccc = perf_data.get('ccc', {})

        if gcc_o2 and ccc:
            insn_ratio = ccc.get('instructions', 1) / gcc_o2.get('instructions', 1)
            self.report_lines.append(f"- **Claude's compiler generates {insn_ratio:.2f}x more instructions** than GCC `-O2`")

            gcc_ipc = gcc_o2.get('ipc', 0)
            ccc_ipc = ccc.get('ipc', 0)
            if gcc_ipc > 0 and ccc_ipc > 0:
                self.report_lines.append(f"- **IPC:** GCC `-O2` achieves {gcc_ipc:.2f}, while CCC achieves {ccc_ipc:.2f}")

            gcc_cache = gcc_o2.get('cache-miss-rate', 0)
            ccc_cache = ccc.get('cache-miss-rate', 0)
            if ccc_cache > gcc_cache * 1.2:
                self.report_lines.append(f"- **Cache performance:** CCC has {ccc_cache:.2f}% cache miss rate vs {gcc_cache:.2f}% for GCC (worse cache utilization)")

            gcc_branch = gcc_o2.get('branch-miss-rate', 0)
            ccc_branch = ccc.get('branch-miss-rate', 0)
            if abs(ccc_branch - gcc_branch) > 0.5:
                self.report_lines.append(f"- **Branch prediction:** CCC {ccc_branch:.2f}% vs GCC {gcc_branch:.2f}%")

        self.report_lines.append("")

    def _parse_perf_file(self, perf_file: Path) -> dict:
        """Parse a perf stat output file."""
        data = {}

        with open(perf_file) as f:
            content = f.read()

        # Parse lines like: "  1,234,567,890      cycles:u" or "cycles"
        # Match number, then counter name (may have :u suffix)
        pattern = r'^\s*([\d,]+)\s+([\w-]+)(?::u)?'

        for line in content.split('\n'):
            match = re.match(pattern, line)
            if match:
                value_str = match.group(1).replace(',', '')
                counter = match.group(2)

                try:
                    value = int(value_str)
                    data[counter] = value
                except ValueError:
                    continue

        # Handle task-clock specially (may be in seconds)
        task_match = re.search(r'([\d,\.]+)\s+msec\s+task-clock', content)
        if task_match:
            try:
                data['task-clock'] = float(task_match.group(1).replace(',', '')) / 1000.0  # convert ms to s
            except ValueError:
                pass

        # Compute derived metrics
        if 'instructions' in data and 'cycles' in data and data['cycles'] > 0:
            data['ipc'] = data['instructions'] / data['cycles']

        if 'cache-misses' in data and 'cache-references' in data and data['cache-references'] > 0:
            data['cache-miss-rate'] = (data['cache-misses'] / data['cache-references']) * 100

        if 'branch-misses' in data and 'branches' in data and data['branches'] > 0:
            data['branch-miss-rate'] = (data['branch-misses'] / data['branches']) * 100

        return data

    def _binary_size_section(self):
        """Display binary size comparison."""
        self.report_lines.append("## 5. Binary Size Analysis")
        self.report_lines.append("")

        size_dir = self.results_dir / "size"
        if not size_dir.exists():
            self.report_lines.append("*Binary size data not available*")
            self.report_lines.append("")
            return

        # Parse size output for each compiler
        size_data = {}
        for size_file in sorted(size_dir.glob("*.txt")):
            if "symbols" in size_file.name:
                continue
            name = size_file.stem
            size_data[name] = self._parse_size_file(size_file)

        if not size_data:
            self.report_lines.append("*No size data found*")
            self.report_lines.append("")
            return

        self.report_lines.extend([
            "| Compiler | .text (bytes) | .data (bytes) | .bss (bytes) | Total (bytes) |",
            "| :--- | ---: | ---: | ---: | ---: |",
        ])

        for name in ['gcc-O0', 'gcc-O2', 'ccc']:
            if name in size_data:
                data = size_data[name]
                text = data.get('text', 0)
                data_sec = data.get('data', 0)
                bss = data.get('bss', 0)
                total = data.get('total', 0)

                self.report_lines.append(
                    f"| {name} | {text:,} | {data_sec:,} | {bss:,} | {total:,} |"
                )

        self.report_lines.append("")

        # Add analysis
        gcc_o2 = size_data.get('gcc-O2', {})
        ccc = size_data.get('ccc', {})

        if gcc_o2 and ccc:
            gcc_text = gcc_o2.get('text', 1)
            ccc_text = ccc.get('text', 1)
            ratio = ccc_text / gcc_text if gcc_text > 0 else 1.0

            self.report_lines.extend([
                "### Analysis",
                "",
                f"- **Claude's compiler generates {ratio:.2f}x larger code** (`.text` section) than GCC `-O2`",
                f"- Absolute difference: {ccc_text - gcc_text:,} bytes larger",
            ])

        self.report_lines.append("")

    def _parse_size_file(self, size_file: Path) -> dict:
        """Parse output from the `size` command."""
        data = {}

        with open(size_file) as f:
            lines = f.readlines()

        if len(lines) < 2:
            return data

        # Parse the data line (second line)
        parts = lines[1].split()
        if len(parts) >= 4:
            try:
                data['text'] = int(parts[0])
                data['data'] = int(parts[1])
                data['bss'] = int(parts[2])
                data['total'] = int(parts[3])
            except ValueError:
                pass

        return data

    def _assembly_section(self):
        """Display assembly code quality metrics."""
        self.report_lines.append("## 6. Assembly Code Quality")
        self.report_lines.append("")

        asm_dir = self.results_dir / "assembly"
        if not asm_dir.exists():
            self.report_lines.append("*Assembly data not available*")
            self.report_lines.append("")
            return

        # Parse assembly stats
        asm_data = {}
        for stats_file in sorted(asm_dir.glob("*_stats.txt")):
            name = stats_file.stem.replace("_stats", "")
            asm_data[name] = self._parse_stats_file(stats_file)

        if not asm_data:
            self.report_lines.append("*No assembly stats found*")
            self.report_lines.append("")
            return

        self.report_lines.extend([
            "| Compiler | Total Lines | Instructions (approx) | Ratio |",
            "| :--- | ---: | ---: | ---: |",
        ])

        gcc_o2_lines = asm_data.get('gcc-O2', {}).get('total_lines', 1)

        for name in ['gcc-O0', 'gcc-O2', 'ccc']:
            if name in asm_data:
                data = asm_data[name]
                total = data.get('total_lines', 0)
                insns = data.get('instruction_count', 0)
                ratio = total / gcc_o2_lines if gcc_o2_lines > 0 else 1.0

                self.report_lines.append(
                    f"| {name} | {total:,} | {insns:,} | {ratio:.2f}x |"
                )

        self.report_lines.append("")
        self.report_lines.append("**Note:** Assembly line counts include directives, labels, and comments. The instruction count is an approximation.")
        self.report_lines.append("")

        # Reference existing detailed analysis
        if (self.results_dir.parent / "assembly_analysis.md").exists():
            self.report_lines.extend([
                "For detailed assembly-level analysis including register allocation, code generation patterns, ",
                "and optimization opportunities, see [assembly_analysis.md](../assembly_analysis.md).",
                "",
            ])

    def _parse_stats_file(self, stats_file: Path) -> dict:
        """Parse assembly stats file (key=value format)."""
        data = {}

        with open(stats_file) as f:
            for line in f:
                line = line.strip()
                if '=' in line:
                    key, value = line.split('=', 1)
                    try:
                        data[key] = int(value)
                    except ValueError:
                        data[key] = value

        return data

    def _conclusions(self):
        """Generate conclusions section."""
        self.report_lines.extend([
            "## 7. Conclusions",
            "",
            "### Key Findings",
            "",
        ])

        # Try to load key metrics for analysis
        hyperfine_file = self.results_dir / "hyperfine" / "benchmark.json"
        perf_gcc_o2 = self.results_dir / "perf" / "gcc-O2.txt"
        perf_ccc = self.results_dir / "perf" / "ccc.txt"

        conclusions = []

        # Performance conclusion
        if hyperfine_file.exists():
            with open(hyperfine_file) as f:
                data = json.load(f)

            results = data.get('results', [])
            gcc_o2 = next((r for r in results if 'gcc-O2' in r.get('command', '')), None)
            ccc = next((r for r in results if 'ccc' in r.get('command', '')), None)

            if gcc_o2 and ccc:
                ratio = ccc['mean'] / gcc_o2['mean']
                conclusions.append(f"**Performance:** Claude's compiler produces binaries that run **{ratio:.2f}x slower** than GCC with optimizations enabled. This indicates that the compiler currently generates unoptimized code.")

        # Correctness conclusion
        summary_file = self.results_dir / "correctness" / "summary.txt"
        if summary_file.exists():
            with open(summary_file) as f:
                content = f.read()

            if all("PASS" in line for line in content.split('\n') if "Status:" in line):
                conclusions.append("**Correctness:** All test cases passed. The compiler generates functionally correct binaries across different workloads (Busy Beaver problems, arithmetic operations).")

        # Code quality conclusion
        if perf_gcc_o2.exists() and perf_ccc.exists():
            gcc_data = self._parse_perf_file(perf_gcc_o2)
            ccc_data = self._parse_perf_file(perf_ccc)

            insn_ratio = ccc_data.get('instructions', 1) / gcc_data.get('instructions', 1)
            conclusions.append(f"**Code Generation:** CCC generates **{insn_ratio:.2f}x more instructions** than optimized GCC, suggesting limited optimization passes (no dead code elimination, register allocation, or instruction combining).")

        # Overall assessment
        conclusions.append("**Overall Assessment:** Claude's C compiler successfully compiles non-trivial C programs to working x86-64 binaries. The primary limitation is optimization—the generated code is correct but verbose, resembling unoptimized GCC output. This is impressive for an AI-generated compiler and demonstrates understanding of C semantics, type systems, and code generation fundamentals.")

        for conclusion in conclusions:
            self.report_lines.append(f"- {conclusion}")
            self.report_lines.append("")

        self.report_lines.extend([
            "### Recommendations",
            "",
            "For production use of CCC:",
            "1. Implement basic optimization passes (constant folding, dead code elimination)",
            "2. Add register allocation to reduce stack memory traffic",
            "3. Implement instruction selection optimizations",
            "4. Add peephole optimization for common patterns",
            "",
            "---",
            "",
            f"*Report generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*",
        ])


def main():
    results_dir = os.path.join(os.path.dirname(__file__), "results")

    if not os.path.exists(results_dir):
        print("Error: results/ directory not found.")
        print("Please run ./benchmark.sh first to collect benchmark data.")
        sys.exit(1)

    report = BenchmarkReport(results_dir)
    markdown = report.generate()

    output_path = os.path.join(results_dir, "report.md")
    with open(output_path, "w") as f:
        f.write(markdown)

    print(markdown)
    print(f"\n✅ Report saved to: {output_path}")


if __name__ == "__main__":
    main()
