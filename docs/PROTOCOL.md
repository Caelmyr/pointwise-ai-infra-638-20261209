# Replay contract

Each input line contains a UTF-8 JSON object with `op` and the fields in the table. Names are printable ASCII strings of 1–40 characters. Quantities returned with a `_q` suffix use signed integer units of 2⁻²⁰. A campaign fixes the vector width, maximum permitted absolute projected value, and current audit rows. An audit row is `[row_name, features]`. The row name must be unique and each of its signed 16-bit feature values corresponds to one adapter coordinate. Row order determines report order.

| Operation | Fields and effect |
| --- | --- |
| `start` | `label`, `width` (1–48), `limit_q` (0–2⁴⁸), `rows` (1–256). Opens revision 0. |
| `offer` | `ticket`, `worker`, `blocks`. Each block is `[shift, [[coordinate, mantissa], …]]`, with `shift` 0–20 and signed 32-bit mantissas. The weight of a term is its mantissa in units of 2⁻ˢʰⁱᶠᵗ. An offer is issued if a slot is available and the whole resulting slate passes the current audit. `alone_q` reports the offered adapter's individual projection. |
| `take` | `ticket`, `worker`. Returns the exact adapter weights to its owning work process and pins that ticket until the campaign ends. A ticket may be taken once. |
| `refresh` | `rows`. Installs a new audit on the same adapter width and advances the revision. Reports the original slate's projections under the new audit as `before_q`, tickets now staged and claimed, and any withdrawals in issue order. |
| `predict` | No fields. Reports the current exact projections as ordered `[row_name, value_q]` pairs. If the current audit is blocked, no projection is served and `scores_q` is `null`. |
| `end` | No fields. Reports window totals and resets the live state. |

There are at most 20 staged tickets and at most 65,536 issued names per campaign. Each offer contains 1–64 blocks of 1–64 terms. Tickets kept across an audit carry their original weights and owner. Projection refers to the additive result of all staged adapters against each current audit row. The audit check applies independently to each result and includes both endpoints of its range.

An audit revision retains all taken tickets. Withdrawals can only affect pending tickets. The resulting eligible slate passes the new audit and cannot have a feasible strict superset among the tickets that were active immediately before the revision. If there is no slate satisfying the new audit that contains all taken tickets, the campaign is blocked. It keeps the tickets and may recover on a later audit. While blocked it serves no prediction and delivers no additional ticket. An issued name, including a withdrawn name, stays spent until `end`. A held offer never spent the name and can be retried.

An unsuccessful request emits `event: "error"`, `op` and `code` and leaves state unchanged. Invalid JSON and duplicate JSON fields return `bad_json`. Invalid arguments return `bad_operation`, `bad_integer`, `bad_name`, `bad_array`, or `duplicate_row`. Campaign state errors include `no_campaign` and `already_open`. Ticket errors include `no_ticket`, `already_taken`, `spent_ticket` and `ticket_limit`.

A line may contain up to 1 MiB of payload before its newline. If it is larger, the service emits `line_too_large` and resumes with the next line. The last line may end at EOF. A completed line gets its receipt while the input pipe remains open.
