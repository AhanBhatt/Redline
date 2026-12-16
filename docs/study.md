# Frozen comparison plan

Compare hybrid interpretation followed by deterministic reconciliation against the narrow regex control and direct local judgment on the same 48 generated pairs. Report rules and schema-constrained extraction separately. No measurement caches. The hybrid policy uses rules first. The offline application defaults to rules because validation showed lower tail latency at equivalent accuracy.

Primary outcomes are false PASS out of 32, true PASS out of 16, macro-F1 and the decisions on the eight extra-change cases. Retain errors and abstentions. Desired result is zero false passes, at least 15 true passes and a better macro-F1 than both comparison methods. These goals do not justify tuning on the final sample.

The [declaration](../reports/freeze.json) records the code digest, model, prompt digests, thresholds via source, and inference settings before opening the reserved scoring files. The [protocol](evaluation.md) describes the ordering, timing and scoring rules. The starter generator exposes its note templates in source code. These are separate designs with reserved labels, not a blind external study. No labels or benchmark identifiers enter request extraction.

Before freezing, we hardened STEP metadata checks and corrected the interpretation of a prohibited size accompanied by an explicit global instruction to retain dimensions. That change followed four stress-suite errors. The [repeat measurement](../reports/regression-stress.json) on the same stress suite is a regression check, with 72/72 correct. Keep the original 68/72 result for comparison. After this freeze, reserve any further changes to the measured pipeline for a future study with new data.
