---
name: Local llama.cpp runtime on Replit
description: Runtime compatibility constraint for offline inference in this Replit project.
---

Managed `llama-cpp-python` installs reported success but failed at import because their native library required GLIBC 2.43 while the project runtime provides GLIBC 2.40. Pinning an older package release did not fix the ABI mismatch. The Nix-provided `llama-server` works in this environment.

**Why:** A successful package install does not guarantee that a native inference library can load against the project's system C library.

**How to apply:** Keep the Python app using the Nix-provided `llama-server` bound to `127.0.0.1`. Recheck the native library and system ABI if the Nix channel or package source changes.
