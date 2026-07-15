# Product Context Lake

A **Context Lake** is a pool of baseline OpenSpec specifications that every product in the
organisation **inherits**. This lake holds the *product / engineering* baseline for building
good web services:

| Spec | What it guarantees |
|------|--------------------|
| [web-api-standards.md](specs/web-api-standards.md) | REST over HTTP, correct status codes, JSON, OpenAPI, consistent errors, pagination |
| [api-versioning-and-compatibility.md](specs/api-versioning-and-compatibility.md) | Explicit versioning and enforced backwards compatibility |
| [testing-and-quality.md](specs/testing-and-quality.md) | A runnable, deterministic automated test suite |
| [observability-and-operability.md](specs/observability-and-operability.md) | Health checks, structured logging, env config |

## How inheritance works
These specs are **base classes**. When a specific product spec (e.g. the ToDo service) is
composed with this lake, the composed *unified spec* contains every requirement here,
specialised to the product. A product may make a requirement stricter or more concrete;
it should not contradict a baseline.

See [README.md](../README.md) for the full spec-inheritance pipeline.
