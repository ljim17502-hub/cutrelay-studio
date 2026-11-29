'use strict';
(() => {
const $=id=>document.getElementById(id), ui=window.CutRelay, video=$('video');
const labels={pending:'待审',approved:'已通过',held:'暂缓'};
let plan, selected, filter='all', media=null, revision=0, dirty=false, clipStop=null;
const element=(tag,className,value)=>{const e=document.createElement(tag);e.className=className||'';if(value!==undefined)e.textContent=value;return e;};
const report=(value,error=false)=>{$('status').textContent=value;$('status').classList.toggle('error',error);};
const current=()=>plan.clips.find(c=>c.id===selected);
const pos=()=>Math.round(video.currentTime*1000);
const available=()=>Boolean(media && video.readyState>=1 && !video.error);
const exact=(a,b)=>Boolean(a?.sha256&&a.sha256===b?.sha256&&Math.abs(a.durationMs-b.durationMs)<=120&&a.bytes===b.bytes);
const basic=(a,b)=>Boolean(a&&b&&a.name===b.name&&a.bytes===b.bytes&&Math.abs(a.durationMs-b.durationMs)<=120);
function disconnect(){
  if(media){
    video.pause();video.removeAttribute('src');video.load();
    if(media.object)URL.revokeObjectURL(media.url);
  }
  media=null;clipStop=null;
}
function installMedia(next){
  disconnect();media=next;video.src=media.url;
  if(media.demo)video.poster='assets/poster.png';else video.removeAttribute('poster');
}
function setPlan(next){
  plan=ui.validate(next);selected=plan.clips[0]?.id;filter='all';dirty=false;render(true);
}
function demo(){
  ++revision;
  const d=window.CutRelayDemo;
  installMedia({url:'assets/demo.webm',demo:true,info:d.source});
  setPlan(d);
  report('已打开合成演示。选一条候选，或导入你的素材。');
}
function select(id, jump=true, restoreFocus=false){
  selected=id;render(true);
  if(jump&&available()){
    clipStop=null;
    video.pause();
    video.currentTime=current().inMs/1000;
  }
  if(restoreFocus)document.querySelector('.item[aria-current="true"]')?.focus({preventScroll:true});
}
function render(fill){
  const c=current(), s=plan.source, ready=ui.approved(plan);
  $('sourceName').textContent=media?.demo?'创作者课 · 合成演示':s.name;
  $('sourceMeta').textContent=(media?(media.demo?'合成样片':s.sha256?'素材已绑定 · SHA-256':'素材已载入 · 未校验哈希'):'素材待载入')+' / '+ui.time(s.durationMs);
  $('screenTag').textContent=media?.demo?'DEMO · 合成样片':media?'LOCAL · 本机素材':'OFFLINE · 等待载入';
  $('seek').max=s.durationMs;
  $('duration').textContent='/ '+ui.time(s.durationMs);
  $('total').textContent=plan.clips.length;
  $('ready').textContent=ready.length;
  $('readyDuration').textContent=ui.time(ready.reduce((sum,item)=>sum+item.outMs-item.inMs,0));
  $('progress').style.width=(plan.clips.length?ready.length/plan.clips.length*100:0)+'%';
  $('writeHandoff').disabled=!ready.length;
  $('edit').hidden=!c;$('noEdit').hidden=Boolean(c);$('badge').hidden=!c;
  if(c){
    $('badge').textContent=labels[c.status];$('badge').className='badge '+c.status;
    if(fill){
      $('title').value=c.title;$('inPoint').value=c.inMs/1000;$('outPoint').value=c.outMs/1000;
      $('inPoint').max=s.durationMs/1000;$('outPoint').max=s.durationMs/1000;
      $('profile').value=c.profile;$('note').value=c.note;
    }
  }
  $('queue').replaceChildren();$('lane').replaceChildren();$('ruler').replaceChildren();
  for(const share of [0,.25,.5,.75,1])$('ruler').append(element('span','',ui.time(Math.round(s.durationMs*share)).split('.')[0]));
  const sorted=plan.clips.slice().sort((a,b)=>a.inMs-b.inMs);
  for(const [i,item] of sorted.entries()){
    const track=element('button','marker '+item.status,String(i+1));
    track.type='button';track.style.left=(item.inMs/s.durationMs*100)+'%';
    track.style.width=((item.outMs-item.inMs)/s.durationMs*100)+'%';
    track.title=item.title+' '+ui.time(item.inMs)+' – '+ui.time(item.outMs);
    track.setAttribute('aria-label',track.title);track.setAttribute('aria-current',item.id===selected);
    track.onclick=()=>{if(filter!=='all'&&filter!==item.status)filter='all';select(item.id,true,true);};
    $('lane').append(track);
    if(filter!=='all'&&filter!==item.status)continue;
    const row=element('li'), button=element('button','item'), wrap=element('span');
    button.type='button';button.setAttribute('aria-current',item.id===selected);
    button.onclick=()=>select(item.id,true,true);
    wrap.append(element('strong','',item.title),element('small','mono',ui.time(item.inMs)+' → '+ui.time(item.outMs)));
    button.append(element('span','clip-index',String(i+1).padStart(2,'0')),wrap,element('span','badge '+item.status,labels[item.status]));
    row.append(button);$('queue').append(row);
  }
  if(!$('queue').childElementCount)$('queue').append(element('li','empty','这个筛选下还没有片段。'));
  for(const b of $('filters').querySelectorAll('button'))b.setAttribute('aria-pressed',b.dataset.filter===filter);
  syncPlayer();
}
function syncPlayer(){
  const ok=available();
  const t=ok?Math.min(plan.source.durationMs,pos()):0;
  $('clock').textContent=ui.time(t);$('seek').value=t;
  for(const id of ['play','screenPlay','seek'])$(id).disabled=!ok;
  for(const id of ['preview','markIn','markOut'])$(id).disabled=!ok||!current();
  const paused=video.paused;
  $('play').textContent=paused?'▶':'Ⅱ';$('screenPlay').textContent=$('play').textContent;
  $('play').setAttribute('aria-label',paused?'播放':'暂停');
  $('screenPlay').setAttribute('aria-label',paused?'播放素材':'暂停素材');
}
function download(name,text,type){
  const url=URL.createObjectURL(new Blob([text],{type}));
  const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),3000);
}
const id=()=> 'take-'+(globalThis.crypto?.randomUUID?.() || Date.now().toString(36)+'-'+Math.random().toString(36).slice(2,10)).replace(/-/g,'').slice(0,24);
function addItem(overrides){
  if(plan.clips.length>=100)throw Error('最多保留 100 条片段。');
  if(plan.source.durationMs<250)throw Error('素材短于 0.25 秒。');
  const t=Math.min(pos(),plan.source.durationMs-250);
  const next={id:id(),inMs:t,outMs:Math.min(t+8000,plan.source.durationMs),title:'新片段',note:'',status:'pending',profile:'source',...overrides};
  plan=ui.validate({...plan,clips:[...plan.clips,next]});
  dirty=true;filter='all';select(next.id,false);return next;
}
function saveClip(nextState){
  const c=current();if(!c||!$('edit').reportValidity())return;
  try{
    const next={...c,title:$('title').value.trim(),inMs:Math.round(Number($('inPoint').value)*1000),outMs:Math.round(Number($('outPoint').value)*1000),profile:$('profile').value,note:$('note').value.trim()};
    const change=['title','inMs','outMs','profile','note'].some(k=>next[k]!==c[k]);
    next.status=nextState||(change?'pending':c.status);
    plan=ui.validate({...plan,clips:plan.clips.map(item=>item.id===c.id?next:item)});
    dirty ||= change || c.status!==next.status;
    render(true);report(nextState?'已标记「'+labels[nextState]+'」。':change&&c.status!=='pending'?'已保存调整，片段退回待审。':'已保存调整。');
  } catch(e){report(e.message,true);}
}
async function fileInfo(file,url){
  const probe=document.createElement('video');probe.preload='metadata';
  let timer;
  try{
    await new Promise((resolve,reject)=>{
      probe.onloadedmetadata=resolve;probe.onerror=()=>reject(Error('浏览器无法读取这个视频。建议使用 H.264 MP4 或 WebM。'));
      timer=setTimeout(()=>reject(Error('读取视频信息超时。')),15000);probe.src=url;
    });
    const durationMs=Math.round(probe.duration*1000);
    if(!Number.isFinite(durationMs)||durationMs<250||durationMs>86400000)throw Error('素材时长须在 0.25 秒至 24 小时之间。');
    const info={name:file.name,bytes:file.size,durationMs};
    if(file.size<=128*1024*1024&&globalThis.crypto?.subtle){
      try{
        const buf=await crypto.subtle.digest('SHA-256',await file.arrayBuffer());
        info.sha256=[...new Uint8Array(buf)].map(x=>x.toString(16).padStart(2,'0')).join('');
      } catch { /* retain metadata-only identity */ }
    }
    return info;
  } finally {clearTimeout(timer);probe.removeAttribute('src');probe.load();}
}
$('open').onclick=()=>$('videoFile').click();
$('videoFile').onchange=async e=>{
  const file=e.target.files[0];e.target.value='';if(!file)return;
  const run=++revision,url=URL.createObjectURL(file);
  let keepUrl=false;
  try{
    report('正在读取素材信息…');
    const info=await fileInfo(file,url);if(run!==revision)return;
    const same=exact(plan.source,info);
    const fallback=(!plan.source.sha256||!info.sha256)&&basic(plan.source,info);
    const attach=same||(fallback&&confirm('只能比对文件名、大小和时长，无法核验内容。确认这是清单对应的素材？'));
    if(fallback&&!attach){report('未绑定，保留当前工作区。');return;}
    if(!attach&&dirty&&!confirm('换一条不同的素材会清空当前候选。继续？')){report('未更换素材。');return;}
    installMedia({url,object:true,info});keepUrl=true;
    if(attach){
      if(info.sha256&&!plan.source.sha256){plan.source.sha256=info.sha256;dirty=true;}
      render(false);
      report(same?'素材内容与当前清单一致。':'已人工关联，交付前请核对原片。');
    }else{
      setPlan({version:1,source:info,clips:[]});report('已打开新素材。可手动添加片段，或从 SRT 生成候选。');
    }
  }catch(err){if(run===revision)report(err.message,true);}
  finally{if(!keepUrl)URL.revokeObjectURL(url);}
};
$('importBtn').onclick=()=>$('importFile').click();
$('importFile').onchange=async e=>{
  const file=e.target.files[0];e.target.value='';if(!file)return;
  const run=++revision;
  try{
    if(file.size>256*1024)throw Error('清单不得超过 256 KB。');
    const next=ui.validate(JSON.parse(await file.text()));if(run!==revision)return;
    if(dirty&&!confirm('导入清单会替换当前未导出的候选。继续？'))return;
    if(!exact(next.source,media?.info)){disconnect();video.removeAttribute('poster');}
    setPlan(next);report(media?'已导入清单，素材哈希一致。':'已导入清单。请打开对应素材后试听；也可先编辑和导出。');
  }catch(err){if(run===revision)report(err.message,true);}
};
$('fromSrt').onclick=()=>$('srtFile').click();
$('srtFile').onchange=async e=>{
  const file=e.target.files[0];e.target.value='';if(!file)return;
  const target=plan.source, run=revision;
  try{
    if(file.size>2*1024*1024)throw Error('SRT 不得超过 2 MB。');
    const cues=ui.parseSrt(await file.text());if(run!==revision||target!==plan.source)return;
    const list=ui.suggest(cues,plan.source.durationMs,plan.clips).slice(0,100-plan.clips.length);
    if(!list.length)throw Error('没有可新增的时间段；请确认 SRT 与当前素材对应。');
    const added=list.map(item=>({...item,id:id(),status:'pending',profile:'source'}));
    plan=ui.validate({...plan,clips:[...plan.clips,...added]});
    dirty=true;filter='all';select(added[0].id,false);report('从 SRT 增加 '+list.length+' 条待审候选。时间段来自字幕，不代表 AI 已判断内容质量。');
  }catch(err){if(run===revision)report(err.message,true);}
};
$('filters').onclick=e=>{const b=e.target.closest('[data-filter]');if(!b)return;filter=b.dataset.filter;render(false);};
$('add').onclick=()=>{try{addItem();$('title').focus();report('添加了一条待审候选。');}catch(err){report(err.message,true);}};
$('edit').onsubmit=e=>{e.preventDefault();saveClip();};
$('approve').onclick=()=>saveClip('approved');$('hold').onclick=()=>saveClip('held');
$('remove').onclick=()=>{
  const c=current();if(!c||!confirm('删除「'+c.title+'」？只从清单移除，不改原片。'))return;
  plan.clips=plan.clips.filter(x=>x.id!==c.id);dirty=true;selected=plan.clips[0]?.id;render(true);report('片段已从清单删除。');
};
$('markIn').onclick=()=>{$('inPoint').value=pos()/1000;report('已填入当前入点。保存后生效。');};
$('markOut').onclick=()=>{$('outPoint').value=pos()/1000;report('已填入当前出点。保存后生效。');};
$('seek').oninput=()=>{if(available()){clipStop=null;video.currentTime=$('seek').value/1000;syncPlayer();}};
async function toggle(){
  if(!available())return;
  clipStop=null;
  try{if(video.paused)await video.play();else video.pause();}catch{report('播放失败，请检查本地素材格式。',true);}
}
$('play').onclick=$('screenPlay').onclick=toggle;
$('preview').onclick=async ()=>{
  const c=current();if(!c||!available())return;
  try{video.currentTime=c.inMs/1000;clipStop=c.outMs;await video.play();}
  catch{clipStop=null;report('无法播放片段。',true);}
};
for(const event of ['loadedmetadata','playing','pause','ended','seeked','timeupdate'])video.addEventListener(event,()=>{
  if(!plan)return;
  if(clipStop!==null&&pos()>=clipStop){video.pause();clipStop=null;}
  syncPlayer();
});
video.addEventListener('error',()=>{if(media){syncPlayer();report('素材没有加载成功，请重选本地文件。',true);}});
$('save').onclick=()=>{download('cutrelay-plan.json',JSON.stringify(ui.validate(plan),null,2)+'\n','application/json');dirty=false;report('已生成剪辑清单下载。源文件未修改。');};
$('writeHandoff').onclick=()=>{download('cutrelay-handoff.md',ui.handoff(plan),'text/markdown;charset=utf-8');report('已生成发布交接单下载，只含通过的片段。');};
$('demo').onclick=()=>{if(!dirty||confirm('重新打开合成演示会离开当前清单。继续？'))demo();};
demo();
})();
