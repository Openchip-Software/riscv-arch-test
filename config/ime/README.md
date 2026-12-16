# ACT Configuration for the Integrated Matrix Extension (IME)

These configurations bring up IME (Zvvm\*) testing. The toolchain comes from the OpenChip SDK image. The
reference model is the Sail IME fork, Openchip-Software/sail-riscv pull request 16 (branch `ime-fix/sail-discloses-only-rnd-frm-implement-selectable`),
at the commit pinned in `.github/scripts/install-sail-ime.sh`. The tests
follow the IME specification at commit 58810918 (v0.9.0-on-main with exact E8M0 block scales).

| Config                 | DUT                                                                | VLEN  | Reference model |
| ---------------------- | ------------------------------------------------------------------ | ----- | --------------- |
| `qemu-ime-rv64`        | SDK `qemu-system-riscv64` 10.2.50, `-cpu max,vlen=256,x-zvvm=true` | 256   | Sail IME fork   |
| `sail-ime-rv64`        | Sail IME fork                                                      | 1024  | Sail IME fork   |
| `sail-ime-rv64-v16384` | Sail IME fork                                                      | 16384 | Sail IME fork   |

## Common to all configurations

- The Zvvm extensions, the `SUPPORTED_LAMBDA_SEW*` parameters and the `ZVVM_FP_*` disclosure parameters
  come from the IME overlay of riscv-unified-db. No `riscv-udb` release defines them yet. ACT installs
  `riscv-udb` from the Openchip-Software fork, branch `ime/py-main`, at the commit pinned in the
  `[tool.uv]` sources of `pyproject.toml`. That package bundles the overlay as `spec/custom/isa/ime`. Each
  UDB configuration selects it with `arch_overlay: ime`. The extension version is 0.9.0.
- The Sail IME fork is based on Sail 0.16, and ACT requires Sail 0.17.1. Each `sail.json` therefore uses the
  Sail 0.16 schema. The UDB configurations of `sail-ime-rv64` and `sail-ime-rv64-v16384` declare only the
  extensions that Sail 0.16 configures. For example, they do not declare Smcdeleg, Ssccfg, Smcsrind and Sscsrind,
  although `sail-rv64-max` declares them.
- The lambda lists contain the values that the specification permits for the VLEN of the configuration:
  VLEN/(SEW\*lambda^2) is 1, 2, 4, 8 or 16. The Sail fork supports exactly these values.
- The `ZVVM_FP_*` parameters disclose the floating-point profile of the DUT: the group size G, the partial-sum
  mode psm and the rounding rnd of a group partial sum. Sail computes G=1 and psm=0, and the rnd that
  `extensions.Zvvfmm.rnd` in `sail.json` selects (`RND_XCT`, `RND_FRM` or `RND_RTO`). Sail applies one rnd to every
  (SEW, W, lambda). The expected values follow that rnd, so the `ZVVM_FP_RND_*` entries of the UDB configuration
  must disclose the same value. Every configuration here uses rnd=xct, the value that the specification prefers.
- In UDB each type extension (for example Zvvfp16fp32mm) requires its family extension (Zvvfmm), and a family
  alone enables no type. In Sail a family flag enables every type of its family. Each `sail.json` therefore
  sets the families Zvvmm and Zvvfmm to false and each type that the UDB configuration declares to true.
- The UDB configurations declare the 13 integer types Zvvi4i8mm to Zvvi64mm and the floating-point types that
  `testplans/Zvvfmm.csv` covers: Zvvfp16mm, Zvvfp32mm, Zvvfp64mm, Zvvfp16fp32mm, Zvvfp16fp64mm,
  Zvvfp32fp64mm, Zvvbf16fp32mm and Zvvbf16fp64mm.

## `qemu-ime-rv64`

`qemu-ime-rv64` is `config/qemu/qemu-rv64-max` adapted to the SDK QEMU:

- VLEN is 256 (`vlen=256`, UDB `VLEN: 256` and `Zvl256b`, `sail.json` `vlen_exp: 8`).
- QEMU 10.2.50 has no Q and no `smpmpmt` property. Q is removed from the UDB configuration, and
  `smpmpmt=false` is removed from the run command.
- `svade=true` is set because QEMU 10.2.50 does not enable Svade by default, and the UDB configuration
  and `sail.json` claim Svade and Svadu.
- The stateen `C` and `SE0` types and `HEDELEG_IAM_WRITABLE` follow the write masks in the QEMU source.
- QEMU does not decode `vmttl.v` and `vmtts.v`, so Zvvmttls is not declared, and `sail.json` disables it.
- QEMU adds each product to C with one fused multiply-add, rounded with `frm`. For W=1 this is G=1, psm=0,
  rnd=xct. For W>1 QEMU also adds product by product, which no disclosure describes, and the configuration
  repeats the W=1 profile. QEMU 10.2.50 has no `zvvm-rnd` property, so the run command cannot select rnd.

## `sail-ime-rv64`

`sail-ime-rv64` is `config/sail/sail-rv64-max` with the IME. Sail is both the DUT and the reference model, so
this configuration shows that the tests build and run, and it runs the tests that `qemu-ime-rv64` skips:
Zvvmttls.

- VLEN is 1024, as in `sail-rv64-max`. The lambda lists are `SUPPORTED_LAMBDA_SEW8: [4, 8]`,
  `SUPPORTED_LAMBDA_SEW16: [2, 4, 8]`, `SUPPORTED_LAMBDA_SEW32: [2, 4]` and `SUPPORTED_LAMBDA_SEW64: [1, 2, 4]`.
