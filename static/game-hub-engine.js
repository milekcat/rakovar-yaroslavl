/* Original implementation; no imported assets or dependencies. */
(function(root){
"use strict";
const N=8, COLORS=6;
function rng(seed){let s=seed>>>0;return ()=>{s=(Math.imul(s,1664525)+1013904223)>>>0;return s/COLORS/4294967296*COLORS;};}
function matches(b){
 const found=new Set();
 for(let r=0;r<N;r++)for(let c=0;c<N;c++){
  const i=r*N+c,v=b[i];
  if(c===0||b[i-1]!==v){let k=c+1;while(k<N&&b[r*N+k]===v)k++;if(k-c>=4)for(let j=c;j<k;j++)found.add(r*N+j);}
  if(r===0||b[i-N]!==v){let k=r+1;while(k<N&&b[k*N+c]===v)k++;if(k-r>=4)for(let j=r;j<k;j++)found.add(j*N+c);}
 }
 return found;
}
function adjacent(a,b){return Number.isInteger(a)&&Number.isInteger(b)&&a>=0&&b>=0&&a<N*N&&b<N*N&&Math.abs(Math.floor(a/N)-Math.floor(b/N))+Math.abs(a%N-b%N)===1;}
function swap(b,a,c){[b[a],b[c]]=[b[c],b[a]];}
function hint(b){
 for(let i=0;i<N*N;i++)for(const j of [i+1,i+N]){
  if(!adjacent(i,j))continue;
  const copy=b.slice();swap(copy,i,j);
  if(matches(copy).size)return [i,j];
 }
 return null;
}
function createBoard(random){
 for(let attempt=0;attempt<1000;attempt++){
  const b=[];
  for(let i=0;i<N*N;i++){
   const available=Array.from({length:COLORS},(_,v)=>v).filter(v=>!(i%N>=3&&b[i-1]===v&&b[i-2]===v&&b[i-3]===v)&&!(i>=3*N&&b[i-N]===v&&b[i-2*N]===v&&b[i-3*N]===v));
   b.push(available[Math.floor(random()*available.length)]);
  }
  if(hint(b))return b;
 }
 throw new Error("board_generation_failed");
}
function level(n){if(!Number.isInteger(n)||n<1||n>20)throw new RangeError("level");return {number:n,moves:30-Math.floor((n-1)/4),target:400+100*(n-1)};}
function game(seed,n){
 const random=rng(seed),config=level(n);
 let board=createBoard(random),moves=config.moves,score=0;
 function snapshot(){return {board:board.slice(),moves,score,target:config.target,won:score>=config.target,finished:moves===0||score>=config.target};}
 function move(a,b){
  if(snapshot().finished||!adjacent(a,b))return {accepted:false,...snapshot()};
  swap(board,a,b);let found=matches(board);
  if(!found.size){swap(board,a,b);return {accepted:false,...snapshot()};}
  moves--;let chain=0;
  while(found.size&&chain<128){
   chain++;score+=found.size*10*chain;
   for(let c=0;c<N;c++){
    let w=N-1;
    for(let r=N-1;r>=0;r--)if(!found.has(r*N+c))board[w--*N+c]=board[r*N+c];
    while(w>=0)board[w--*N+c]=Math.floor(random()*COLORS);
   }
   found=matches(board);
  }
  if(found.size||!hint(board))board=createBoard(random);
  return {accepted:true,chain,...snapshot()};
 }
 return {snapshot,move,hint:()=>hint(board)};
}
const api={game,level,matches,adjacent};
if(typeof module!=="undefined"&&module.exports)module.exports=api;else root.RakovarPuzzle=api;
})(typeof globalThis!=="undefined"?globalThis:this);
