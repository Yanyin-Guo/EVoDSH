# Third-party references

EvoDSH's original code is available under Apache-2.0. The repositories below informed interfaces and mechanisms; their complete runtimes are not vendored here. The Apache-2.0 license text in LICENSE is the standard license text.

| Project | License | Reference or dependency |
| --- | --- | --- |
| deepseek-ai/deepseek-harness | MIT | Online runtime dependency; Cordis, SessionEvent, SDK and prompt context APIs |
| google-research/rrsi | Apache-2.0 | Optional Domain interface; original RRSI search/selection remain upstream |
| stanford-iris-lab/meta-harness | MIT | Historical evidence query mechanism reference; no runtime copied |
| syr-cn/PluginRSI | MIT | Single-module mutation, component evidence and reserved final-test budget references; no search engine copied |
| timwhitez/dsh-self-evolving | Apache-2.0 | Real Loader admission lifecycle and independent execution boundary reference |
| harbor-framework/harbor | Apache-2.0 | Optional BaseAgent interface and independent evaluator |
| YuhuaJiang2002/HarnessMM | Apache-2.0 | Decision reuse and complete-task token accounting references; no implementation copied |
| google-research/harness2 | Apache-2.0 | Recursive candidate validation and selection references; no implementation copied |
| langchain-ai/deepagents | MIT | Large-output externalization mechanism reference |
| OpenHands/software-agent-sdk | MIT | Workspace/execution separation reference |

The independent Loader probe follows the lifecycle documented in dsh-self-evolving's `packages/candidate-sdk/src/v011/loader-probe-worker.ts`; it does not reuse its controller. Copyright of the reference project remains with its authors.

Exact inspected commits, paths and file hashes are in [upstream.lock.yaml](upstream.lock.yaml); see [source provenance](docs/source-provenance.md). Optional installations retain their upstream license obligations. Project branding: Gyy · EvoDSH.

## Gyy pig researcher artwork

The sidebar, new-session mark, plugin icon and favicon use `packages/evolution-ui/assets/gyy-pig.svg`, a modified Twemoji U+1F437 pig face. Original graphics: Twitter, Inc. and other contributors; maintained by jdecked/twemoji. Source commit: `b6b55fef1e8636b540a6d016a4729ca8cdf2e60b`, `assets/svg/1f437.svg`. Licensed under [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/). Modifications: Gyy palette, framing, eye highlights, blush, forelock and sparkle. The graphics license, source SVG and provenance are included alongside the asset. This artwork's license is separate from the project's Apache-2.0 code license.
