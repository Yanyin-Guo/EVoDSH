# Admission image contract

`Dockerfile.admission` extends an existing audited runtime image. `RUNTIME_IMAGE` must be a digest reference; the final image must also be recorded and invoked by digest.

The runtime must contain Node matching upstream.lock.yaml and the fixed Cordis, Loader, Session Projection and SystemPrompt packages under `/opt/evodsh/node_modules`. Dependencies and lockfiles are prepared by the trusted operator, never installed by candidate code. The runner's `/tmp` is writable; `/candidate` and the image root are read-only.

Only a materialized capsule containing `plugins/evolvable/**` may be mounted. Do not mount a whole Git worktree. Network is disabled for build/admission. Inference evaluation requires a separate Harbor environment and gateway policy; do not relax the admission runner's network restrictions to turn it into an inference runner.
