/** DSH's own UI stacks, with explicit Simplified Chinese fallbacks on Linux.
 * Keep user font preferences first via the existing theme variables.
 * Never put bare monospace last: that can select SimSun for Chinese.
 */
export const nativeTypographyCss=`
html:root{
 --dsh-font-family-text-default:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Hiragino Sans GB","Microsoft YaHei","Helvetica Neue",Helvetica,Arial,"Noto Sans CJK SC","Noto Sans SC","Source Han Sans SC",sans-serif;
 --dsh-font-family-code-default:"SF Mono","JetBrains Mono","Fira Code",Consolas,"Liberation Mono",Menlo,Courier,"PingFang SC","Microsoft YaHei","Noto Sans CJK SC","Noto Sans SC","Source Han Sans SC";
}
`;
