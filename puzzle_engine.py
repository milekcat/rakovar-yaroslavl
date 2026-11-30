"""Deterministic game rules. Scores, boards and timers are never supplied by players."""
import hashlib

FACES=('lobster','crab','shrimp','shell','fish','octopus','pearl','mussel','lemon','herbs','anchor','wave')
FACE_LABELS={'lobster':'раков','crab':'крабов','shrimp':'креветок','shell':'ракушек','fish':'рыбок','octopus':'осьминогов','pearl':'жемчужин','mussel':'мидий','lemon':'лимонов','herbs':'зелени','anchor':'якорей','wave':'волн'}
GAME_TITLES={'catch':'Морской улов','memory':'Морская память','reaction':'Поймай волну'}


class RulesError(ValueError):pass


class Generator:
    def __init__(self,seed,counter=0):self.seed=str(seed);self.counter=counter
    def number(self,n):
        value=int.from_bytes(hashlib.sha256((self.seed+':'+str(self.counter)).encode()).digest(),'big')
        self.counter+=1;return value%n
    def shuffle(self,values):
        for i in range(len(values)-1,0,-1):
            j=self.number(i+1);values[i],values[j]=values[j],values[i]


def face(value):return value.removeprefix('star:') if value else ''


def runs(board):
    result=[]
    for direction in ('row','col'):
        for line in range(8):
            cells=[line*8+i if direction=='row' else i*8+line for i in range(8)]
            streak=[];previous=''
            for cell in cells+[None]:
                value=face(board[cell]) if cell is not None else ''
                if value and value!='#' and value==previous:streak.append(cell)
                else:
                    if len(streak)>=4:result.append(streak)
                    streak=[cell] if cell is not None and value and value!='#' else []
                    previous=value
    return result


def neighbors(index):
    r,c=divmod(index,8)
    return [a*8+b for a,b in ((r-1,c),(r+1,c),(r,c-1),(r,c+1)) if 0<=a<8 and 0<=b<8]


def legal_swaps(board):
    valid=[]
    for a in range(64):
        if board[a]=='#':continue
        for b in (a+1,a+8):
            if b>=64 or b not in neighbors(a) or board[b]=='#' or face(board[a])==face(board[b]):continue
            board[a],board[b]=board[b],board[a]
            found=any(a in run or b in run for run in runs(board))
            board[a],board[b]=board[b],board[a]
            if found:valid.append((a,b))
    return valid


def _board(rng,config,blockers=None):
    blockers=set(config.get('blockers',[]) if blockers is None else blockers)
    for _ in range(100):
        board=[]
        for index in range(64):
            if index in blockers:board.append('#');continue
            choices=list(FACES[:config['colors']])
            if index%8>=3 and len({face(v) for v in board[index-3:index]})==1:
                choices=[v for v in choices if v!=face(board[index-1])]
            if index>=24 and len({face(board[index-i*8]) for i in (1,2,3)})==1:
                choices=[v for v in choices if v!=face(board[index-8])]
            board.append(choices[rng.number(len(choices))])
        if legal_swaps(board):return board
    raise RulesError('Не удалось подготовить поле. Проверьте размещение препятствий в настройках уровня.')


def _collapse(board,rng,colors):
    for col in range(8):
        start=0
        for end in range(9):
            if end<8 and board[end*8+col]!='#':continue
            cells=[row*8+col for row in range(start,end)]
            remaining=[board[i] for i in cells if board[i]]
            fresh=[FACES[rng.number(colors)] for _ in range(len(cells)-len(remaining))]
            for i,value in zip(cells,fresh+remaining):board[i]=value
            start=end+1


def _finish(state,config,won):
    state['status']='won' if won else 'lost'
    state['stars']=1+int(state['score']>=config['star_2'])+int(state['score']>=config['star_3']) if won else 0


