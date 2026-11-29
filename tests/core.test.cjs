const test=require('node:test'),assert=require('node:assert/strict');
const core=require('../core.js'),demo=require('../examples/demo-plan.json');
test('validates verified sample; approved-only handoff',()=>{
  assert.deepEqual(core.validate(demo),demo);
  const handoff=core.handoff(demo);
  assert.match(handoff,/opening-hook/);assert.doesNotMatch(handoff,/context-check|handoff-example/);
});
test('rejects non-typed IDs, duplicate IDs, impossible range and bad hash',()=>{
  const clip=demo.clips[0];
  for(const bad of [{...clip,id:undefined},{...clip,id:'../secret'},{...clip,outMs:99999}]){
    assert.throws(()=>core.validate({...demo,clips:[bad]}));
  }
  assert.throws(()=>core.validate({...demo,clips:[clip,clip]}));
  assert.throws(()=>core.validate({...demo,source:{...demo.source,sha256:'partial'}}));
});
test('reads SRT, clips at source length, and skips duplicate ranges',()=>{
  const cues=core.parseSrt('1\r\n00:00:01,000 --> 00:00:03,000\r\nLine 1\r\n\r\n2\r\n00:00:03,500 --> 00:00:05,000\r\nLine 2\r\n\r\n3\r\n00:00:06,000 --> 00:00:05,000\r\nBackwards');
  assert.equal(cues.length,2);
  assert.deepEqual(core.suggest(cues,4000).map(c=>[c.inMs,c.outMs]),[[1000,4000]]);
  assert.equal(core.suggest(cues,4000,[{inMs:1000,outMs:4000}]).length,0);
});
test('displays unambiguous timestamps beyond one hour',()=>{
  assert.equal(core.time(3601000),'01:00:01.000');
});
