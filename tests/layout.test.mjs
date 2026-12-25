import {test} from 'node:test';
import assert from 'node:assert/strict';
import {arrange, placeScene, port, estimateTextBox, checkScene} from '../skills/pat-ppt-studio/scripts/layout.mjs';

const box={left:10,top:20,width:412,height:210};
test('lanes do not cross',()=>{
  const p=arrange({mode:'lanes',rows:[['a','b'],['c','d']],box,gap:12,rowGap:10,weights:[1,3]});
  assert.deepEqual(p.items.at(-1).position,{left:122,top:130,width:300,height:100});
  assert.deepEqual(p.links.map(e=>[e.from,e.to]),[['a','b'],['c','d']]);
});
test('stack, matrix and flow',()=>{
  assert.equal(arrange({mode:'matrix',rows:[['a','b']],box}).links.length,0);
  assert.equal(arrange({mode:'stack',rows:[['a'],['b']],box}).links[0].fromSide,'bottom');
  assert.equal(arrange({rows:[['a','b','c']],box}).links[1].to,'c');
});
test('bad inputs are rejected',()=>{
  assert.throws(()=>arrange({rows:[['a','a']],box}));
  assert.throws(()=>arrange({rows:[['a','b']],box,gap:500}));
});
test('free scene preserves nesting, aspect ratio and asymmetric margins without assuming order',()=>{
  const s=placeScene({
    canvas:{width:800,height:400},
    box:{left:0,top:10,width:400,height:300},
    items:[
      {name:'host',position:{left:0,top:0,width:400,height:400}},
      {name:'plug',position:{left:120,top:100,width:160,height:100}},
    ],
  });
  assert.equal(s.scale,0.5);
  assert.deepEqual(s.items[1].position,{left:60,top:110,width:80,height:50});
  assert.equal(s.links.length,0);
});
test('two opposed exchanges can share a pair of nodes and keep separate ports',()=>{
  const s=placeScene({
    canvas:{width:400,height:200},
    box:{left:0,top:0,width:400,height:200},
    items:[
      {name:'a',position:{left:0,top:50,width:100,height:100}},
      {name:'b',position:{left:300,top:50,width:100,height:100}},
    ],
    links:[
      {from:'a',to:'b',fromSide:'right',toSide:'left',fromOffset:.25,toOffset:.25,via:[{x:200,y:60}]},
      {from:'b',to:'a',fromSide:'left',toSide:'right',fromOffset:.75,toOffset:.75},
    ],
  });
  assert.deepEqual(s.links[0].points,[{x:100,y:75},{x:200,y:60},{x:300,y:75}]);
  assert.deepEqual(s.links[1].points,[{x:300,y:125},{x:100,y:125}]);
  assert.deepEqual(port({left:10,top:20,width:100,height:40},'top',.25),{x:35,y:20});
});
test('bad free placements and invisible relationships fail early',()=>{
  assert.throws(()=>placeScene({canvas:{width:100,height:100},box,items:[{name:'x',position:{left:90,top:0,width:20,height:10}}]}));
  assert.throws(()=>placeScene({canvas:{width:100,height:100},box,items:[{name:'x',position:{left:0,top:0,width:10,height:10}}],links:[{from:'x',to:'missing',fromSide:'right',toSide:'left'}]}));
});
test('estimateTextBox detects CJK orphan punctuation and orphan tail',()=>{
  const a=estimateTextBox({text:'一二三四五六，七八九十',fontSizePt:14,maxWidthPt:104,paddingX:8});
  assert.ok(a.warnings.some(w=>w.issue==='orphan_punctuation'));
  const b=estimateTextBox({text:'每隔五分钟推送一次钟。',fontSizePt:14,maxWidthPt:148,paddingX:8});
  assert.ok(b.warnings.some(w=>w.issue==='orphan_tail'));
});
test('checkScene allows declared nesting and catches sibling overlaps and overflow',()=>{
  const canvas={width:960,height:540};
  const ok=checkScene({canvas,items:[
    {name:'host',position:{left:20,top:20,width:400,height:300}},
    {name:'plug',parent:'host',position:{left:40,top:60,width:160,height:80}},
    {name:'peer',position:{left:460,top:20,width:300,height:300}},
  ]});
  assert.equal(ok.ok,true);
  const bad=checkScene({canvas,items:[
    {name:'host',position:{left:20,top:20,width:400,height:300}},
    {name:'plug',parent:'host',position:{left:350,top:60,width:160,height:80}},
    {name:'peer',position:{left:380,top:20,width:600,height:300}},
  ]});
  assert.equal(bad.ok,false);
  const kinds=new Set(bad.issues.map(i=>i.issue));
  assert.deepEqual(kinds,new Set(['parent_overflow','overlap','out_of_bounds']));
});
