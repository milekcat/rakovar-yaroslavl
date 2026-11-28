const assert=require("node:assert/strict");
const {game,matches,adjacent}=require("../static/game-hub-engine.js");
for(let level=1;level<=20;level++){
 for(let seed=0;seed<30;seed++){
  const a=game(seed,level),b=game(seed,level);
  assert.deepEqual(a.snapshot(),b.snapshot());
  assert.equal(matches(a.snapshot().board).size,0);
  assert.equal(a.move(7,8).accepted,false);
  for(let turn=0;turn<30&&!a.snapshot().finished;turn++){
   const h=a.hint();assert.ok(h);assert.ok(adjacent(...h));
   const before=a.snapshot();const result=a.move(...h);
   assert.ok(result.accepted);assert.equal(result.moves,before.moves-1);
   assert.ok(result.score>before.score);assert.equal(matches(result.board).size,0);
   assert.deepEqual(result,b.move(...h));
  }
 }
}
console.log("600 seeded level scenarios passed");
