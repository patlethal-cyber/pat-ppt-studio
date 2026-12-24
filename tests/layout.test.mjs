import {test} from 'node:test';
import assert from 'node:assert/strict';
import {arrange, placeScene, port} from '../skills/pat-ppt-studio/scripts/layout.mjs';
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

const scene = {
  canvas: {width:200,height:100}, box: {left:20,top:5,width:600,height:200},
  items: [
    {name:'source',position:{left:0,top:10,width:40,height:80}},
    {name:'platform',position:{left:120,top:0,width:80,height:100}},
    {name:'plug',position:{left:140,top:40,width:20,height:30}},
  ],
};
test('free scene preserves nesting, aspect ratio and asymmetric margins without assuming order',()=>{
  const original=JSON.stringify(scene);
  const result=placeScene(scene);
  assert.equal(result.scale,2);
  assert.deepEqual(result.items[2].position,{left:400,top:85,width:40,height:60});
  assert.equal(result.links.length,0);
  assert.equal(JSON.stringify(scene),original);
});
test('two opposed exchanges can share a pair of nodes and keep separate ports',()=>{
  const r=placeScene({...scene,links:[
    {from:'source',to:'platform',fromSide:'right',toSide:'left',fromOffset:.25,toOffset:.3},
    {from:'platform',to:'source',fromSide:'left',toSide:'right',fromOffset:.75,toOffset:.75,
     via:[{x:100,y:75},{x:100,y:70}]},
  ]});
  assert.deepEqual(r.links[0].points,[{x:200,y:65},{x:360,y:65}]);
  assert.deepEqual(r.links[1].points,[{x:360,y:155},{x:320,y:155},{x:320,y:145},{x:200,y:145}]);
  assert.deepEqual(port(r.items[1].position,'top',0),{x:360,y:5});
  assert.deepEqual(port(r.items[1].position,'bottom',1),{x:520,y:205});
});
test('bad free placements and invisible relationships fail early',()=>{
  const link={from:'plug',to:'source',fromSide:'left',toSide:'right'};
  for(const delta of [{from:'absent'},{toSide:'diagonal'},{fromOffset:2},{via:[{x:0,y:101}]}]){
    assert.throws(()=>placeScene({...scene,links:[{...link,...delta}]}));
  }
  assert.throws(()=>placeScene({...scene,items:[scene.items[0],scene.items[0]]}));
  assert.throws(()=>placeScene({...scene,canvas:{width:120,height:100}}));
  assert.throws(()=>placeScene({...scene,box:{...scene.box,width:0}}));
});
