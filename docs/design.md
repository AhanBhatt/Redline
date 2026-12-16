# Where the decision comes from

A supplier can deliver the requested change and introduce another change in the same revision. A shape difference alone cannot establish whether a purchase request permits both edits.

## Product research

* [CADelta](https://github.com/meellm/CADelta) offers visual STEP differences. [caddiff](https://github.com/angel291592/caddiff) compares assemblies and exposes changes to downstream programs. Use changed versus unchanged as a shared comparison task.
* [CADProps](https://www.cadprops.com/tools/compare-cad-files/) separates visual overlays from solid comparison. Keep rendering downstream of measurement. Preserve coordinates so that a movement remains visible.
* [Bild Meru](https://www.getbild.com/meru-delta) links geometric changes with written explanations. A reviewer here also needs the buyer's original words next to the affected feature.
* [CompareVidia](https://www.capvidia.com/products/comparevidia) documents validation across geometry, annotations and tolerances. Explicitly identify the covered geometry and distinguish computational precision from a specified tolerance. Redline does not inspect PMI.

These are published capabilities. Direct performance comparisons require equivalent inputs and successful executions.

## Boundaries

Use separate interfaces for original measurements, request interpretation and comparison. Interpretation receives the note and original hole inventory only. Only the deterministic comparison receives both sets of evidence. A missing instruction needs clarification. A processing error or unknown shape blocks a recommendation. Only a person can record a decision.

Keep STEP inputs by content hash and immutable results by run. An imported successor invalidates outstanding decisions on earlier revisions. Local SQLite transactions pair a review with a single retryable event. The only recipient is an in-process test inbox.

Use an analytic, deliberately narrow geometry reader for offline operation and a separate kernel validation path for independent solid checks. Project recovered surfaces into an orthographic viewport so dimensions, section and change markers share one coordinate frame. Nothing in the display path feeds back into comparison.
