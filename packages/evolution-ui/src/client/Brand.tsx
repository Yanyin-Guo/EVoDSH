import {Fragment,type ReactNode} from 'react';
import {PIG_DATA_URI,PRODUCT_NAME} from '../branding.js';
export function GyyPigMark({size=28}:{size?:number}) {
 return <img src={PIG_DATA_URI} width={size} height={size} alt="Gyy 的猪猪研究员" draggable={false} style={{display:'block',flexShrink:0,objectFit:'contain'}}/>;
}
export function GyyBrandName() {
 return <span title="Gyy’s Research Lab" style={{display:'inline-flex',alignItems:'center',gap:8,lineHeight:1,whiteSpace:'nowrap',height:24}}>
  <strong style={{fontSize:21,fontWeight:700,letterSpacing:'-.7px'}}>{PRODUCT_NAME}</strong>
  <span style={{fontSize:12,color:'#9d4271',background:'#fbe9f2',border:'1px solid #ecc2d6',padding:'4px 6px',borderRadius:5,fontWeight:600}}>Gyy ✦</span>
 </span>;
}
/** Replace the official whale decoration without changing the conversation body. */
export function GyyHeroFrame({children}:{children:ReactNode}) {
 return <Fragment>{children}</Fragment>;
}
