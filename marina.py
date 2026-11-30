"""Durable browser games with server time, per-owner sessions and revision checks."""
from datetime import datetime, timezone
import json
import secrets
import time
from zoneinfo import ZoneInfo

from flask import Response, abort, jsonify, render_template, request, session

import marina_rules as rules
import puzzle_engine as puzzle

ISLANDS = ('Причал','Северная отмель','Две бухты','Перламутровый берег','Речной риф',
           'Волна','Каменная гряда','Маяк','Белый песок','Остров крабов','Течение','Старые буи',
           'Синий пролив','Тихая лагуна','Дальний якорь','Морская почта','Глубокая вода','Архипелаг','Фарватер','Остров Раковаръ')

GAMES = {
    'match-4': ('Морские кристаллы','Соберите линию из четырёх. Двадцать островов с разными целями.',20),
    'merge': ('Ресторан на причале','Объединяйте продукты и подавайте пятнадцать заказов.',1),
    'aquarium': ('Свой аквариум','Расставляйте обитателей. Новые виды открывает ресторан.',1),
    'river': ('Морской улов','Забрасывайте сеть в движущуюся цель. Три участка реки.',3),
    'chef': ('Морской шеф','Проведите блюда через станции, с таймером или в своём темпе.',1),
    'memory': ('Морская память','Открывайте пары, запоминая положение фигур.',3),
}
TIME_ZONE = ZoneInfo('Europe/Moscow')
MINUTE_FORMAT = '%Y-%m-%dT%H:%M'


def now_ms():
    return time.time_ns()//1000000


