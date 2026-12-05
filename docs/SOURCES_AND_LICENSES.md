# Sources, Licenses and Verification

| Source | Purpose | Verification status | Outstanding work |
|---|---|---|---|
| [DROID site](https://droid-dataset.github.io/) | Dataset overview and official documentation | Referenced; content not locally copied in C0 | Confirm current release, access process, and license in C2 |
| [DROID dataset page](https://droid-dataset.github.io/droid/the-droid-dataset) | Dataset structure and collection context | Referenced; actual schema unverified | Reconcile claims with acquired RLDS records in C2 |
| [DROID repository](https://github.com/droid-dataset/droid) | Official dataset code and references | Referenced; not cloned in C0 | Review code/data license boundaries before use |
| [DROID policy-learning repository](https://github.com/droid-dataset/droid_policy_learning) | Official policy-learning context | Referenced; not cloned in C0 | Determine whether any dependency is actually needed |
| [RLDS](https://github.com/google-research/rlds) | RLDS conventions and episode semantics | Referenced; not installed in C0 | Verify library version and license in C1 |
| [NVIDIA Cosmos documentation](https://docs.nvidia.com/cosmos/) | Curator product documentation | Referenced; runtime unverified | Verify product/API/version in C1/C4 |
| [NVIDIA Cosmos Curator](https://github.com/NVIDIA/cosmos-curator) | Native curation architecture and implementation reference | Referenced; not cloned in C0 | Verify license, supported release, and integration boundary in C4 |
| [Ray documentation](https://docs.ray.io/) | Ray Data execution concepts | Referenced; not installed in C0 | Verify version and resource behavior in C1/C6 |
| [Lance repository](https://github.com/lancedb/lance) | Lance storage/versioning reference | Referenced; not installed in C0 | Verify license, API, and compatibility in C1/C5 |

## License policy

Repository code, dataset terms, and model-weight terms are separate questions. No legal clearance or redistribution permission is claimed. C2 must preserve the official dataset license and access terms with the acquisition evidence. C1/C4/C5 must record software licenses and notices for every installed component. Candidate embedding models require independent model-license review. Do not reproduce third-party source code in this extension.

## Citation and provenance policy

Every later acquired artifact must have a source URL, acquisition date, version/release identifier when available, checksum, and license reference. The extension may link to public sources but must not imply NVIDIA affiliation or endorsement.
