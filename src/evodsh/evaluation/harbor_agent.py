"""Optional Harbor BaseAgent integration. No Harbor dependency for the offline demo.

The environment image must already contain a reviewed, built EvoDSH runtime and
an experiment.json pointing to the trusted, quota-enforcing model gateway.
No installer or provider credential is sent into the task environment.
"""
from __future__ import annotations
import json
from pathlib import Path
import tempfile
import uuid

from harbor.agents.base import BaseAgent
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext


class EvoDSHAgent(BaseAgent):
    @staticmethod
    def name() -> str:
        return 'evodsh'

    def version(self) -> str:
        return '0.1.0'

    async def setup(self,environment: BaseEnvironment) -> None:
        result=await environment.exec(command='test -r /opt/evodsh/worker.mjs && test -r /opt/evodsh/experiment.json && node --version',timeout_sec=30)
        if result.return_code:
            raise RuntimeError('pinned EvoDSH runtime and reviewed experiment config must be baked into the Harbor image')

    async def run(self,instruction: str,environment: BaseEnvironment,context: AgentContext) -> None:
        request_id=uuid.uuid4().hex
        remote=f'/tmp/evodsh-request-{request_id}.json'
        with tempfile.TemporaryDirectory(prefix='evodsh-request-') as temporary:
            local=Path(temporary)/'request.json'
            local.write_text(json.dumps({'instruction':instruction,'requestId':request_id}))
            await environment.upload_file(local,remote)
        # UUID-derived path only; instructions are never interpolated into shell code.
        result=await environment.exec(command=f'node /opt/evodsh/worker.mjs {remote}',timeout_sec=900)
        if result.return_code:
            raise RuntimeError('DSH agent worker failed; Harbor remains responsible for independent grading')
        # No self-reported reward or success is read from worker stdout.
        context.metadata={'evodshRequestId':request_id,'usageSource':'trusted-model-gateway-required'}
        # Real token counts must be collected from the external gateway ledger.
        # Unknown usage stays None and blocks RRSI promotion via the domain guard.