def initial(game_id,seed,config,started_ms):
    rng=Generator(seed)
    state={'status':'active','score':0,'stars':0,'started_ms':started_ms,'last_action_ms':started_ms,
           'expires_ms':started_ms+config['time_seconds']*1000,'rng_counter':0}
    if game_id=='catch':
        state.update(board=_board(rng,config),moves_left=config['moves'],collected={},cleared_blockers=0,cascades=0,last_cleared=[])
    elif game_id=='memory':
        deck=list(FACES[:config['pairs']])*2;rng.shuffle(deck)
        state.update(deck=deck,matched=[],open_index=None,pending=[],reveal_until=0,turns=0,moves_left=config['moves'])
    elif game_id=='reaction':
        state.update(current_round=1,trials=[],goal_hits=config['goal_hits'],round_started_ms=started_ms+800)
        _target(state,rng,config)
    else:raise RulesError('Игра не найдена')
    state['rng_counter']=rng.counter
    return state


def _target(state,rng,config):
    width=config['target_width_percent']/100
    state['target_start']=(15+rng.number(max(1,70-config['target_width_percent'])))/100
    state['target_end']=state['target_start']+width
    state['period_ms']=config['period_ms']


def apply(game_id,state,action,at_ms,seed,config):
    if state['status']!='active':raise RulesError('Эта попытка уже завершена')
    if not isinstance(action,dict):raise RulesError('Проверьте выбранное действие')
    if at_ms<state['last_action_ms']:raise RulesError('Время действия не подтверждено. Обновите страницу.')
    if at_ms>=state['expires_ms']:
        _finish(state,config,False);return state
    if at_ms-state['last_action_ms']<config.get('min_action_ms',120):raise RulesError('Подождите немного перед следующим действием')
    rng=Generator(seed,state['rng_counter'])
    if game_id=='catch':_swap(state,action,rng,config)
    elif game_id=='memory':_flip(state,action,at_ms,config)
    elif game_id=='reaction':_stop(state,action,at_ms,rng,config)
    else:raise RulesError('Игра не найдена')
    state.update(last_action_ms=at_ms,rng_counter=rng.counter)
    return state


def _index(action,key,maximum):
    value=action.get(key)
    if isinstance(value,bool) or not isinstance(value,int) or not 0<=value<maximum:raise RulesError('Выберите фишку на игровом поле')
    return value


