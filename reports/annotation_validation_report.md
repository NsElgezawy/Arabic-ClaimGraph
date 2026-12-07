# Annotation Validation Report

Validation uses only the categories in `annotation_guide.pdf`: EXP, COR, OPN, EXM, XPR, ADV; stance SUP/DIS/NEU; dialect EGY/LEV/GLF/MAG/MSA/MIX; irony 0/1.

## Coverage
| Metric | Value |
|---|---|
| Sheet rows | 400 |
| Unique thread IDs | 400 |
| Threads present in V2 | 400 |
| Labeled threads | 0 |
| Unit slots filled | 0 |
| Key-point cells non-empty | 0 |
| annotator_id non-empty | 0 |
| minutes_spent non-empty | 0 |

## Structural checks
No structural issues: 400 unique thread IDs, all found in V2.

## Excerpt references
| Check | Result |
|---|---|
| Excerpt comment references | 4578 |
| Missing comment IDs | 0 |
| Wrong-thread membership | 0 |
| Depth-label mismatches | 0 |
| Excerpt max depth != full-thread max depth | 256 |

Every excerpt reference resolves to a real V2 comment in the same thread with a matching depth label. The excerpt contains only the top-scoring comments, so its maximum depth is often shallower than the full thread `max_depth`; this is expected and informational.

## Cross-field consistency with V2
All shared fields match the V2 thread table after encoding normalisation.

Raw encoding note: the sheet stores `code_switching` as 0/1 while the corpus stores False/True. This is an encoding difference, not a value conflict; it is normalised in `data/annotations/annotation_sheet_normalized.csv`.

## Label validation
No label issues to validate because no labels are present.

## Agreement
Computable: **False**. No labels are present in the single annotation sheet. The guide requires two independent annotator copies to compute Krippendorff's alpha; only one empty template exists.

## Category distribution
| Category | Count |
|---|---|
| Unit types | {} |
| Stances | {} |
| Irony | {} |
| Dialects | {} |

The sheet defines unit types, stance, irony, thread dialect and key points. It has no explicit relation-label or claim-group columns, so those were not invented or validated.

## Required before annotation can be validated
1. Two annotators fill separate copies of the sheet independently.
2. Each unit must have a `comment_id` that exists in the same thread, a verbatim span, a valid type, irony 0/1 and a valid stance.
3. Thread dialect must be one of EGY/LEV/GLF/MAG/MSA/MIX.
4. Re-run `python scripts/run_data_audit.py` to validate spans, offsets, labels and inter-annotator agreement.
