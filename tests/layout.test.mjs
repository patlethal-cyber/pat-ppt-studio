import {test} from 'node:test';
import assert from 'node:assert/strict';
import {arrange} from '../skills/pat-ppt-studio/scripts/layout.mjs';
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
