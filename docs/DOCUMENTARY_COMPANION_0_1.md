# Private documentary companion adapter — 2026-12-28

The opt-in `tools/documentary_companion.py` adapter loads the explicit Framework
repository and delegates descriptor construction and schema validation to its
`tools/v11/documentary_companion.py`. It writes two new files exclusively in the
fresh private candidate directory: documentary-companion.json and
documentary-companion-report.json. It checks source evidence and returns
PASS_REPRESENTATION_CHECK only for a matching reconstructed packet.

A zero-assertion candidate can retain a checked companion without a fake V11
graph or native qualification. When a V11 graph exists, Kristalizer copies the
companion and report into the private workspace as documentary sources, not
canonical registrations. Existing native build/check commands and Framework
compatibility pins remain unchanged; only the original V11 graph goes through
native qualification. Never enable, register, publish, or activate the
companion as a graph.

The producer must pass the original approved facts, exact source hashes and
scope, and a complete ordered graph-proof/deferred partition, not a stripped
version of the data. The companion report is not an editorial approval.
Versioned EncyK replay pins these partner files and leaves earlier receipts
intact. Unknown qualifications are retained, not converted to strings or
guessed semantic identifiers.
