# Arabic ClaimGraph v0.5 | Connected components

Read-only source SHA256 9dd77fcb8e4790b7df34aae37786dbe8d11a3603c4658a80647b1723ee1d71e6
Frozen manifest SHA256 f8b536c09fb1f009bc565676b718df07ee380c7df501c3c4c05a5419ed7d83ee

6,826 records minus 15 legacy duplicates, 8 empty normalized replies (including two emoji-only) and 45 additional duplicates after removing links, handles and markup leaves 6,758 pairs. The previous 6,572-row export discarded 186 overlapping rows. This revision retains their groups together. See duplicate_review.csv for all 60 removed IDs and retained counterparts. Among 44 repeated clean pairs one had conflicting majority labels. Two support labels outweighed one comment label. Source order resolved ties. No manual labels.

340 distinct source posts map to 335 cleaned posts because five pairs differ only in URLs, mentions or spacing. Source hashes remain in the manifest. Connected components link posts sharing a normalized reply. There are 206 components. The largest contains 119 posts and 3,943 replies, so training observations are highly clustered. A mixed integer solver minimized deviations from 49 cleaned posts, 50 source posts and 1,014 replies in each holdout with proportional stance counts. The earlier candidate had 5,024 / 982 / 752 replies. Stance labels were used for stratification only, never as sentiment or reverse inputs.

```
     split  M1 posts  M2/M3 replies  M4 subsets
      test        49           1014          49
     train       237           4730         990
validation        49           1014          49
            source_posts  components
split
test                  49          49
train                241         114
validation            50          43
stance      comment  deny  support
split
test            342   284      388
train          1594  1327     1809
validation      342   284      388
Stance percentages
stance      comment    deny  support
split
test         33.728  28.008   38.264
train        33.700  28.055   38.245
validation   33.728  28.008   38.264
Sentiment proxies
sentiment   negative  neutral  positive
split
test             624       95       295
train           2022      591      2117
validation       595       52       367
```

Maximum stance deviation from overall prevalence is 0.0330 percentage points. Checks passed for disjoint components, source and cleaned post IDs, exact and normalized posts and replies, and row IDs. Matching folds Arabic variants and removes diacritics and punctuation. Semantic paraphrases and shared users are outside these checks. All four exports were read back and checked against their split.

## Frozen sentiment inference

Selected [CAMeLBERT-DA](https://huggingface.co/CAMeL-Lab/bert-base-arabic-camelbert-da-sentiment) revision `b0df630d23e5aa5f8a326017605337f6d0863ecd` for colloquial reply text. Its dialect-specific backbone is a closer match to conversational replies than the broader [Mix variant](https://huggingface.co/CAMeL-Lab/bert-base-arabic-camelbert-mix-sentiment). Both use ASTD, ArSAS and SemEval for sentiment fine-tuning. Selection reflects domain fit. There are no independent gold sentiment labels here to establish superiority or measure accuracy.

Local inference used 6,577 unique cleaned replies for 6,758 rows. No post, stance, annotator or split entered the classifier. The model ran in evaluation mode with gradients disabled. The classifier's original training corpus cannot be checked for overlap from these files.

* M1 uses post alone. Targets average all reply softmax vectors per post, so an uncertain reply contributes to multiple categories. These uncalibrated estimates sum to one. Multiply by 100 to display percentages.
* M3 uses the highest probability class per training reply. Validation and test M3 files have no sentiment labels. Keep sentiment_scores.csv and pairs.csv out of model inputs. For evaluation condition on future M1 predictions only.
* sentiment_scores.csv is keyed by reply ID and includes three probabilities, the top class and maximum score. 521 replies scored below 0.60, a descriptive warning threshold. None were dropped. Sarcasm, ambiguity and missing context may affect predictions. Top labels changed on 4873 rows versus the lexicon. This is disagreement, not accuracy gain.

## Other model safeguards

* M2 uses reply only. Stance concerns the designated entity. IDs and folds are metadata. For future M4 scores use oof_roles.csv for each fold, fitting only on fit rows and predicting only predict rows. Exclude rows share normalized replies with that fold. Post and reply isolation checked for all five folds.

* M4 uses replies only. Join future M2 scores by ordered reply IDs, out-of-fold for train and train-only estimates for holdouts. Hide IDs and references from inputs. Up to five shuffled subsets per training post and one fixed subset per evaluation post. Reference weights sum to one per post.
* Learning curves use the first 59, 118 and 237 training posts in train_order.csv. Use validation for selection and reserve test for final scoring. No training or downstream evaluation ran.
