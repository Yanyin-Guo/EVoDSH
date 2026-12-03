import {PIG_DATA_URI} from './brand-asset.js';
import {nativeTypographyCss} from './typography.js';
export const PRODUCT_NAME='EvoDSH';
export const CREATOR='Gyy';
export const PRODUCT_TITLE='Gyy · EvoDSH';
export {PIG_DATA_URI};

/** Preserve session titles while replacing only the upstream product suffix. */
export function brandedDocumentTitle(title:string):string {
 if(/^DeepSeek\s*Harness$/i.test(title.trim()))return PRODUCT_TITLE;
 return title.replace(/(\s[—–|·-]\s*)DeepSeek\s*Harness\s*$/i,`$1${PRODUCT_TITLE}`);
}
/** Deployment presentation only: no package IDs, API names or provenance are rewritten. */
export function brandIndexHtml(html:string):string {
 let out=html.replace(/<title\b[^>]*>[\s\S]*?<\/title>/i,`<title>${PRODUCT_TITLE}</title>`);
 out=out.replace(/<link\b[^>]*\brel\s*=\s*["'](?:icon|shortcut icon|apple-touch-icon|mask-icon)["'][^>]*>/gi,'');
 const head=`<link rel="icon" type="image/svg+xml" href="${PIG_DATA_URI}"><meta name="application-name" content="${PRODUCT_TITLE}"><meta name="author" content="${CREATOR}"><style id="gyy-native-typography">${nativeTypographyCss}</style>`;
 return out.replace(/<\/head>/i,head+'</head>');
}
