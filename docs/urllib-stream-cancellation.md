---
name: Interrupting urllib streaming responses
description: Behavior observed when another thread closes an active urllib response during a blocking read.
---

Closing a streamed `urllib` response from another thread wakes the blocked reader, but Python 3.13.11 may raise an `AttributeError` from the reader while the response closes its file pointer.

**Why:** A concurrent close can interrupt the response reader between its internal file checks, so treating every resulting exception as a model failure would surface a false error during a deliberate stop.

**How to apply:** Suppress reader-side close errors only when the shared cancellation state is set, and release the generation lock in a `finally` block.