- The floating-point disclosure is Sail's: G=1, psm=0, rnd=xct.
- The stateen and `hedeleg` parameters follow `sail.json`.

## `sail-ime-rv64-v16384`

`sail-ime-rv64-v16384` is `sail-ime-rv64` with VLEN 16384. It covers the lambda values 16 and 32, which no VLEN
up to 1024 permits. It is a local test, not a CI configuration.

By default testgen sizes the IME tests for VLEN 1024 (`IME_VLEN_MAX` in `testgen/constants.py`), and a build for
this config stops with the `RVTEST_VLEN_MAX` error from `check_defines.h`. Generate the tests for this config with
`ACT_IME_VLEN_MAX=16384`, for example `ACT_IME_VLEN_MAX=16384 uv run testgen testplans -o tests --extensions ...`.
Regenerate without the variable before building for any other config.

- UDB `VLEN: 16384` with `Zvl2048b` to `Zvl16384b`, and `sail.json` `vlen_exp: 14`.
- The lambda lists are `SUPPORTED_LAMBDA_SEW8: [16, 32]`, `SUPPORTED_LAMBDA_SEW16: [8, 16, 32]`,
  `SUPPORTED_LAMBDA_SEW32: [8, 16]` and `SUPPORTED_LAMBDA_SEW64: [4, 8, 16]`. The `ZVVM_FP_*` disclosure has an entry
  for each of these lambda values.
- One Sail run of an IME test takes up to several minutes at this VLEN, so `test_config.yaml` sets
  `ref_model_timeout: 3600`. Run the DUT with a longer per-test timeout as well, for example
  `run_tests.py --timeout 3600`. Run it on a compute node.

## The IME in ACT

The IME extensions are experimental in ACT. An IME test requires its Zvvm extensions in
`REQUIRED_EXTENSIONS` and its lambda values as params, for example `SUPPORTED_LAMBDA_SEW32: 1`. ACT
selects IME tests only with `--enable-experimental-extensions` (Make: `ENABLE_EXPERIMENTAL_EXTENSIONS=True`).
ACT removes the IME extensions from `-march`, and the IME instructions assemble through the `.insn`
macros in `tests/env/rvtest_experimental.h`.

## Setup

The tools are wrappers in `config/ime/bin`. They need four settings:

```bash
export PATH=$PWD/config/ime/bin:$PATH
export SDK_SIF=/path/to/sdk-<date>.sif                      # OpenChip SDK image, run with apptainer
export SAIL_IME_SIM=/path/to/sail-riscv/build/c_emulator/sail_riscv_sim   # Sail IME fork, see above
export ACT_ALLOW_ANY_SAIL_VERSION=1                         # the Sail IME fork reports version 0.16
```

- `openchip-sdk-run` runs a command with `apptainer exec "$SDK_SIF"`. The run command uses it for QEMU.
- `riscv64-openchip-linux-gnu-{gcc,as,objdump,nm}` run the SDK tools in the image. ACT runs
  `gcc -print-prog-name=as` and then `as -march=help` on the host, so the `gcc` wrapper answers with the
  path of the host-side `as` wrapper.
- `sail_riscv_sim_ime` runs `$SAIL_IME_SIM` with `--enable-experimental-extensions`. The model enables
  the Zvvm\* extensions only with that flag.

apptainer must be able to bind the repository and the work directory into the image.

Without `ACT_ALLOW_ANY_SAIL_VERSION`, ACT stops because it requires Sail 0.17.1. With it, ACT prints a
warning and continues.

`uv sync` installs `riscv-udb` with the IME overlay. No UDB checkout is needed. uv locks its cache with
`flock`, which fails on NFS. On an NFS home directory, set `UV_CACHE_DIR` to a directory on a local disk.

## Building and running

The IME configurations are not run in CI (`ci.yaml`). Generate the IME suites and run one configuration:

```bash
uv run testgen testplans -o tests --extensions Zvvmm32,Zvvfmm32,ExceptionsZvvm
uv run act config/ime/sail-ime-rv64/test_config.yaml --test-dir tests --workdir <work> \
  --extensions Zvvmm32,Zvvfmm32,ExceptionsZvvm --enable-experimental-extensions -k
./run_tests.py "$(cat config/ime/sail-ime-rv64/run_cmd.txt)" <work>/sail-ime-rv64/elfs/rv64i/Zvvmm32
```

The suites are per accumulator width: `Zvvmm8` to `Zvvmm64`, `Zvvfmm8` to `Zvvfmm64`, `Zvvmtls8` to
`Zvvmtls64`, `Zvvmttls8` to `Zvvmttls64`, and the privileged suite `ExceptionsZvvm`. Without
`--enable-experimental-extensions`, ACT skips the IME tests.

## Known issues

- QEMU adds each product of a W>1 floating-point multiply-accumulate to C on its own. The specification forms
  the partial sum of the W products first. The W>1 Zvvfmm files fail on `qemu-ime-rv64` at `cp_fp_subdot`.
- QEMU does not trap on several reserved IME cases, for example a multiply-accumulate with `vstart` != 0.
  ExceptionsZvvm fails on `qemu-ime-rv64`.
- The QEMU source maps A and B elements with the layout of the IME specification before commit 3c1b4457: each
  register holds lambda K elements of a row instead of lambda\*W. No test result shows this yet, because the W>1
  files stop at `cp_fp_subdot` first.
- The QEMU exclusions in `config/qemu/ci.yaml` also apply to this QEMU. For example, the
  `Svadu_sv*_Svadu_fault` tests fail.
