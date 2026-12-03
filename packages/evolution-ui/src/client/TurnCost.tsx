import {useSyncExternalStore} from 'react';
import type {TurnTailOwnerProps} from '@deepseek-ai/dsh-client-ui-chat/client';
import {estimateTurn} from '../cost.js';

export function TurnCost({turn}:Pick<TurnTailOwnerProps,'turn'>){
 const source=turn.data.source('turn-tail');
 const tail=useSyncExternalStore(source.subscribe,source.getSnapshot,source.getSnapshot);
 const usage=tail?.tokenUsage;
 if(!usage)return null;
 const estimate=estimateTurn(usage);
 return <div data-evodsh-turn-cost style={{fontSize:13,padding:'8px 0',color:'var(--dsw-alias-label-secondary)',lineHeight:1.8}}>
  <strong>Gyy · 本次回答</strong>　{usage.totalTokens.toLocaleString()} tokens　
  <span style={{marginInlineStart:12}}>{estimate===null?'费用未知（缺少价格或完整用量）':`估算 $${estimate.toFixed(6)} USD`}</span>
  <span style={{display:'block',fontSize:12}}>包含本轮模型工具调用；DeepSeek Flash 按 2026-12-02 峰时目录价估算，实际扣费以服务商账单为准。</span>
 </div>;
}
