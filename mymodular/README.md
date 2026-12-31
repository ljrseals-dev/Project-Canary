# mymodular

mymodular is a modular C11 compiler for a deliberately small, documented C-like language. It includes a lexer/parser frontend, mutable intermediate representation (IR), IR verifier, composable optimization passes, a textual IR frontend, and a reference interpreter backend.

## Build and test

Prerequisites: a C11 compiler (cc, GCC, or Clang), make, and a POSIX shell.

    make clean all
    make test

The test runner builds a separate AddressSanitizer/UndefinedBehaviorSanitizer binary, runs sample programs with both -O0 and -O1, compares output and exit status, exercises textual IR parsing, and checks hostile/runtime inputs.

## Usage

    ./mymodular [-O0|-O1] [--passes=a,b,c] [--emit-ir] [--stats] [--verify-each] [--trace-ir] file.myc
    ./mymodular [-O0|-O1] [--emit-ir] [--verify-each] file.ir

- -O0: no optimization passes.
- -O1: constfold,peephole,constfold,dce,peephole,dce,layout.
- --passes=a,b,c: run an explicit registered pass pipeline.
- --emit-ir: print verified IR instead of executing it.
- --verify-each: verify IR after every optimization pass (IR is also verified before and after the pipeline).
- --stats: print per-pass change counts to stderr.
- --trace-ir: print IR after each pass to stderr.
- --list-passes / --list-frontends: list registered components.

The default execution backend is the reference interpreter. There is no native machine-code or object-file backend in this implementation.

## Supported source language

The .myc frontend supports:

- int and void function definitions; functions may have up to 16 integer parameters.
- Local integer variables and fixed-size, one-dimensional integer arrays.
- Integer literals, function calls, and print(expression).
- Unary -, logical !, and bitwise ~.
- Arithmetic +, -, *, /, %; comparisons; bitwise &, |, ^; shifts; and short-circuit && and ||.
- Assignment and compound assignment, postfix ++ and --.
- if/else, while, for, break, continue, and return.
- C/C++ style single-line and C-style block comments.

This is a subset language, not a conforming ISO C compiler. It does not implement preprocessing, includes, globals, structs, unions, floating point, strings, function prototypes, pointer arithmetic/dereference, multidimensional arrays, or native code generation. The print builtin accepts one integer argument.

## Textual IR

The .ir frontend parses the canonical syntax emitted by --emit-ir, including functions, basic blocks, register/immediate operands, calls, memory operations, and branches. The compiler verifies parsed IR and optimized IR before execution or emission.

## Safety and runtime limits

- The interpreter rejects functions requiring more than 256 virtual registers.
- Calls support at most 16 arguments; recursion is capped at 1,000 active calls.
- Each invocation has a 10,000,000-instruction execution limit.
- The interpreter heap is 65,536 integer words. Allocations are checked and array reads/writes must remain within the allocated array.
- Division and modulo by zero are runtime errors and are not folded into constants.
- The parser limits recursive syntax nesting to 1,000 and tracks at most 1,024 active symbols per function.

These limits are intentional constraints of the reference runtime, not claims of unrestricted C compatibility.

## Architecture

    source (.myc) ---+
                     +-- frontend --> IR --> verifier --> optimization passes
    text IR (.ir) ---+                                      |
                                                            v
                                               verifier --> interpreter

- frontend/: source and textual-IR frontend registry.
- ir/: IR model, parsing, printing, verification, CFG/liveness analyses, and interpreter.
- pass/: constant folding, dead-code elimination, peephole simplification, and block layout.
- tests/: semantic, optimization-equivalence, IR frontend, limits, and runtime-guard tests.

## License

MIT. See LICENSE.