def _swap(state,action,rng,config):
    board=state['board']
    forced=[]
    if action.get('type')=='activate':
        if set(action)!={'type','index'}:raise RulesError('Сначала выберите усилитель')
        a=b=_index(action,'index',64)
        if not (board[a] or '').startswith('star:'):raise RulesError('Выберите фишку с золотой рамкой')
        forced=[a]
        matched=[]
    else:
        if set(action)!={'type','a','b'} or action['type']!='swap':raise RulesError('Для этого поля можно переставить две соседние фишки')
        a,b=_index(action,'a',64),_index(action,'b',64)
        if b not in neighbors(a) or board[a]=='#' or board[b]=='#':raise RulesError('Выберите две соседние фишки без препятствия')
        board[a],board[b]=board[b],board[a]
        matched=runs(board)
        if not any(a in run or b in run for run in matched):
            board[a],board[b]=board[b],board[a]
            raise RulesError('Перестановка должна собрать ряд из четырёх или больше одинаковых символов')
    state['moves_left']-=1;state['swaps_done']=state.get('swaps_done',0)+1;all_cleared=set();cascade=0
    while (matched or forced) and cascade<48:
        cascade+=1;cleared={i for run in matched for i in run}|set(forced);created={};forced=[]
        triggered=[i for i in cleared if board[i] and board[i].startswith('star:')]
        for i in triggered:
            row,col=divmod(i,8);cleared.update(row*8+x for x in range(8));cleared.update(x*8+col for x in range(8))
        for run in matched:
            if len(run)>=5:
                pivot=b if b in run else run[len(run)//2]
                if pivot not in triggered:created[pivot]='star:'+face(board[pivot])
        blocks={j for i in cleared for j in neighbors(i) if board[j]=='#'}|{i for i in cleared if board[i]=='#'}
        cleared.update(blocks)
        for i in cleared:
            if i in created:continue
            value=face(board[i])
            if value and value!='#':state['collected'][value]=state['collected'].get(value,0)+1
            board[i]=None
        for i,value in created.items():board[i]=value
        state['cleared_blockers']+=len(blocks)
        state['score']+=(len(cleared)-len(blocks)-len(created))*10*cascade+len(blocks)*20+len(created)*30
        all_cleared.update(cleared)
        _collapse(board,rng,config['colors']);matched=runs(board)
    state['cascades']+=cascade;state['last_cleared']=sorted(all_cleared)
    if matched or not legal_swaps(board):
        state['board']=_board(rng,config,[i for i,v in enumerate(board) if v=='#']);state['reshuffled']=True
    else:state['reshuffled']=False
    goals=state['score']>=config['goal_score'] and state['cleared_blockers']>=config.get('goal_blocks',0)
    if config.get('goal_face') and config.get('goal_count'):goals=goals and state['collected'].get(config['goal_face'],0)>=config['goal_count']
    if goals and state['swaps_done']>=config.get('min_swaps',0):_finish(state,config,True)
    elif state['moves_left']<=0:_finish(state,config,False)


def _flip(state,action,at_ms,config):
    if set(action)!={'type','index'} or action['type']!='flip':raise RulesError('Выберите закрытую карточку')
    index=_index(action,'index',len(state['deck']))
    if index in state['matched'] or index==state['open_index']:raise RulesError('Эта карточка уже открыта')
    if state['pending']:
        if at_ms<state['reveal_until']:raise RulesError('Запомните пару и дождитесь закрытия карточек')
        state['pending']=[]
    if state['open_index'] is None:state['open_index']=index;return
    first=state['open_index'];state['open_index']=None;state['turns']+=1;state['moves_left']-=1
    if state['deck'][first]==state['deck'][index]:
        state['matched'].extend([first,index]);state['score']+=100
    else:state['pending']=[first,index];state['reveal_until']=at_ms+800
    if len(state['matched'])==len(state['deck']):
        state['score']+=max(0,state['moves_left'])*10+max(0,(state['expires_ms']-at_ms)//1000)
        _finish(state,config,state['score']>=config['goal_score'])
    elif state['moves_left']<=0:_finish(state,config,False)


def _stop(state,action,at_ms,rng,config):
    if set(action)!={'type'} or action['type']!='stop':raise RulesError('Для этого раунда нажмите «Поймать волну»')
    elapsed=at_ms-state['round_started_ms']
    if elapsed<0:raise RulesError('Дождитесь начала движения маркера')
    if elapsed>config.get('round_seconds',12)*1000:phase=-1;hit=False;score=0
    else:
        phase=(elapsed%state['period_ms'])/state['period_ms'];hit=state['target_start']<=phase<=state['target_end']
        center=(state['target_start']+state['target_end'])/2
        score=max(0,1000-int(abs(phase-center)/(config['target_width_percent']/200)*500)) if hit else 0
    state['trials'].append({'round':state['current_round'],'position':round(phase,4),'hit':hit,'score':score})
    state['score']+=score
    if state['current_round']>=config['rounds']:
        _finish(state,config,sum(t['hit'] for t in state['trials'])>=config['goal_hits'] and state['score']>=config['goal_score'])
    else:
        state['current_round']+=1;state['round_started_ms']=at_ms+800;_target(state,rng,config)


def replay(game_id,seed,config,started_ms,actions):
    state=initial(game_id,seed,config,started_ms)
    for record in actions:apply(game_id,state,record['action'],record['at_ms'],seed,config)
    return state


def public_state(game_id,state,config,now_ms):
    public={key:state[key] for key in ('status','score','stars','moves_left','collected','cleared_blockers','cascades','reshuffled','last_cleared','board','current_round','trials','goal_hits','period_ms','target_start','target_end') if key in state}
    public.update(min_swaps=config.get('min_swaps',0),swaps_done=state.get('swaps_done',0),goal_score=config['goal_score'],goal_face=config.get('goal_face',''),goal_count=config.get('goal_count',0),goal_blocks=config.get('goal_blocks',0),rounds=config.get('rounds',0))
    if game_id=='memory':
        visible=set(state['matched'])
        if state['open_index'] is not None:visible.add(state['open_index'])
        if state['pending'] and now_ms<state['reveal_until']:visible.update(state['pending'])
        public.update(size=len(state['deck']),pairs=config['pairs'],matched=state['matched'],turns=state['turns'],visible={str(i):state['deck'][i] for i in visible},reveal_until=state['reveal_until'])
    if game_id=='reaction':public['round_started_ms']=state['round_started_ms']
    return public
