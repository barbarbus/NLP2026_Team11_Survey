# RAGTruth field verification with full source records

- [Experiment report and English summary](Context_Control_Report.md)
- [Full-source comparison protocol](Context_Control_Protocol.md)
- [Yes/no wording follow-up protocol](Polarity_Followup_Protocol.md)
- [Paired results](context_controls/summary.json)
- [Release checksums and replay record](context_controls/Release_Manifest.json)

From the repository root, run `python -B Evaluator_Study/audit_context_controls.py` to replay the analysis from the saved model outputs. The replay uses Python's standard library and does not need model weights or a running model service. The projected-field outputs and reference key are under `paired_controls/`. The full-record and wording-follow-up outputs are under `context_controls/`.

This branch contains the experiment release prepared from local research commit `085dee1`.
