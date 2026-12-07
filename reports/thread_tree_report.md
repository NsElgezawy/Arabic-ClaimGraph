# Thread Tree Report

Original IDs, `parent_id` values and depths are preserved. Missing parents are treated as upstream deletions and are reported, not repaired.

| Version | Threads w/ comments | Comments | Roots | Replies | Missing parents | Threads affected | Cycles | Depth mismatches | Depth unverifiable | Unreachable | Max depth |
|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 | 761 | 33924 | 12986 | 20938 | 278 | 125 | 0 | 0 | 417 | 417 | 30 |
| V2 | 871 | 31414 | 12263 | 19151 | 412 | 128 | 0 | 0 | 598 | 598 | 30 |

## V1 integrity checks
| Check | Result |
|---|---|
| Wrong thread references | 0 |
| Invalid parent prefixes | 0 |
| Self-parent comments | 0 |
| Circular references | 0 |
| Roots not at depth 0 | 0 |
| Depth-0 comments not roots | 0 |
| Threads without any root | 0 |
| Unreachable comments | 417 |
| Unreachable threads | 125 |

Example missing-parent records (deleted upstream):
| comment_id | thread_id | parent_id | depth |
|---|---|---|---|
| 19s5b5i0ovwx1 | 1xnzx16 | t1_19s5an2bud7c2 | 1 |
| 19s5bej2tp9b5 | 1xnzx16 | t1_19s5badvcsr51 | 1 |
| 19s5bi253rcrk | 1xnzx16 | t1_19s5bgj65paw1 | 1 |
| 19s5birli0bj5 | 1xnzx16 | t1_19s5badvcsr51 | 1 |
| 19s5bj7co7bz6 | 1xnzx16 | t1_19s5badvcsr51 | 1 |
| 19s5bjem2tso2 | 1xnzx16 | t1_19s5b5wjx48dc | 1 |
| 19s5blual0msl | 1xnzx16 | t1_19s5bflpc6esl | 1 |
| 19sdow0vdb8wz | 1xrqsix | t1_19sdo2m1dabqa | 1 |
| 19sdqtnt4pnfk | 1xrqsix | t1_19sdqqb9rcsm8 | 1 |
| 19sdrafqnok4l | 1xrqsix | t1_19sdr0hgw7vfo | 1 |

## V2 integrity checks
| Check | Result |
|---|---|
| Wrong thread references | 0 |
| Invalid parent prefixes | 0 |
| Self-parent comments | 0 |
| Circular references | 0 |
| Roots not at depth 0 | 0 |
| Depth-0 comments not roots | 0 |
| Threads without any root | 0 |
| Unreachable comments | 598 |
| Unreachable threads | 128 |

Example missing-parent records (deleted upstream):
| comment_id | thread_id | parent_id | depth |
|---|---|---|---|
| eamk8ao | a0ipfk | t1_eamhumy | 1 |
| eammdu4 | a0ipfk | t1_eaml0nk | 1 |
| e1k8rm7 | 8uv5io | t1_e1k828f | 1 |
| e1k90eg | 8uv5io | t1_e1k8x4y | 1 |
| ecr12ww | aacm8p | t1_ecqwiha | 1 |
| ecr3o3s | aacm8p | t1_ecr3gmf | 1 |
| fce3k8a | egxt6n | t1_fccmqyg | 1 |
| esch8mh | c713i8 | t1_esch1sx | 1 |
| fbzlsjr | ef9077 | t1_fbzknr4 | 1 |
| fbzm2k8 | ef9077 | t1_fbzlvbv | 1 |

## Depth distribution
**V1** (depth: comments): 0: 12986, 1: 8007, 2: 4635, 3: 2801, 4: 1737, 5: 1145, 6: 802, 7: 546, 8: 362, 9: 249, 10: 178, 11: 118, 12: 79, 13: 65, 14: 45, 15: 37, 16: 29, 17: 25, 18: 17, 19: 11, 20: 9, 21: 7, 22: 7, 23: 6, 24: 6, 25: 5, 26: 4, 27: 2, 28: 1, 29: 2, 30: 1
**V2** (depth: comments): 0: 12263, 1: 7632, 2: 4302, 3: 2508, 4: 1540, 5: 988, 6: 657, 7: 459, 8: 304, 9: 201, 10: 134, 11: 97, 12: 66, 13: 52, 14: 41, 15: 33, 16: 27, 17: 25, 18: 18, 19: 14, 20: 12, 21: 7, 22: 7, 23: 6, 24: 6, 25: 5, 26: 4, 27: 2, 28: 1, 29: 2, 30: 1

## Interpretation
- All parent links point either to the thread (`t3_<thread>`) or to another comment (`t1_<comment>`); no invalid prefixes or wrong-thread references were found.
- Missing parents are comments whose upstream parent was deleted before collection. They are preserved as orphan records with their stored depth; depth cannot be recomputed for them and is marked unverifiable rather than guessed.
- No cycles, self-parent links, or depth inconsistencies were found among comments whose full parent chain survives.
- Orphan records are listed in `data/processed/orphan_records.csv` and remain in `data/clean/` with `parent_missing=true`.
