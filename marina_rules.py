"""Validated game moves for the restaurant, aquarium, river and kitchen."""
ITEMS = [
    ['Рак','Раки в маринаде','Порция раков','Рачий сет'],
    ['Креветка','Чищеные креветки','Порция креветок','Креветочный сет'],
    ['Краб','Мясо краба','Порция краба','Крабовый сет'],
]
ORDERS = [
    [[0,1]], [[1,1]], [[2,1]], [[0,1],[1,1]], [[2,2]], [[0,2]], [[1,2],[2,1]],
    [[0,1],[1,1],[2,1]], [[2,2],[0,1]], [[1,3]], [[0,2],[2,2]], [[0,3]],
    [[1,2],[1,2],[2,1]], [[2,3],[0,1]], [[0,2],[1,2],[2,2],[0,1]],
]
SPECIES = ['Речной окунь','Янтарная рыбка','Серебрянка','Синий скат','Речной краб','Садовая улитка',
           'Коридорас','Мятный краб','Тёмная улитка','Окунь-полосатик','Морская звезда','Скат-орляк']
DECOR = ['Галька','Коряга','Кувшин','Амфора','Якорь','Коралловая ветвь','Трава','Каменная арка',
         'Базальт','Раковина','Фонарь','Штурвал','Сундук','Речной мостик','Лес камышей']
STATIONS = ['Продукты','Подготовка','Плита','Подача']
MENU = [
    ['Речная закуска',[0,3]], ['Креветочный салат',[0,1,3]], ['Тёплые мидии',[0,2,3]],
    ['Крабовая тарелка',[0,1,3]], ['Обед на причале',[0,1,2,3]], ['Бульон капитана',[0,2,1,3]],
    ['Уха рыбака',[0,1,2,3]], ['Салат с зеленью',[0,1,3]], ['Тёплый сет',[0,2,1,3]],
    ['Праздничная подача',[0,1,2,1,3]], ['Закуска шефа',[0,1,3]], ['Речное ассорти',[0,1,2,1,3]],
    ['Морская похлёбка',[0,1,2,3]], ['Крабовый ужин',[0,2,1,2,3]], ['Ужин маячника',[0,1,2,1,3]],
]
MAPS = ['Тихая заводь','Старый причал','Пролив маяка']


class MoveError(ValueError):
    pass


def require(ok,message):
    if not ok:raise MoveError(message)


def index(value,limit):
    require(type(value) is int and 0<=value<limit,'Выберите доступную ячейку.')
    return value


def start(game,level,seed,now):
    common={'phase':'active','score':0,'stars':0}
    if game=='merge':
        return dict(board=[None]*42,shelf=None,undo=None,done=0,ready=0,**common)
    if game=='aquarium':
        return dict(layout=[],undo=None,**common)
    if game=='chef':
        return dict(step=0,ready=0,deadline=0,done=0,combo=0,mode='relaxed',**common)
    return dict(map=level-1,seed=seed,started=now,last=-1000,hits=0,chain=0,best_chain=0,gold=0,duration=45000,message='',**common)


def merge(state,action,now):
    board=state['board'];cmd=action['type']
    if cmd=='produce':
        chain=index(action.get('chain'),3)
        require(None in board and now>=state['ready'],'Дождитесь поставки или освободите ячейку.')
        board[board.index(None)]=[chain,0]
        state.update(ready=now+400,undo=None)
    elif cmd=='serve':
        require(state['done']<len(ORDERS),'Все заказы поданы.')
        next_board=list(board)
        for product in ORDERS[state['done']]:
            require(product in next_board,'Соберите все блюда текущего заказа.')
            next_board[next_board.index(product)]=None
        state.update(board=next_board,done=state['done']+1,undo=None,score=state['score']+100)
        if state['done']==len(ORDERS):state.update(phase='won',stars=3)
    elif cmd=='undo':
        require(state['undo'],'Отменять нечего.')
        state['board'],state['shelf']=state['undo']
        state['undo']=None
    else:
        i=index(action.get('from'),42);item=board[i]
        snapshot=[list(board),state['shelf']]
        if cmd=='shelf':
            require(bool(item)!=bool(state['shelf']),'Понадобится свободная ячейка или место на полке.')
            board[i],state['shelf']=state['shelf'],item
        elif cmd=='recycle':
            require(item,'Выберите предмет.')
            board[i]=None
        elif cmd=='move':
            j=index(action.get('to'),42)
            require(i!=j and item,'Выберите продукт и новую ячейку.')
            current=board[j]
            if current:
                require(current==item and item[1]<3,'Объединяются одинаковые предметы до четвёртой ступени.')
                board[j]=[item[0],item[1]+1]
            else:board[j]=item
            board[i]=None
        else:raise MoveError('Такое действие недоступно.')
        state['undo']=snapshot


