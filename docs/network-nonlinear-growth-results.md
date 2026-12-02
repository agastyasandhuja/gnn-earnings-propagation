# Fixed nonlinear graph experiment

The trained graph model **fails the preset research screen**. It makes a small improvement over a matched neural model but performs worse than the simpler linear forecast. No profitable trading edge or analyst-beating dollar EPS forecast has been established.

The dataset contains22,316 audited forward-quarter reports and116,525 dated customer-company observations. Both models use identical inputs, parameter counts, training-only normalization and sector dictionaries. The graph encoder transforms customers individually before averaging; its matched comparator averages customer inputs before transforming them. Each uses exactly30 epochs, CPU float64, AdamW and fixed seeds17,29,43. Every seed is retained; ensemble predictions average all three. Two chronological fits produce twelve saved checkpoints. There was no architecture, epoch, seed or cohort search.

| Evaluation | Graph ensemble MSE | Matched mean encoder MSE | Augmented linear MSE |
| --- | ---: | ---: | ---: |
| Earlier stability,2013–2018 |0.212110|0.212358|0.212406|
| Recent primary,2019–2025 |0.257895|0.258889|0.245366|

Metrics weight issuers equally. The recent sample contains10,914 reports,1,477 issuers and28 populated calendar quarters. Relative to the matched neural model, graph MSE improves0.3841% and MAE improves0.1793%. The MSE improvement is below the required1%; its five-comparison one-sided99% block-bootstrap lower bound is−0.00108643, crossing zero. Relative to the augmented linear model, graph MSE is5.1064% worse and MAE is3.9724% worse. The joint primary screen fails. Earlier stability improves MSE and MAE slightly over the matched encoder but cannot rescue the recent failure.

The independent audit passed for every event, dated customer link, numeric input, source report identity/availability and reconstructed graph mean. It refit training-only normalization, reproduced all twelve checkpoints using separate NumPy inference, and recalculated all predictions, issuer losses, fixed5000 four-quarter bootstrap draws and decision rules. It does not independently repeat optimization or semantically certify every original SEC filing. The existing source-quality restrictions and conditional issuer population still apply.

Targets are bounded original reported GAAP EPS growth, not dollar EPS, analyst surprise or stock returns. The historical primary outcomes had already been inspected during prior research, so this is not pristine confirmation. Do not attribute the ordinary model's improvement over naive growth forecasts to the network, or infer a trading edge from it. This result supplies no basis for further parameter tuning on the same evaluation period.

Protocol: `docs/protocol-nonlinear-network-growth.md`. Pretraining protocol/implementation freezes and terminal logs: `data/acquired/network_nonlinear_growth_20261126/`. Inputs, all seed losses and checkpoints, predictions, immutable pre-audit results and companion independent audit: `output/network_nonlinear_growth_v1/`. The result file's `independently_audited:false` records its state at scoring time; the later `independent_audit.json` is the audit receipt and preserves that original file unchanged.
