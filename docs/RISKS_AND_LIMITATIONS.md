# Risks and Limitations

- **Windows/WSL compatibility:** TensorFlow/RLDS, video codecs, Curator, Ray, Lance, and GPU libraries may have conflicting platform constraints.
- **Single-GPU scope:** A workstation experiment cannot establish multi-node throughput, elasticity, or production economics.
- **Dependency conflicts:** TensorFlow and Curator may require isolation; versions must be pinned only after compatibility testing.
- **DROID schema variation:** C2 verified the metadata feature tree, and C3 verified a bounded 100-episode PC decode with three JPEG camera keys, action/action_dict, state vectors, language fields, boundary flags, reward and discount. Optional-field population beyond the observed run, timing, units and coordinate semantics remain unverified.
- **Video fidelity:** Transcoding or frame extraction may alter timing or quality; conversion metadata and checksums are required.
- **Action/observation alignment:** Missing or ambiguous timing can prevent exact frame-to-action alignment; uncertainty must be retained.
- **Embedding limitations:** A model may represent only selected modalities or tasks; dimensions and semantic quality are model-dependent.
- **Lance compatibility:** Physical schema, indexing, and version behavior depend on verified Lance/PyArrow and Curator APIs.
- **Ray memory pressure:** Video and embedding batches can exceed object-store or GPU memory; backpressure and bounded batches are required.
- **GPU out-of-memory:** Model and batch choices must be measured; no C0 performance assumptions are valid.
- **Dataset-size limitations:** DROID-100 is an engineering validation subset, not evidence of production-scale performance or broad robotics generalization.
- **Quality calibration:** Blur, darkness, duplicate, diversity, and other thresholds are provisional until calibrated on verified data.
- **Licensing/redistribution:** Dataset, code, model, and media licenses may differ; no legal clearance is claimed.
- **No customer validation:** There are no asserted customer interviews, adoption, market-size, or willingness-to-pay findings.
- **No production claim:** This is a portfolio architecture and later validation plan, not a production deployment.

C2 completed metadata and integrity inspection; C3 completed a bounded runtime
decode. The 33-file, 31-shard record and C3's 100-episode result do not
establish camera/action synchronization precision, physical units, calibration,
absolute timestamp semantics, broader full-DROID guarantees, or
production-scale performance.

The project must distinguish a single-workstation validation from demonstrated distributed scaling. Any future benchmark must state hardware, software, configuration, data volume, cold/warm conditions, and measurement method.