def puzzle_config(game,number,timed):
    if game=='memory':
        pairs=(6,8,12)[number-1]
        return dict(time_seconds=150 if timed else 1440,moves=pairs*4,pairs=pairs,goal_score=pairs*100,
                    star_2=pairs*110,star_3=pairs*128,min_action_ms=120)
    blocks=[10,13,26,29,42,45,49,54]
    target=40 if number==1 else 100+(number-1)*40
    count=0 if number<5 else min(8,1+(number-5)//2)
    return dict(time_seconds=(150 if timed else 1440),moves=19+number,colors=3 if number<12 else 4,
        blockers=blocks[:count],goal_score=target,goal_face=puzzle.FACES[number%3] if number%4==0 else '',
        goal_count=4+number//4,goal_blocks=count//2,min_swaps=1 if number==1 else min(9,2+(number-2)//2),star_2=target+80,star_3=target+220,min_action_ms=110)


def read(c,guest,game):
    row=c.execute('SELECT * FROM marina_games WHERE guest_id=? AND game=?',(guest,game)).fetchone()
    return (row['revision'],row['session_id'],json.loads(row['state_json'])) if row else (-1,'',None)


def save(c,store,guest,game,rev,ident,packet):
    encoded=json.dumps(packet,ensure_ascii=False,separators=(',',':'))
    if rev==-1:
        row=c.execute("""INSERT INTO marina_games(guest_id,game,revision,session_id,state_json,updated_at)
          VALUES(?,?,0,?,?,?) ON CONFLICT DO NOTHING""",(guest,game,ident,encoded,store.now()))
    else:
        row=c.execute("""UPDATE marina_games SET revision=revision+1,session_id=?,state_json=?,updated_at=?
                          WHERE guest_id=? AND game=? AND revision=?""",(ident,encoded,store.now(),guest,game,rev))
    if row.rowcount!=1:abort(409,description='game_revision_conflict')
    return rev+1


def schedules(c):
    return {row['game']:dict(row) for row in c.execute('SELECT game,shown,starts_at,ends_at FROM marina_settings')}


def enabled(c):
    timestamp = datetime.now(timezone.utc).strftime(MINUTE_FORMAT)
    enabled_games = dict(GAMES)
    for slug, row in schedules(c).items():
        too_early = row['starts_at'] and timestamp < row['starts_at']
        too_late = row['ends_at'] and timestamp >= row['ends_at']
        if not row['shown'] or too_early or too_late:
            enabled_games.pop(slug, None)
    return enabled_games


def calendar_time(value, output=False):
    if value == '':
        return ''
    try:
        if not isinstance(value, str) or len(value) != 16:
            raise ValueError
        parsed = datetime.strptime(value, MINUTE_FORMAT)
        if not output and not 2000 <= parsed.year <= 2100:
            raise ValueError
        source, target = (timezone.utc, TIME_ZONE) if output else (TIME_ZONE, timezone.utc)
        return parsed.replace(tzinfo=source).astimezone(target).strftime(MINUTE_FORMAT)
    except ValueError:
        abort(400, description='game_invalid_calendar')


def phase(game,packet,now):
    state=packet['state']
    if packet.get('paused_at') is not None:return 'paused'
    if game in ('match-4','memory'):
        if packet['timed'] and state['status']=='active' and now>=state['expires_ms']:return 'lost'
        return state['status']
    return state['phase']


def public(c,guest,game,rev,ident,packet,now):
    if not packet:return {'revision':rev,'state':None,'server_ms':now}
    state=packet['state']
    data=state
    if game in ('match-4','memory'):
        data=puzzle.public_state('catch' if game=='match-4' else 'memory',state,packet['config'],packet.get('paused_at') or now)
        data['expires_ms']=state['expires_ms'] if packet['timed'] else None
    restaurant=(read(c,guest,'merge')[2] or {}).get('state',{})
    return dict(revision=rev,session_id=ident,state=data,phase=phase(game,packet,now),level=packet['level'],
                timed=packet['timed'],hint=packet.get('hint',[]),hints_left=packet.get('hints_left',3),server_ms=now,unlock=restaurant.get('done',0))


def award(c,store,guest,game,packet):
    state=packet['state']
    c.execute("""INSERT INTO marina_progress(guest_id,game,level,best_score,stars,xp,completed_at) VALUES(?,?,?,?,?,?,?)
       ON CONFLICT(guest_id,game,level) DO UPDATE SET
       best_score=CASE WHEN excluded.best_score>marina_progress.best_score THEN excluded.best_score ELSE marina_progress.best_score END,
       stars=CASE WHEN excluded.stars>marina_progress.stars THEN excluded.stars ELSE marina_progress.stars END""",
       (guest,game,packet['level'],state['score'],state['stars'],20+packet['level'],store.now()))


def xp(c,guest):
    return c.execute('SELECT COALESCE(SUM(xp),0) FROM marina_progress WHERE guest_id=?',(guest,)).fetchone()[0]


def play(c,store,guest,game,data):
    rev,ident,packet=read(c,guest,game);now=now_ms()
    if data is None:return public(c,guest,game,rev,ident,packet,now)
    if type(data.get('revision')) is not int or data['revision']!=rev:abort(409,description='game_revision_conflict')
    command=data.get('command')
    if command=='start':
        level,timed=data.get('level'),data.get('timed',False)
        if type(level) is not int or not 1<=level<=GAMES[game][2] or type(timed) is not bool:abort(400)
        if packet and phase(game,packet,now) in ('active','paused') and data.get('replace_id')!=ident:abort(409,description='active_game')
        if game=='aquarium' and packet:abort(409,description='aquarium_already_created')
        seed=101*level if game=='match-4' else secrets.randbelow(2**31)
        config=puzzle_config(game,level,timed) if game in ('match-4','memory') else None
        state=puzzle.initial('catch' if game=='match-4' else 'memory',seed,config,now-125) if config else rules.start(game,level,seed,now)
        packet=dict(state=state,config=config,level=level,timed=timed,seed=seed,paused_at=None,hint=[],hints_left=3)
        ident=secrets.token_hex(16)
    else:
        if not packet or data.get('session_id')!=ident:abort(409,description='game_revision_conflict')
        state=packet['state'];current=phase(game,packet,now)
        if command=='pause' and current=='active':
            packet['paused_at']=now
        elif command=='resume' and current=='paused':
            delay=now-packet['paused_at']
            for field in ('expires_ms','reveal_until','started','ready','deadline'):
                if state.get(field):state[field]+=delay
            packet['paused_at']=None
        elif command=='hint' and current=='active' and game=='match-4':
            if not packet.get('hints_left',3):abort(409,description='Подсказки закончились.')
            options=puzzle.legal_swaps(state['board'])
            packet['hint']=list(options[0]) if options else []
            packet['hints_left']=packet.get('hints_left',3)-1
        elif command=='action' and current=='active':
            action=data.get('action')
            if not isinstance(action,dict) or not isinstance(action.get('type'),str):abort(400)
            try:
                if game in ('match-4','memory'):
                    if not packet['timed']:state['expires_ms']=now+86400000
                    puzzle.apply('catch' if game=='match-4' else 'memory',state,action,now,packet['seed'],packet['config'])
                else:
                    restaurant=read(c,guest,'merge')[2] if game=='aquarium' else None
                    rules.move(game,state,action,now,restaurant['state']['done'] if restaurant else 0)
            except (rules.MoveError,puzzle.RulesError) as err:abort(422,description=str(err))
            packet['hint']=[]
            if phase(game,packet,now)=='won':award(c,store,guest,game,packet)
        else:
            return public(c,guest,game,rev,ident,packet,now)
    rev=save(c,store,guest,game,rev,ident,packet)
    return public(c,guest,game,rev,ident,packet,now)


def register(store,route):
    a=store.a
    def hub():
        guest,_=store.identity()
        with store.db() as c:
            progress=[dict(r) for r in c.execute('SELECT game,level,stars,best_score FROM marina_progress WHERE guest_id=? ORDER BY level',(guest,))]
            active={r['game'] for r in c.execute('SELECT game FROM marina_games WHERE guest_id=?',(guest,))
                    if (p:=read(c,guest,r['game'])[2]) and phase(r['game'],p,now_ms()) in ('active','paused')}
            view=render_template('marina_hub.html',games=enabled(c),xp=xp(c,guest),active=active,progress=progress,wheel=a.DEMO_MODE)
            return Response(view,headers={'Cache-Control':'private, no-store'})
    route('/games','marina_hub',hub)

    def page(game):
        with store.db() as c:
            games=enabled(c)
        if game not in games:abort(404)
        cfg=dict(items=rules.ITEMS,orders=rules.ORDERS,species=rules.SPECIES,decor=rules.DECOR,menu=rules.MENU,stations=rules.STATIONS,maps=rules.MAPS,islands=ISLANDS)
        view=render_template('marina_game.html',game=game,meta=games[game],rules=cfg,csrf=a.csrf_token())
        return Response(view,headers={'Cache-Control':'private, no-store'})
    route('/games/<game>','marina_game',page)

    def api(game):
        if game not in GAMES:abort(404)
        guest,_=store.identity()
        if a.rate_limited('marina',180):abort(429)
        with store.db() as c:
            if game not in enabled(c):abort(404)
            if request.method=='POST':
                p=store.ensure_profile(c,guest)
                if p['blocked']:abort(403)
            return jsonify(play(c,store,guest,game,request.get_json() if request.method=='POST' else None))
    route('/api/marina/<game>','marina_api',api,('GET','POST'))

    def game_settings():
        if request.method=='POST':
            body=request.get_json()
            keys=body.get('shown')
            if not isinstance(keys,list) or any(not isinstance(slug,str) or slug not in GAMES for slug in keys):abort(400)
            calendar=body.get('calendar',{})
            if not isinstance(calendar,dict) or any(slug not in GAMES for slug in calendar):abort(400)
            updates={}
            for slug, dates in calendar.items():
                if not isinstance(dates,dict) or set(dates)!={'starts_at','ends_at'}:abort(400)
                first,last=calendar_time(dates['starts_at']),calendar_time(dates['ends_at'])
                if first and last and first>=last:abort(400,description='game_invalid_calendar')
                updates[slug]=(first,last)
            with store.db() as c:
                for slug in GAMES:
                    c.execute("""INSERT INTO marina_settings(game,shown) VALUES(?,?)
                      ON CONFLICT(game) DO UPDATE SET shown=excluded.shown""",(slug,int(slug in keys)))
                if updates:
                    c.executemany('UPDATE marina_settings SET starts_at=?,ends_at=? WHERE game=?',
                                  [(start,end,slug) for slug,(start,end) in updates.items()])
                a.audit(c,'set_visibility','marina','',{'shown':keys,'calendar':updates})
            return jsonify(ok=True)
        with store.db() as c:
            settings=schedules(c)
            for item in settings.values():
                for key in ('starts_at','ends_at'):
                    item[key]=calendar_time(item[key],output=True)
            players={row['game']:row['total'] for row in c.execute('SELECT game,COUNT(*) AS total FROM marina_games GROUP BY game')}
            wins={row['game']:row['total'] for row in c.execute('SELECT game,COUNT(*) AS total FROM marina_progress GROUP BY game')}
            return render_template('marina_admin.html',games=GAMES,settings=settings,available=enabled(c),
                                   players=players,wins=wins,csrf=session.get('admin_csrf'))
    route('/admin/games','marina_admin',game_settings,permission='games.write')
    route('/api/admin/marina/settings','marina_settings_save',game_settings,('POST',),permission='games.write')
