# C4 Curator integration configuration

C4 prepares a native NVIDIA Cosmos Curator Next `robot-action-split`
integration. This directory contains configuration guidance only; it does not
contain a fabricated native Curator YAML file.

The PC workflow must inspect the pinned Cosmos Curator v2.9.0 checkout at:

```text
$HOME/physical-ai-data-curation-runtime/c1/cosmos-curator
```

The pinned upstream commit is:

```text
84f54d844bfc6fdf839848f6644f3fc893f52209
```

Run the read-only inspection first:

```bash
python scripts/inspect_c4_curator_upstream.py \
  --repo-dir "$HOME/physical-ai-data-curation-runtime/c1/cosmos-curator" \
  --evidence-dir physical-ai-data-curation/evidence
```

The user must obtain the native `robot-action-split` template/configuration
from that checkout or its pinned example tooling. Populate only values required
for the generated three-episode LeRobot sample, then persist the exact native
template and rendered configuration as `evidence/C4_CURATOR_TEMPLATE.yaml` and
`evidence/C4_CURATOR_RENDERED.yaml`.

Do not modify the upstream Curator source. Do not add DROID action-binary
support to Curator. Record any source-dataset/action-spec incompatibility in
the upstream and result evidence.

The pinned v2.9.0 registration is `source_dataset = droid_lerobot`. Its native
ACT2 mapping is LeRobot `action` `[7]` to ACT2 `action` and LeRobot
`observation.state` `[7]` to ACT2 `state`. The bridge constructs that state
from cartesian position `[6]` plus gripper position `[1]`; it does not substitute
joint position. Source `float64` values are explicitly converted to Curator-
facing `float32`, and richer state/action fields remain separately preserved.

All generated LeRobot media and runtime outputs must be outside the Git
repository, for example `$HOME/physical-ai-data-curation-runtime/c4/`.

C4 is `IMPLEMENTED / AWAITING_PC_VALIDATION` until the user runs the PC
workflow and persists the required evidence. C4 does not create a C4 closeout
or execute C5.
