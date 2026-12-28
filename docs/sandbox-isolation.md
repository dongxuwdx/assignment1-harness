# Code Execution Sandbox: Isolation Comparison

| Approach | Relationship to Host | Security Risks | Mitigations |
|---|---|---|---|
| Process-level restriction (`sandbox-exec`, `bwrap`) | Shares kernel; restricts permissions by policy | Anything not blocked by rules is allowed; kernel bugs can allow escape; without resource limits, can exhaust memory/CPU | Default-deny, allowlist explicitly; keep OS patched; limit resources via `ulimit` or cgroups |
| Container (Docker) | Shares kernel; isolated filesystem and network namespaces | Kernel bugs can allow escape; `--privileged`, mounting sensitive paths, or Docker socket is high risk | Avoid privileged mode and socket mounts; run non-root; `--network none`, `--memory`, read-only mounts; use gVisor for high-risk workloads |
| VM / microVM | Separate kernel; stronger isolation | Hypervisor bugs; overly permissive shared folders or networking can leak data | Keep hypervisor patched; minimize shared directories; restrict egress; destroy after use |
| Remote sandbox | Runs on a remote machine; cannot touch local host | Code and data are sent to the provider; credentials inside the sandbox could leak | Send only necessary data; use short-lived, least-privilege tokens instead of long-lived keys; restrict egress; check provider data retention policy |

From top to bottom, host protection generally gets stronger while cost and startup overhead increase. Configuration matters more than technology: a privileged container can be more dangerous than a tightly scoped process-level sandbox.

General principles: least privilege, network disabled by default, no sensitive credentials inside the sandbox.

## Notes

- On macOS, Docker runs inside a Linux VM, so a container escape lands in that VM first (host directories mounted into the container can still be modified).
- This assignment's sandbox (`cs329z_hw1/sandbox.py`) uses process-level restriction:
  - macOS uses `sandbox-exec` (marked deprecated in man pages, still functional); Linux uses `bwrap`.
  - Policy is default-allow with explicit denials: no network; writes restricted to workspace; cannot read home directory or repo (except workspace and Python installation).
  - Windows has no OS-level isolation; other platforms also fall back to command allowlisting, clean env, and timeouts when isolation tools are unavailable.
  - Memory, CPU, and disk usage are not capped.
