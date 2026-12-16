# sail-rv64-experimental

`sail-rv64-experimental` is `config/sail/sail-rv64-max` with the Integrated Matrix Extension (IME). It runs the IME
suites in the `sail-rv64-experimental` job of `.github/workflows/regress.yml`. Sail is both the reference model and
the DUT, so the job shows that the IME tests build, select, and pass their self-checks.

## Interim reference model

The official Sail release does not implement IME. Until it does, this configuration needs:

- The Sail IME fork, Openchip-Software/sail-riscv pull request 16 (branch `ime-fix/sail-discloses-only-rnd-frm-implement-selectable`).
  CI builds it from the commit pinned in `.github/scripts/install-sail-ime.sh`.
- The IME overlay of riscv-unified-db. The `riscv-udb` release does not define IME. ACT installs `riscv-udb` from
  the Openchip-Software fork, branch `ime/py-main`, at the commit pinned in the `[tool.uv]` sources of
  `pyproject.toml`. That package bundles the overlay, and `sail-rv64-experimental.yaml` selects it with
  `arch_overlay: ime`.

Both follow the IME specification at commit `58810918`. When a Sail release and a `riscv-udb` release define IME,
the job uses those releases, and the pinned commits go.

The Sail IME fork is based on Sail 0.16. ACT requires Sail 0.17.1, so set `ACT_ALLOW_ANY_SAIL_VERSION=1` to run
this configuration. `sail.json` uses the Sail 0.16 schema. It is the `sail.json` of `sail-rv64-max` before the
Sail 0.17.1 update, with the IME and the keys that the Sail IME fork requires. `sail-rv64-experimental.yaml` therefore does not declare the extensions that
`sail-rv64-max` added for Sail 0.17.1: Shlcofideleg, Smcdeleg, Ssccfg, Smcsrind and Sscsrind.

`config/sail/ci.yaml` excludes this configuration from the matrix. The matrix uses the official Sail release, which
has no IME.

## Configuration

- VLEN is 1024, as in `sail-rv64-max`. The IME tests are generated for VLEN up to 1024 by default.
- The lambda lists are the values that the specification permits for VLEN 1024, where VLEN/(SEW\*lambda^2) is 1, 2,
  4, 8 or 16: `SUPPORTED_LAMBDA_SEW8: [4, 8]`, `SUPPORTED_LAMBDA_SEW16: [2, 4, 8]`, `SUPPORTED_LAMBDA_SEW32: [2, 4]`
  and `SUPPORTED_LAMBDA_SEW64: [1, 2, 4]`.
- The `ZVVM_FP_*` parameters disclose the floating-point profile of Sail: G=1, psm=0, rnd=xct. `sail.json` selects
  rnd=xct with `extensions.Zvvfmm.rnd`.
- In Sail a family flag (`Zvvmm`, `Zvvfmm`) enables every type of its family. `sail.json` sets the families to false
  and each type that the UDB configuration declares to true. `Zvvmttls` is enabled.
- The OFP8-accumulator types are not declared. The pinned Sail raises an illegal-instruction exception for them.
- Sail enables IME only with `--enable-experimental-extensions`. ACT passes it to the reference model when
  `ENABLE_EXPERIMENTAL_EXTENSIONS=True`, and `run_cmd.txt` passes it to the DUT.

## Running locally

```bash
.github/scripts/install-sail-ime.sh <install-dir>
export PATH=<install-dir>/bin:$PATH ACT_ALLOW_ANY_SAIL_VERSION=1
ENABLE_EXPERIMENTAL_EXTENSIONS=True EXTENSIONS=Zvvmm32,Zvvfmm32,ExceptionsZvvm \
  CONFIG_FILES=config/sail/sail-rv64-experimental/test_config.yaml make elfs
./run_tests.py "$(cat config/sail/sail-rv64-experimental/run_cmd.txt)" work/sail-rv64-experimental/elfs
```

The IME suites are per accumulator width: `Zvvmm8` to `Zvvmm64`, `Zvvfmm8` to `Zvvfmm64`, `Zvvmtls8` to
`Zvvmtls64`, `Zvvmttls8` to `Zvvmttls64`, and `ExceptionsZvvm`. `EXTENSIONS=Zvvmm` selects nothing.
