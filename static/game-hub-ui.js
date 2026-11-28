"use strict";
const $=id=>document.getElementById(id),icons=["🦞","🦀","🦐","🐚","🐟","🐙"],names=["Рак","Краб","Креветка","Ракушка","Рыба","Осьминог"];
let mode="puzzle",puzzle,selected=-1,timer=null,pending=null,deck=[],open=[],solved=new Set(),attempts=0,score=0,target=0,end=0;
for(let n=1;n<=20;n++)$("level").add(new Option(n,n));
function stop(){clearInterval(timer);clearTimeout(pending);timer=pending=null;}
function tile(i,label,caption,fn,pressed=false){const b=document.createElement("button");b.type="button";b.textContent=label;b.setAttribute("aria-label",caption);b.setAttribute("aria-pressed",String(pressed));b.onclick=fn;$("board").append(b);}
function renderPuzzle(focus=-1){
 const s=puzzle.snapshot();$("board").replaceChildren();
 s.board.forEach((v,i)=>tile(i,icons[v],names[v]+", ряд "+(Math.floor(i/8)+1)+", столбец "+(i%8+1),()=>{
  if(s.finished)return;
  if(selected<0){selected=i;renderPuzzle(i);return;}
  const a=selected;selected=-1;puzzle.move(a,i);renderPuzzle(i);
 },selected===i));
 $("status").textContent="Очки "+s.score+" / "+s.target+" · Ходы "+s.moves+(s.finished?(s.won?" · Уровень пройден":" · Попробуйте ещё"):"");
 if(focus>=0)$("board").children[focus]?.focus();
}
function shuffle(a){for(let i=a.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[a[i],a[j]]=[a[j],a[i]];}return a;}
function renderMemory(focus=-1){
 $("board").replaceChildren();
 deck.forEach((v,i)=>{const visible=open.includes(i)||solved.has(i);tile(i,visible?icons[v]:"?",visible?names[v]:"Закрытая карта "+(i+1),()=>{
  if(open.length>=2||open.includes(i)||solved.has(i))return;
  open.push(i);
  if(open.length===2){attempts++;if(deck[open[0]]===deck[open[1]]){open.forEach(x=>solved.add(x));open=[];}else pending=setTimeout(()=>{open=[];renderMemory(i);},700);}
  renderMemory(i);
 },visible);});
 $("status").textContent="Пары "+solved.size/2+" / 6 · Попытки "+attempts+(solved.size===12?" · Победа!":"");
 if(focus>=0)$("board").children[focus]?.focus();
}
function renderCatch(){
 const left=Math.max(0,Math.ceil((end-performance.now())/1000));
 $("board").replaceChildren();
 for(let i=0;i<9;i++)tile(i,left&&i===target?"🦞":"🌊",left&&i===target?"Рак":"Вода",()=>{
  if(performance.now()>=end||i!==target)return;score++;target=(target+1+Math.floor(Math.random()*8))%9;renderCatch();$("board").children[i]?.focus();
 });
 $("status").textContent="Улов "+score+" · "+left+" сек."+(left?"":" · Раунд завершён");
 if(!left){clearInterval(timer);timer=null;}
}
function start(){
 stop();selected=-1;$("board").className=mode;$("level").disabled=mode!=="puzzle";$("hint").disabled=mode!=="puzzle";
 if(mode==="puzzle"){puzzle=RakovarPuzzle.game(crypto.getRandomValues(new Uint32Array(1))[0],Number($("level").value));renderPuzzle();}
 if(mode==="memory"){deck=shuffle([...Array(6).keys(),...Array(6).keys()]);open=[];solved=new Set();attempts=0;renderMemory();}
 if(mode==="catch"){score=0;target=Math.floor(Math.random()*9);end=performance.now()+30000;renderCatch();timer=setInterval(()=>{if(performance.now()>=end)renderCatch();else $("status").textContent="Улов "+score+" · "+Math.ceil((end-performance.now())/1000)+" сек.";},200);}
}
document.querySelectorAll("[data-mode]").forEach(b=>b.onclick=()=>{mode=b.dataset.mode;start();});
$("start").onclick=start;$("level").onchange=start;$("hint").onclick=()=>{const h=puzzle.hint();if(h&&!puzzle.snapshot().finished){selected=h[0];renderPuzzle(h[1]);$("status").textContent+=" · Подсказка: выбрана первая клетка, фокус на второй";}};
start();