def aquarium(state,action,unlock):
    cmd=action['type'];layout=state['layout']
    if cmd=='undo':
        require(state['undo'] is not None,'Отменять нечего.')
        state['layout'],state['undo']=state['undo'],None
        return
    item=index(action.get('item'),len(SPECIES)+len(DECOR))
    ordinal=item if item<len(SPECIES) else item-len(SPECIES)
    require(ordinal<3+unlock,'Обитатель откроется после заказов в «Ресторане на причале».')
    existing=next((x for x in layout if x['item']==item),None)
    old=[dict(x) for x in layout]
    if cmd=='place':
        place=index(action.get('place'),24)
        require(not any(x['place']==place and x['item']!=item for x in layout),'Это место занято.')
        require(existing or len(layout)<12,'В аквариуме может быть не больше 12 предметов.')
        if existing:existing['place']=place
        else:layout.append({'item':item,'place':place,'rotation':0})
    elif cmd=='rotate':
        require(existing,'Сначала разместите предмет.')
        existing['rotation']=(existing['rotation']+90)%360
    elif cmd=='remove':
        require(existing,'Сначала разместите предмет.')
        layout.remove(existing)
    else:raise MoveError('Такое действие недоступно.')
    state['undo']=old


def chef(state,action,now):
    cmd=action['type']
    if cmd=='mode':
        require(action.get('mode') in ('relaxed','timed') and not state['step'],'Переключиться можно между заказами.')
        state['mode']=action['mode']
        return
    require(state['done']<len(MENU),'Смена завершена.')
    if state['deadline'] and now>=state['deadline']:
        state.update(step=0,ready=0,deadline=0,combo=0);return
    steps=MENU[state['done']][1]
    station=action.get('station')
    require(cmd=='station' and type(station) is int and station==steps[state['step']],'Соблюдайте порядок станций.')
    require(now>=state['ready'],'Станция ещё занята.')
    if not state['step'] and state['mode']=='timed':
        state['deadline']=now+max(12000,28000-state['done']*700)
    state['step']+=1
    state['ready']=now+[240,650,1100,250][station]
    if state['step']==len(steps):
        state.update(done=state['done']+1,step=0,deadline=0,combo=state['combo']+1,score=state['score']+100)
        if state['done']==len(MENU):state.update(phase='won',stars=3)


def targets(seed, chart, tick):
    wave=(tick*(1+chart)+seed%160)%160
    ordinary={'x':10+min(wave,160-wave),'y':18+((seed%61+(tick//32)*19)%59),
              'gold':False,'direction':1 if wave<80 else -1}
    bonus=(tick*(2+chart)+(seed%149)*3)%172
    golden={'x':7+min(bonus,172-bonus),'y':24+((seed%53+(tick//40)*13+31)%54),
            'gold':True,'direction':1 if bonus<86 else -1}
    return [ordinary,golden] if 17<=tick%64<=40 else [ordinary]


def river(state,action,now):
    elapsed=max(0,now-state['started'])
    if elapsed>=state['duration']:
        won=state['hits']>=2+state['map']
        stars=1+int(state['hits']>=6)+int(state.get('gold',0)>=2) if won else 0
        state.update(phase='won' if won else 'lost',stars=stars,message='Время промысла закончилось.')
        return
    require(action['type']=='cast','Выберите точку заброса.')
    x,y=index(action.get('x'),101),index(action.get('y'),101)
    tick=elapsed//100
    require(tick-state['last']>=5,'Дождитесь возвращения сети.')
    state['last']=tick
    in_wood=44<=x<=55 and 62<=y<=78
    hit=None
    if not in_wood:
        for fish in reversed(targets(state['seed'],state['map'],tick)):
            dist=(x-fish['x'])**2+(y-fish['y'])**2
            radius=9 if fish['gold'] else 13-state['map']
            if dist<=radius**2:
                hit=(fish['gold'],dist);break
    if hit is None:
        state['chain']=0
        state['message']='Сеть задела корягу.' if in_wood else 'Мимо. Попробуйте опередить цель.'
        return
    gold,distance=hit
    state['chain']=state.get('chain',0)+1;state['hits']+=1
    state['best_chain']=max(state.get('best_chain',0),state['chain'])
    state['gold']=state.get('gold',0)+int(gold)
    state['score']+=(35 if gold else 20)-distance//12+min(10,state['chain']-1)
    state['message']='Золотой улов!' if gold else 'Есть улов!'

def move(game,state,action,now,unlock):
    if game=='merge':merge(state,action,now)
    elif game=='aquarium':aquarium(state,action,unlock)
    elif game=='chef':chef(state,action,now)
    else:river(state,action,now)
