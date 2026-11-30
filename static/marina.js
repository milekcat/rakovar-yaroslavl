(() => {
  const id=x=>document.getElementById(x), game=document.body.dataset.game;
  const cfg=JSON.parse(id('rules').textContent), csrf=document.querySelector('meta[name=csrf-token]').content;
  const visual=id('gameVisual');
  const start=id('start'),board=id('board'),before=id('before'),after=id('after'),url='/api/marina/'+game;
  const icons={lobster:'🦞',crab:'🦀',shrimp:'🦐',shell:'🐚',fish:'🐟',octopus:'🐙',pearl:'◉',mussel:'🦪',lemon:'🍋',herbs:'🌿',anchor:'⚓',wave:'🌊','#':'◆'};
  const names={lobster:'Рак',crab:'Краб',shrimp:'Креветка',shell:'Ракушка',fish:'Рыба',octopus:'Осьминог',pearl:'Жемчужина',mussel:'Мидия',lemon:'Лимон',herbs:'Зелень',anchor:'Якорь',wave:'Волна','#':'Камень'};
  let packet={revision:-1,state:null}, offset=0, busy=false, selected=null, choice=0, aim={x:50,y:50}, touching=null;
  let scene=null;
  function showScene(state,phase){
    const need=!!window.RakovarMarinaScene&&['river','aquarium'].includes(game)&&phase!=='paused';
    visual.hidden=!need;
    if(need&&!scene)scene=window.RakovarMarinaScene.mount(visual,game,{targets:riverTargets,aim:()=>aim,cast});
    if(need)scene.set(state);
  }
  const message=t=>id('gameMessage').textContent=t;
  function control(parent,text,action,options={}){
    const b=document.createElement('button');b.type='button';b.textContent=text;b.onclick=action;
    if(options.id)b.id=options.id;
    if(options.pressed!==undefined)b.setAttribute('aria-pressed',String(options.pressed));
    if(options.label)b.setAttribute('aria-label',options.label);
    if(options.disabled)b.disabled=true;
    if(options.class)b.className=options.class;
    parent.append(b);return b;
  }
  function grid(cols){
    const node=document.createElement('div');node.className='tile-grid';node.style.setProperty('--columns',cols);board.append(node);return node;
  }
  function set(data){
    packet=data;offset=data.server_ms-Date.now();render();
  }
  async function get(){const r=await fetch(url,{cache:'no-store'});if(!r.ok)throw Error();set(await r.json());}
  async function send(command,extra={}){
    if(busy)return;
    busy=true;const oldFocus=document.activeElement?.id;
    try{
      const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},
        body:JSON.stringify({command,revision:packet.revision,session_id:packet.session_id,...extra})});
      if(r.status===409){await get();message('Загружена последняя версия партии.');return;}
      const data=await r.json();
      if(!r.ok){message(data.error||'Действие недоступно.');return;}
      selected=null;message('');set(data);
      if(oldFocus)id(oldFocus)?.focus({preventScroll:true});
    }catch{message('Связь прервалась. Обновите партию, чтобы увидеть сохранённый ход.');}
    finally{busy=false;}
  }
  const act=(type,extra={})=>send('action',{action:{type,...extra}});
  function puzzle(s){
    const memory=game==='memory',size=memory?s.size:64,w=memory?Math.min(6,s.pairs):8;
    const g=grid(w);
    id('hint').textContent=memory?'Откройте две одинаковые карточки.':'Цель: '+s.goal_score+' очков'+(s.goal_face?' · '+s.goal_count+' × '+names[s.goal_face]:'')+(s.goal_blocks?' · убрать '+s.goal_blocks+' камней':'')+(s.min_swaps>1?' · сочетания '+Math.min(s.swaps_done,s.min_swaps)+'/'+s.min_swaps:'')+'. Выберите две соседние фигуры.';
    for(let i=0;i<size;i++){
      const value=memory?s.visible[i]:s.board[i],v=value?.replace('star:',''),locked=memory?s.matched.includes(i):v==='#';
      const b=control(g,icons[v]||'?',()=>selectTile(i),{id:'tile'+i,label:(names[v]||'Закрыто')+', клетка '+(i+1),pressed:selected===i,disabled:locked||packet.phase!=='active'});
      b.dataset.piece=value||'?';b.dataset.cell=i;
      if(packet.hint?.includes(i))b.classList.add('hinted-cell');
    }
    g.onkeydown=e=>{
      if(!e.target.dataset.cell)return;
      const offset={ArrowRight:1,ArrowLeft:-1,ArrowDown:w,ArrowUp:-w}[e.key];if(!offset)return;
      let i=Number(e.target.dataset.cell);e.preventDefault();
      do{if((offset===1&&i%w===w-1)||(offset===-1&&i%w===0))return;i+=offset;}while(i>=0&&i<size&&id('tile'+i)?.disabled);
      id('tile'+i)?.focus();
    };
    if(!memory){
      control(after,'Подсказка · '+packet.hints_left,()=>send('hint'),{id:'puzzleHint',disabled:!packet.hints_left||packet.phase!=='active'});
      if(selected!==null&&s.board[selected]?.startsWith('star:'))control(after,'Применить усилитель',()=>act('activate',{index:selected}),{id:'activate'});
      g.onpointerdown=e=>{const t=e.target.closest('[data-cell]');touching=t&&!t.disabled?Number(t.dataset.cell):null;};
      g.onpointercancel=()=>{touching=null;};
      g.onpointerup=e=>{
        const t=document.elementFromPoint(e.clientX,e.clientY)?.closest('[data-cell]'),from=touching;touching=null;
        if(from!==null&&t&&!t.disabled&&from!==Number(t.dataset.cell))act('swap',{a:from,b:Number(t.dataset.cell)});
      };
    }
    function selectTile(i){
      if(busy)return;
      if(memory)return act('flip',{index:i});
      if(selected===null||selected===i){selected=selected===i?null:i;render();id('tile'+i)?.focus({preventScroll:true});}
      else {const previous=selected;selected=null;render();act('swap',{a:previous,b:i});}
    }
  }
  function restaurant(s){
    const order=cfg.orders[s.done];
    id('objective').textContent=order?'Заказ '+(s.done+1)+' из '+cfg.orders.length:'Все заказы поданы';
    id('hint').textContent=order?'Соберите '+order.map(([c,t])=>cfg.items[c][t]).join(' + ')+'. Выберите продукт, затем вторую ячейку.':'Кампания завершена.';
    cfg.items.forEach((chain,i)=>control(before,'+ '+chain[0],()=>act('produce',{chain:i}),{id:'supply'+i,disabled:!order}));
    const g=grid(7);
    g.classList.add('restaurant-grid');
    s.board.forEach((item,i)=>{
      const text=item?cfg.items[item[0]][item[1]]:'';
      control(g,text,()=>{
        if(selected===null||selected===i){selected=selected===i?null:i;render();id('cell'+i)?.focus();}
        else act('move',{from:selected,to:i});
      },{id:'cell'+i,label:'Ячейка '+(i+1)+(text?', '+text:', свободна'),pressed:selected===i,disabled:!order,class:!text?'empty':''});
    });
    g.onpointerdown=e=>{const n=e.target.closest('button');touching=n?.id?.startsWith('cell')?Number(n.id.slice(4)):null;};
    g.onpointercancel=()=>{touching=null;};
    g.onpointerup=e=>{
      const n=document.elementFromPoint(e.clientX,e.clientY)?.closest('button');
      const t=n?.id?.startsWith('cell')?Number(n.id.slice(4)):null,from=touching;touching=null;
      if(t!==null&&from!==null&&from!==t&&s.board[from])act('move',{from,to:t});
    };
    control(after,'Подать заказ',()=>act('serve'),{id:'serve',disabled:!order});
    control(after,'Полка'+(s.shelf?' · '+cfg.items[s.shelf[0]][s.shelf[1]]:''),()=>act('shelf',{from:selected}),{id:'shelf',disabled:selected===null||!order});
    control(after,'Убрать',()=>act('recycle',{from:selected}),{id:'recycle',disabled:selected===null||!order});
    control(after,'Отменить ход',()=>act('undo'),{id:'undo',disabled:!s.undo||!order});
  }
  function aquarium(s){
    const list=cfg.species.concat(cfg.decor);
    id('objective').textContent='Обитатели и декор';
    id('hint').textContent=s.layout.length+' из 12 предметов. Заказы ресторана открывают новые виды. Выберите предмет и свободное место.';
    const label=document.createElement('label'),select=document.createElement('select');
    select.id='fishSelect';label.textContent='Предмет ';label.append(select);before.append(label);
    list.forEach((text,i)=>{const opt=new Option(text,i);opt.disabled=(i<cfg.species.length?i:i-cfg.species.length)>=3+packet.unlock;select.add(opt);});
    select.value=choice;select.onchange=()=>{choice=Number(select.value);render();id('fishSelect')?.focus();};
    const g=grid(6);
    for(let i=0;i<24;i++){
      const entry=s.layout.find(x=>x.place===i);
      const b=control(g,'',()=>{if(entry&&entry.item!==choice){choice=entry.item;render();id('spot'+i)?.focus();}else act('place',{place:i,item:choice});},{id:'spot'+i,label:'Место '+(i+1)+', '+(entry?list[entry.item]:'свободно'),class:'aqua-tile'});
      if(entry){const span=document.createElement('span');span.textContent=(entry.item<cfg.species.length?'🐠 ':'')+list[entry.item];span.style.transform='rotate('+entry.rotation+'deg)';b.append(span);}
    }
    const found=s.layout.some(x=>x.item===choice);
    control(after,'Повернуть',()=>act('rotate',{item:choice}),{id:'rotate',disabled:!found});
    control(after,'Убрать',()=>act('remove',{item:choice}),{id:'remove',disabled:!found});
    control(after,'Отменить ход',()=>act('undo'),{id:'undo',disabled:!s.undo});
  }
  function chef(s){
    const recipe=cfg.menu[s.done];id('objective').textContent=recipe?recipe[0]:'Смена завершена';
    if(!recipe)return;
    id('hint').textContent='Блюдо '+(s.done+1)+' из '+cfg.menu.length+' · '+recipe[1].map(i=>cfg.stations[i]).join(' → ')+'. Сейчас: '+cfg.stations[recipe[1][s.step]];
    ['relaxed','timed'].forEach((mode,i)=>control(before,['В своём темпе','На время'][i],()=>act('mode',{mode}),{id:'chefmode'+i,pressed:s.mode===mode,disabled:!!s.step}));
    cfg.stations.forEach((text,i)=>control(after,text,()=>act('station',{station:i}),{id:'station'+i}));
  }
  function riverTargets(){
    if(packet.phase!=='active'||!packet.state)return [];
    const s=packet.state, t=Math.floor(Math.max(0,Date.now()+offset-s.started)/100);
    const wave=(t*(1+s.map)+s.seed%160)%160;
    const fish={x:10+Math.min(wave,160-wave),y:18+(s.seed%61+Math.floor(t/32)*19)%59,gold:false,direction:wave<80?1:-1};
    const bonus=(t*(2+s.map)+(s.seed%149)*3)%172;
    const extra={x:7+Math.min(bonus,172-bonus),y:24+(s.seed%53+Math.floor(t/40)*13+31)%54,gold:true,direction:bonus<86?1:-1};
    return t%64>=17&&t%64<=40?[fish,extra]:[fish];
  }
  function cast(x,y){
    if(busy||packet.phase!=='active')return;
    aim={x:clip(x),y:clip(y)};scene?.cast(aim.x,aim.y);act('cast',aim);
  }
  function moveAim(e){
    const delta={ArrowLeft:[-5,0],ArrowRight:[5,0],ArrowUp:[0,-5],ArrowDown:[0,5]}[e.key];
    if(delta){e.preventDefault();aim={x:clip(aim.x+delta[0]),y:clip(aim.y+delta[1])};tick();}
    else if(e.currentTarget===visual&&(e.key==='Enter'||e.key===' ')){e.preventDefault();cast(aim.x,aim.y);}
  }
  function river(s){
    id('objective').textContent=cfg.maps[s.map];
    id('hint').textContent='Улов '+s.hits+' · Золотые '+(s.gold||0)+' · Лучшая серия '+(s.best_chain||0);
    if(packet.phase!=='active')return;
    if(scene){
      visual.tabIndex=0;visual.setAttribute('aria-label','Река. Прицел — стрелки, заброс — Enter.');
      visual.onkeydown=moveAim;
      control(after,'Забросить в прицел',()=>cast(aim.x,aim.y),{id:'castNet'});
      if(s.message)message(s.message);
      return;
    }
    const field=control(board,'',()=>{},{id:'riverField',class:'river-scene',label:'Река. Прицел — стрелки, заброс — Enter.'});
    for(const [key,text] of [['fish','🐟'],['aim','⊕']]){
      const n=document.createElement('span');n.textContent=text;n.id=key;n.className='river-mark';n.setAttribute('aria-hidden','true');field.append(n);
    }
    field.onclick=e=>{
      if(e.detail){const r=field.getBoundingClientRect();aim={x:clip((e.clientX-r.left)*100/r.width),y:clip((e.clientY-r.top)*100/r.height)};}
      cast(aim.x,aim.y);
    };
    field.onkeydown=moveAim;
    if(s.message)message(s.message);
  }
  const clip=n=>Math.min(100,Math.max(0,Math.round(n)));
  function tick(){
    if(packet.phase!=='active'||!packet.state)return;
    const s=packet.state,now=Date.now()+offset;
    const end=s.expires_ms||s.deadline||(game==='river'?s.started+s.duration:0);
    id('time').textContent=end?Math.max(0,Math.ceil((end-now)/1000))+' сек.':'';
    if(game==='river'&&id('fish')){
      const t=Math.floor(Math.max(0,now-s.started)/100),wave=(t*(1+s.map)+s.seed%160)%160;
      id('fish').style.left=10+Math.min(wave,160-wave)+'%';
      id('fish').style.top=18+(s.seed%61+Math.floor(t/32)*19)%59+'%';
      id('aim').style.left=aim.x+'%';id('aim').style.top=aim.y+'%';
    }
    if(end&&now>=end&&!busy){
      if(game==='river'||game==='chef')act('finish');else get().catch(()=>{});
    }
    if(game==='memory'&&s.reveal_until&&s.reveal_until<=now&&!busy&&seenReveal!==s.reveal_until){
      seenReveal=s.reveal_until;get().catch(()=>{});
    }
  }
  let seenReveal=0;
  function render(){
    const s=packet.state,phase=packet.phase;
    start.querySelector('button').disabled=game==='aquarium'&&!!s;
    if(!s)return;
    if(packet.level&&document.activeElement!==id('level'))id('level').value=packet.level;
    id('voyage').hidden=false;id('objective').textContent=game==='match-4'?cfg.islands[packet.level-1]:'Уровень '+packet.level;
    showScene(s,phase);
    id('score').textContent='Очки '+s.score;
    id('moves').textContent=s.moves_left===undefined?'':'Ходы '+s.moves_left;
    id('time').textContent='';id('hint').textContent='';
    const pause=id('pause');pause.hidden=!['active','paused'].includes(phase);pause.textContent=phase==='paused'?'Продолжить':'Пауза';
    for(const pane of [before,board,after])pane.replaceChildren();
    if(phase==='paused'){message('Партия на паузе. Прогресс сохранён.');return;}
    if(phase==='won')message('Готово! '+s.score+' очков · '+s.stars+' ★');
    if(phase==='lost')message('Попытка завершена. Можно начать снова.');
    ({'match-4':puzzle,memory:puzzle,merge:restaurant,aquarium,chef,river})[game](s);
    if(phase==='won'&&['match-4','memory','river'].includes(game)&&packet.level<id('level').options.length)
      control(after,'Следующий уровень',()=>send('start',{level:packet.level+1,timed:packet.timed}),{id:'nextIsland',class:'primary'});
    tick();
  }
  start.onsubmit=e=>{
    e.preventDefault();
    if(['active','paused'].includes(packet.phase)&&!confirm('Завершить текущую партию и начать заново?'))return;
    send('start',{level:Number(id('level').value),timed:id('timed')?.value==='1',replace_id:packet.session_id});
  };
  id('pause').onclick=()=>send(packet.phase==='paused'?'resume':'pause');
  get().catch(()=>message('Не удалось загрузить партию. Обновите страницу.'));
  setInterval(tick,160);
})();
