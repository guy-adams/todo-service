# Security Context Lake

A **Context Lake** of baseline security specifications **inherited** by every product.

Unlike the product lake, these specs are a **security floor**: the composition step treats
them as the minimum. A product spec may make them *stricter* but must never relax them.

| Spec | What it guarantees |
|------|--------------------|
| [input-validation.md](specs/input-validation.md) | Strict schema validation, size limits, injection & mass-assignment prevention |
| [authentication-and-authorization.md](specs/authentication-and-authorization.md) | Authn on writes, server-side authz, no hard-coded creds |
| [data-protection.md](specs/data-protection.md) | Safe errors, secrets out of source, TLS in prod, least-data logging |
| [dependency-and-supply-chain.md](specs/dependency-and-supply-chain.md) | Pinned deps, minimal surface, vuln scanning |

See [README.md](../README.md) for the full spec-inheritance pipeline.
