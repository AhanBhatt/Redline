# Frozen comparison plan

Compare hybrid interpretation followed by deterministic reconciliation against the narrow regex control and direct local judgment on the same 48 generated pairs. Report rules and schema-constrained extraction separately. No measurement caches. The hybrid policy uses rules first. The offline application defaults to rules because validation showed lower tail latency at equivalent accuracy.

Primary outcomes are false PASS out of 32, true PASS out of 16, macro-F1 and the decisions on the eight extra-change cases. Retain errors and abstentions. Desired result is zero false passes, at least 15 true passes and a better macro-F1 than both comparison methods. These goals do not justify tuning on the final sample.

The [declaration](../reports/freeze.json) records the code digest, model, prompt digests, thresholds via source, and inference settings before opening the reserved scoring files. The [protocol](evaluation.md) describes the ordering, timing and scoring rules. The starter generator exposes its note templates in source code. These are separate designs with reserved labels, not a blind external study. No labels or benchmark identifiers enter request extraction.

Before freezing, we hardened STEP metadata checks and corrected the interpretation of a prohibited size accompanied by an explicit global instruction to retain dimensions. That change followed four stress-suite errors. The [repeat measurement](../reports/regression-stress.json) on the same stress suite is a regression check, with 72/72 correct. Keep the original 68/72 result for comparison. After this freeze, reserve any further changes to the measured pipeline for a future study with new data.

## Follow-up declaration

After closing the initial study, we added complete-clause normalization for spelling variants, polite commands, reordered dimensions, engineering arrows and explicit retention of all features. We used separately authored minimal contrasts for development. We did not rerun or tune on the reserved cases.

For this [second freeze](../reports/followup/freeze.json), a separate agent with no access to the parser, previous examples or scores authored eight new designs and 48 requests with the same six categories. This is an internal synthetic test. The authors shared a model family and task definition. The input and answer files were kept out of the implementation context until the freeze. Compare the same methods and report the same denominators as above. Do not pool these results or attribute a change in accuracy across different samples to the new parser alone.

| Predeclared file | SHA-256 |
|---|---|
| Generator | `ad3c321620a6cc276c579c8454d0595048f63812c699e9b373072e2a35567d94` |
| Inputs | `07769dce34dafa5986aa0400c3a420ba0d9998f3bc6b4ec2a529e0e0c40af3f2` |
| Keys | `d61e92f97cc2745f40c9045c2dfa69a3d9eb11442b005d8cc81c1e89ad568efc` |

## Independent request set

For the [third freeze](../reports/independent/freeze.json) we added a way to check a proposed single-hole edit against the source evidence when the deterministic grammar cannot parse a whole sentence. Unsupported edits and conflicting statements still require clarification. Another author working in an isolated agent context generated eight designs and 48 requests without seeing our software or earlier studies. The same internal authorship caveat and predeclared measures apply. This is the last comparison in this series. Preserve all three, including failures.

| Predeclared file | SHA-256 |
|---|---|
| Generator | `e4b4e832712aa6f59847f933486d5f897f4fd7e707007ab56cb9a38f4b689807` |
| Inputs | `fd62a2943eafe12d8998441dffcd3bfb635eeccad64a44023c4c2c2cb8f02170` |
| Keys | `c4ebb40c5fa85c2a804db429b8c30ab65c6d5fca709cb37778e94e5e757ef5da` |

## Release-source request set

The [release freeze](../reports/release-study/freeze.json) and [generator](../scripts/fresh_study.py) were committed at `5c71532` before authoring. A separate local model received eight scenario briefs with feature IDs and dimensions. It had no access to the reader, candidate geometry, previous cases or scores. It authored six buyer requests per design. The assembler applied the predefined revisions and labels. [Authoring prompt and environment](../reports/release-study/author.json)

The labels express the intended scenario in each brief. A post-run check identified RL-020, where the author said “the specified hole” without naming one, and RL-022 and RL-038, where the language about preserving all features was unclear. We kept the declared keys and report the full scores alongside these flaws. This synthetic study does not establish how reviewers write or interpret real purchase notes.

| File | SHA-256 |
|---|---|
| Assembled inputs | `f4b4324f3131410c71cf47d7f97f37192780300f3f5216a0db8005c8745f256f` |
| Assembled keys | `2c99ac917f1e76a4ba2f69930df2212c38e8b4b9d609d6ebae42005149aabd4c` |
