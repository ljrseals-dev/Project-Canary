#!/bin/sh
# Existing repository regression entry point; keep check order stable.
set -u
cd "$(dirname "$0")"
R=VERIFY.md
L=$(mktemp)
trap 'rm -f "$L"' EXIT HUP INT TERM
fail=0
printf '# Verification report\n%s on %s\n\n| Check | Result |\n|---|---|\n' "$(date -u +%FT%TZ)" "$(uname -sm)" > "$R"
check() {
  name=$1; shift
  timeout 600 sh -c "$*" >"$L" 2>&1
  rc=$?
  case $rc in
    0) s=PASS ;;
    77) s="NOT RUN: $(tail -1 "$L")"; [ "${REQUIRE_ALL:-0}" = 1 ] && fail=1 ;;
    *) s=FAIL; fail=1; echo "--- $name"; tail -15 "$L" ;;
  esac
  printf '| %s | %s |\n' "$name" "$s" >> "$R"
  printf '%s: %s\n' "$name" "$s"
}
check "Critical harness adapters" "python3 -m unittest discover -s tests -p 'test_harness_adapters.py'"
check "Reimagined-spoon critic adapter" "python3 -m unittest discover -s tests -p 'test_reimagined_spoon_adapter.py'"
check "CI evidence parser" "python3 -m unittest tests.test_continuous_verify"
check "Pinecone mocked adapter contracts" "python3 -m unittest tests.test_pinecone_adapter"
check "Kernel contracts and memory operators" "python3 -m unittest discover -s tests -p 'test_kernel_contract.py'"
check "Governed request path" "python3 -m unittest tests.test_governed"
check "Desktop (fake model)" "python3 test.py"
check "Canary logic" "python3 test_canary.py"
check "Data store" "python3 test_data.py"
check "Terminal view" "python3 test_tui.py"
check "Compiler" "make -C mymodular && make -C mymodular test"
check "Compiler wiring" "make -C mymodular && python3 test_myc.py"
check "Northstar" "make -C northstar test && sh northstar/tests/test_boot_args.sh"
check "Slot writer and updates" "sh slotwriter/test.sh && sh slotwriter/test_update.sh"
check "UEFI app (stand-in)" "cd qemu && sh build.sh && sh mkmarker.sh && cc -o out/fakefw fakefw.c && out/fakefw"
check "Real bubblewrap sandbox" "make -C mymodular && python3 test_real.py"
check "Real QEMU boot" "sh qemu/test-qemu.sh"
exit "$fail"
