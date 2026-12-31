#!/bin/sh
# Build with memory and undefined-behaviour checks; -O0 and -O1 must agree.
set -eu
cd "$(dirname "$0")/.."
bin=$(mktemp)
cc -std=c11 -g -w -fsanitize=address,undefined -fno-sanitize-recover=all -I. ir/*.c frontend/*.c pass/*.c main.c -o "$bin"
export ASAN_OPTIONS=detect_leaks=0
fail=0
for f in tests/*.myc; do
  r0=0; o0=$("$bin" -O0 --verify-each "$f" 2>&1) || r0=$?
  r1=0; o1=$("$bin" -O1 --verify-each "$f" 2>&1) || r1=$?
  if [ "$r0" = "$r1" ] && [ "$o0" = "$o1" ] && ! echo "$o1" | grep -qE 'Sanitizer|runtime error'; then echo "ok   $f"
  else echo "FAIL $f (O0 rc=$r0, O1 rc=$r1)"; echo "$o1" | head -5; fail=1; fi
done
# Textual IR must parse, verify, optimize, and execute like source-generated IR.
ir0=0; out0=$("$bin" -O0 --verify-each tests/roundtrip.ir 2>&1) || ir0=$?
ir1=0; out1=$("$bin" -O1 --verify-each tests/roundtrip.ir 2>&1) || ir1=$?
if [ "$ir0" = 0 ] && [ "$ir1" = 0 ] && [ "$out0" = "$out1" ] && [ "$out0" = "42" ]; then
  echo "ok   textual IR frontend"
else
  echo "FAIL textual IR frontend (O0 rc=$ir0, O1 rc=$ir1)"
  echo "$out0"; echo "$out1"; fail=1
fi
roundtrip_dir=$(mktemp -d)
roundtrip_file="$roundtrip_dir/roundtrip.ir"
"$bin" -O0 --emit-ir tests/hello.myc > "$roundtrip_file"
roundtrip_rc=0; roundtrip_output=$("$bin" -O1 --verify-each "$roundtrip_file" 2>&1) || roundtrip_rc=$?
rm -rf "$roundtrip_dir"
if [ "$roundtrip_rc" = 0 ] && [ "$roundtrip_output" = "42" ]; then
  echo "ok   emitted IR round-trip"
else
  echo "FAIL emitted IR round-trip (rc=$roundtrip_rc)"
  echo "$roundtrip_output"; fail=1
fi
expect_output() {
  file=$1; expected=$2
  for opt in -O0 -O1; do
    rc=0; output=$("$bin" "$opt" --verify-each "$file" 2>&1) || rc=$?
    if [ "$rc" != 0 ] || [ "$output" != "$expected" ]; then
      echo "FAIL output: $file ($opt rc=$rc)"
      echo "$output"; fail=1
    fi
  done
  if [ "$fail" = 0 ]; then echo "ok   output: $file"; fi
}
expect_output tests/logical.myc "$(printf '42\n5\n7')"
expect_output tests/for_clauses.myc "4"
expect_runtime_failure() {
  file=$1; needle=$2; rc=0
  output=$("$bin" -O1 "$file" 2>&1) || rc=$?
  if [ "$rc" != 0 ] && echo "$output" | grep -q "$needle"; then
    echo "ok   runtime guard: $needle"
  else
    echo "FAIL runtime guard: $needle (rc=$rc)"
    echo "$output"; fail=1
  fi
}
expect_runtime_failure tests/oob.myc "array read out of bounds"
expect_runtime_failure tests/divzero.myc "division or modulo by zero"
. tests/limits.sh
rm -f "$bin"; exit $fail
