# Quarantine

Records in this folder are hard-invalid according to the audit rules.
They are copied here with explicit reasons and are excluded from `data/clean/`. No source file was modified.

Rules:
- empty required field (thread_id, comment_id, parent_id, body)
- non-numeric depth / score / created_utc
- negative depth
- created_utc outside 2005-2027
- comment referencing a thread absent from the thread table
- duplicate comment_id (first occurrence retained)
- invalid thread created_utc_iso
- comment whose parent thread is quarantined

Uncertain but valid records (orphans with deleted parents, unverifiable depth) are NOT quarantined; they remain in `data/clean/` with flags.

## Counts

| Version | Quarantine rows | Quarantined comments | Quarantined threads |
|---|---|---|---|
| V1 | 0 | 0 | 0 |
| V2 | 0 | 0 | 0 |
