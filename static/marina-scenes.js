/* The scene layer uses the locally vendored Phaser MIT runtime. Rules remain on the server. */
(() => {
  const Phaser=window.Phaser;
  if(!Phaser)return;
  const W=640,H=355,forest=0x082b2b,night=0x0e2933,sea=0x153f46,mint=0x8fdbcb,gold=0xf5b85e;
  const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
  const clamp=n=>Math.min(100,Math.max(0,n));
  const colors=[0xe8a450,0x80d4bc,0x58a5d2,0xe28c80,0xd1b986,0xa8a3d8];

  function fish(g,x,y,c,size,contract=1){
    g.fillStyle(0x001e2a,.28);g.fillEllipse(x,y+size*.34,size*2.4,size*.93);
    g.fillStyle(c,.95);g.beginPath();g.moveTo(x-size*.64*contract,y);
    g.lineTo(x-size*1.23*contract,y-size*.57);g.lineTo(x-size*1.23*contract,y+size*.57);g.closePath();g.fillPath();
    g.fillEllipse(x,y,size*1.5,size*.98);
    g.lineStyle(2,0xffffff,.45);g.lineBetween(x-size*.33*contract,y-size*.14,x+size*.29*contract,y-size*.31);
    g.fillStyle(0xffeccc,1);g.fillCircle(x+size*.35*contract,y-size*.12,size*.12);
    g.fillStyle(night,1);g.fillCircle(x+size*.39*contract,y-size*.12,size*.065);
  }
  function water(g,t,map){
    g.clear();
    const palette=[0x1b5454,0x235768,0x335364];
    g.fillStyle(night,1);g.fillRect(0,0,W,H);
    for(let j=0;j<12;j++){g.fillStyle(palette[map],.07+j*.03);g.fillRect(0,H*j/12,W,H/12+1);}
    g.fillStyle(0xffffff,.085);
    for(let i=0;i<14;i++){
      let x=(i*83+(reduced?0:t*.012))%W,y=(i*32+22)%H;
      g.fillRoundedRect(x,y,37+(i%4)*10,2,1);
    }
    for(let i=0;i<8;i++){
      g.lineStyle(1,mint,.18);
      const x=(i*137+23)%W,y=H*.18+(i*23)%(H*.74);
      g.strokeEllipse(x,y,16+(i%3)*15,4+(i%3)*4);
    }
    g.fillStyle(0x5e4e38,.98);g.fillRoundedRect(W*.44,H*.62,W*.11,H*.16,9);
    g.lineStyle(3,0xc3aa76,.8);g.lineBetween(W*.45,H*.655,W*.54,H*.742);
    g.lineStyle(1,0x0c2d32,.75);g.strokeRoundedRect(W*.44,H*.62,W*.11,H*.16,9);
    if(map===1){
      g.fillStyle(0x363331,1);g.fillRoundedRect(0,0,W*.26,22,6);g.fillRoundedRect(W*.72,H-18,W*.28,18,6);
      g.lineStyle(2,0xb48c56,.7);for(let i=0;i<7;i++)g.lineBetween(i*26,4,i*26,18);
    }else if(map===2){
      g.fillStyle(forest,.9);g.fillEllipse(W*.9,H*.88,154,38);g.fillEllipse(W*.1,H*.1,120,25);
      g.lineStyle(2,0xf0c565,.48);g.strokeCircle(W*.9,H*.83,17);g.strokeCircle(W*.91,H*.823,26);
    }
  }
  function pond(g,t,state){
    g.clear();g.fillStyle(night,1);g.fillRect(0,0,W,H);
    for(let j=0;j<12;j++){g.fillStyle(0x1d6170,.05+j*.042);g.fillRect(0,H*j/12,W,H/12+1);}
    g.fillStyle(0xd39b54,.3);g.fillEllipse(W*.5,H*.95,W*1.1,H*.35);
    for(let i=0;i<24;i++){
      const x=(i*27+12)%W,y=20+(i*42+H-(reduced?0:t*.036%H))%H;
      g.lineStyle(1,mint,.28);g.strokeCircle(x,y,2+i%5);
    }
    (state?.layout||[]).forEach(entry=>{
      const index=entry.place, col=index%6,row=Math.floor(index/6);
      const x=(col+.5)*W/6+(reduced?0:Math.sin(t*.001+col)*14), y=(row+.5)*H/4+(reduced?0:Math.cos(t*.001+row)*9);
      if(entry.item<12)fish(g,x,y,colors[entry.item%colors.length],24,entry.rotation%180===0?1:-1);
      else{
        g.fillStyle(colors[entry.item%colors.length],.85);g.fillEllipse(x,y+10,43,24);
        g.strokeEllipse(x,y+10,52,27);
      }
    });
  }
  function mount(host,kind,callbacks){
    let sceneGame;
    let graphics, latest, net;
    const updateFrame=(time)=>{
      if(!graphics||!latest)return;
      if(kind==='aquarium'){pond(graphics,time,latest);return;}
      water(graphics,time,latest.map);
      for(const p of (callbacks.targets?.()||[])){
        const x=p.x*W/100,y=p.y*H/100;
        fish(graphics,x,y,p.gold?gold:mint,p.gold?15:23,p.direction);
        graphics.lineStyle(p.gold?2:1,0xffe5a5,p.gold?.72:.34);
        graphics.strokeCircle(x,y,p.gold?21:31);
      }
      const aim=callbacks.aim?.();
      if(aim){
        const x=aim.x*W/100,y=aim.y*H/100;
        graphics.lineStyle(2,0xffead1,.9);graphics.strokeCircle(x,y,13);
        graphics.lineBetween(x-20,y,x-8,y);graphics.lineBetween(x+8,y,x+20,y);
        graphics.lineBetween(x,y-20,x,y-8);graphics.lineBetween(x,y+8,x,y+20);
      }
      if(net){
        const elapsed=time-net.start;
        if(elapsed>410)net=null;
        else{
          const x=net.x*W/100,y=net.y*H/100;
          graphics.lineStyle(2,0xffffff,(1-elapsed/410)*.87);
          graphics.strokeCircle(x,y,9+elapsed*.1);graphics.strokeCircle(x,y,5+elapsed*.073);
        }
      }
    };
    const scene={
      create(){
        graphics=this.add.graphics();
        if(kind==='river')this.input.on('pointerup',p=>{
          if(!latest)return;
          callbacks.cast(clamp(p.x*100/W),clamp(p.y*100/H));
        });
      },
      update: updateFrame
    };
    sceneGame=new Phaser.Game({type:Phaser.CANVAS,parent:host,width:W,height:H,backgroundColor:'#0e2933',
      banner:false,transparent:false,audio:{noAudio:true},input:{keyboard:false,gamepad:false},
      render:{antialias:true,roundPixels:false},scale:{mode:Phaser.Scale.FIT,autoCenter:Phaser.Scale.CENTER_BOTH},scene});
    const observer=new ResizeObserver(()=>{if(sceneGame?.isBooted&&host.clientWidth)sceneGame.scale.refresh();});
    observer.observe(host);
    return {set(data){latest=data;},cast(x,y){if(!reduced)net={x,y,start:sceneGame.loop.time};},destroy(){observer.disconnect();sceneGame?.destroy(true);sceneGame=null;}};
  }
  window.RakovarMarinaScene={mount};
})();
