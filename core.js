(function(root){
'use strict';
const statuses = ['pending','approved','held'];
const profiles = ['source','vertical'];
const version = 1;
const text = (value, limit, name, required=false) => {
  if(typeof value !== 'string' || value.length > limit || (required && !value.trim())) throw Error(name+' 无效。');
  return value.trim();
};
function validate(plan) {
  if(!plan || plan.version!==version || !plan.source || !Array.isArray(plan.clips) || plan.clips.length>100) throw Error('不是 CutRelay v1 清单，或片段超过 100 条。');
  const s=plan.source;
  if(!Number.isInteger(s.durationMs)||s.durationMs<1||s.durationMs>86400000 || !Number.isSafeInteger(s.bytes) || s.bytes<0 || (s.sha256!==undefined && (typeof s.sha256!=='string'||!/^[a-f0-9]{64}$/.test(s.sha256)))) throw Error('素材信息无效。');
  const ids=new Set();
  return {version,source:{name:text(s.name,255,'素材名',true),bytes:s.bytes,durationMs:s.durationMs,...(s.sha256?{sha256:s.sha256}:{})},clips:plan.clips.map(c=>{
    if(!c || typeof c.id!=='string' || !/^[a-z0-9-]{1,40}$/.test(c.id)||ids.has(c.id)) throw Error('片段编号缺失、重复或无效。');
    ids.add(c.id);
    if(!Number.isInteger(c.inMs)||!Number.isInteger(c.outMs)||c.inMs<0||c.outMs-c.inMs<250||c.outMs>s.durationMs) throw Error('片段必须在素材范围内，且至少 0.25 秒。');
    if(!statuses.includes(c.status)||!profiles.includes(c.profile)) throw Error('状态或画幅无效。');
    return {id:c.id,inMs:c.inMs,outMs:c.outMs,title:text(c.title,100,'标题',true),note:text(c.note,1000,'交接备注'),status:c.status,profile:c.profile};
  })};
}
function parseSrt(raw) {
  const out=[];
  const stamp=s=>{
    const [,h,m,ss,ms]=s.match(/^(\d{2}):([0-5]\d):([0-5]\d)[,.](\d{3})$/)||[];
    return h===undefined?NaN:((+h*60+ +m)*60+ +ss)*1000+ +ms;
  };
  for(const block of raw.replace(/^\uFEFF/,'').replace(/\r/g,'').trim().split(/\n\s*\n/)){
    const lines=block.split('\n');
    const i=lines[0].includes(' --> ')?0:1;
    const tokens=(lines[i]||'').trim().split(/\s+/);
    const a=stamp(tokens[0]||''), b=stamp(tokens[2]||'');
    const line=lines.slice(i+1).join(' ').trim();
    if(tokens[1]==='-->' && Number.isFinite(a) && b>a && line) out.push({inMs:a,outMs:b,text:line});
  }
  return out.sort((a,b)=>a.inMs-b.inMs);
}
function suggest(cues,durationMs,used=[]) {
  const result=[]; const seen=new Set(used.map(c=>c.inMs+':'+c.outMs));
  let current=null;
  const flush=()=>{
    if(current && current.outMs-current.inMs>=250 && !seen.has(current.inMs+':'+current.outMs)){
      seen.add(current.inMs+':'+current.outMs); result.push(current);
    }
    current=null;
  };
  for(const c of cues){
    if(c.inMs>=durationMs)break;
    const end=Math.min(durationMs,c.outMs);
    if(current && (c.inMs-current.outMs>2500 || end-current.inMs>24000))flush();
    if(!current)current={inMs:c.inMs,outMs:end,title:c.text.slice(0,74),note:'来自字幕时间窗口；需试听确认上下文。'};
    else current.outMs=Math.max(current.outMs,end);
    if(current.outMs-current.inMs>=10000)flush();
    if(result.length>=12)break;
  }
  flush();
  return result.slice(0,12);
}
const time=ms=>{const s=Math.floor(ms/1000),h=Math.floor(s/3600),m=Math.floor(s/60)%60;return (h?h.toString().padStart(2,'0')+':':'')+m.toString().padStart(2,'0')+':'+(s%60).toString().padStart(2,'0')+'.'+(ms%1000).toString().padStart(3,'0');};
function approved(plan){return validate(plan).clips.filter(c=>c.status==='approved').sort((a,b)=>a.inMs-b.inMs);}
function handoff(plan){
  const p=validate(plan), list=approved(p);
  return ['# CutRelay 发布交接','', '素材：'+p.source.name.replace(/[\r\n]/g,' '),'','仅列入已通过的候选。这个清单不代表已渲染或已发布。','',...list.flatMap(c=>[
    '## '+c.id+' · '+c.title.replace(/[\r\n]/g,' '),
    time(c.inMs)+' → '+time(c.outMs)+' · '+(c.profile==='vertical'?'9:16（完整画面，留边）':'保留原始比例'),
    '',
    c.note||'无备注。',''
  ])].join('\n');
}
const api={validate,parseSrt,suggest,time,approved,handoff};
if(typeof module==='object')module.exports=api;
else root.CutRelay=api;
})(globalThis);
