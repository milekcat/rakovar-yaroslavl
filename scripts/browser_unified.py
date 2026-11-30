"""Run the website-first smoke on an isolated SQLite database and local Chrome."""
import argparse
import json
import os
from pathlib import Path
from socket import socket
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.request

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def run(args, temporary):
    app_python, output, chromium = args.app_python, args.output.resolve(), args.chromium
    output.mkdir(parents=True, exist_ok=True)
    with socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    origin=f'http://127.0.0.1:{port}'
    password=secrets.token_urlsafe(25)
    hashed=subprocess.check_output([str(app_python),'-c','from werkzeug.security import generate_password_hash; print(generate_password_hash('+repr(password)+'))'],text=True).strip()
    env={**os.environ,'PORT':str(port),'SQLITE_DB_PATH':str(Path(temporary)/'synthetic.sqlite3'),'DEMO_MODE':'true',
         'DATABASE_URL':'','FLASK_SECRET_KEY':secrets.token_hex(32),'COOKIE_SECURE':'false',
         'INTEGRATION_ENCRYPTION_KEY':secrets.token_hex(32),'ADMIN_PASSWORD_HASH':hashed,
         'HIDE_STAFF_ENTRY':'true','MAX_BOT_TOKEN':'','YOOKASSA_TEST_SECRET':'','PYTHONUTF8':'1'}
    with (output/'server.log').open('wb') as log:
        server=subprocess.Popen([app_python,'-m','flask','--app','app','run','--port',str(port)],cwd=ROOT,env=env,stdout=log,stderr=log)
        try:
            for _ in range(70):
                try:
                    urllib.request.urlopen(origin+'/api/health',timeout=1);break
                except OSError:
                    if server.poll() is not None:raise RuntimeError('Isolated app stopped before readiness')
                    time.sleep(.15)
            else:raise RuntimeError('Isolated HTTP listener unavailable')
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path=chromium,headless=True,timeout=25000,args=[
                    '--no-first-run','--disable-background-networking','--disable-component-update','--disable-default-apps'])
                ctx=browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce',service_workers='allow')
                ctx.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin) else route.abort())
                pg=ctx.new_page()
                errors=[]
                pg.on('pageerror',lambda exc:errors.append(str(exc)))
                def visit(path):
                    res=pg.goto(origin+path,wait_until='domcontentloaded')
                    assert res.status==200,(path,res.status)
                report={'responsive':{},'scenarios':[]}
                for w in (320,360,375,390,430,768,1024,1280,1440):
                    pg.set_viewport_size({'width':w,'height':845})
                    rows={}
                    for path in ('/','/account','/club','/games','/games/match-4','/certificates'):
                        visit(path)
                        if path=='/games/match-4':
                            pg.locator('#start button').click()
                            pg.locator('#tile63').wait_for()
                        width=pg.evaluate('document.documentElement.scrollWidth')
                        rows[path]={'viewport':w,'width':width}
                    report['responsive'][str(w)]=rows
                pg.set_viewport_size({'width':390,'height':844})
                visit('/')
                pg.locator('#products .product-card').first.wait_for(timeout=12000)
                pg.evaluate("localStorage.setItem('rakovar_demo_cart',JSON.stringify({'live-crayfish-mini-kg':1}));")
                visit('/?cart=open')
                pg.locator('#cartBackdrop').wait_for()
                pg.locator('#weightEstimate').wait_for()
                pg.locator('#cartUpsell button').first.wait_for()
                pg.locator('#cartUpsell button').first.click()
                assert pg.locator('#cartItems .cart-line').count()==2
                pg.keyboard.press('Escape')
                visit('/games/match-4')
                pg.locator('#tile63').wait_for()
                pg.locator('#pause').click()
                pg.get_by_text('Партия на паузе. Прогресс сохранён.').wait_for()
                pg.reload(wait_until='domcontentloaded')
                pg.get_by_role('button',name='Продолжить').click()
                pg.locator('#tile63').wait_for()

                report['scenarios']+=['Cart additions, estimated weight, add action','Match-4 pause and resume after reload']
                pg.locator('#puzzleHint').click()
                pg.locator('.hinted-cell').first.wait_for()
                cells=[int(x) for x in pg.locator('.hinted-cell').evaluate_all("nodes=>nodes.map(n=>n.dataset.cell)")]
                assert len(cells)==2
                for cell in cells:pg.locator('#tile'+str(cell)).click()
                pg.get_by_text('Готово!',exact=False).wait_for(timeout=10000)
                report['scenarios'].append('Match-4 genuine line of four with server hint')

                def begin(slug,selector):
                    visit('/games/'+slug)
                    pg.locator('#start button').click()
                    pg.locator(selector).wait_for(timeout=15000)
                def click(selector):
                    pg.locator(selector).click()
                begin('merge','#cell41')
                click('#supply0');pg.wait_for_timeout(510);click('#supply0')
                pg.wait_for_timeout(350);click('#cell0');click('#cell1')
                pg.get_by_text('Раки в маринаде',exact=True).wait_for()
                click('#serve')
                pg.get_by_text('Заказ 2 из 15',exact=True).wait_for()
                pg.reload(wait_until='domcontentloaded')
                pg.get_by_text('Заказ 2 из 15',exact=True).wait_for()
                report['scenarios'].append('Merge two pieces, serve order, reload keeps progress')
                begin('aquarium','#spot23')
                pg.locator('#gameVisual canvas').wait_for()
                click('#spot0');pg.get_by_text('1 из 12',exact=False).wait_for()
                click('#rotate');pg.wait_for_timeout(260);click('#remove')
                pg.get_by_text('0 из 12',exact=False).wait_for()
                click('#undo');pg.get_by_text('1 из 12',exact=False).wait_for()
                assert pg.locator('#gameVisual canvas').evaluate("c => c.width>0 && c.height>0")
                report['scenarios'].append('Phaser aquarium, place, rotate, remove and undo')
                begin('chef','#station0')
                click('#station0');pg.get_by_text('Сейчас: Подача',exact=False).wait_for();pg.wait_for_timeout(350)
                click('#station3');pg.get_by_text('Креветочный салат',exact=True).wait_for()
                report['scenarios'].append('Chef station order and recipe completion')
                begin('memory','#tile11')
                pg.locator('#tile0').click()
                expect(pg.locator('#tile0')).not_to_have_attribute('data-piece','?')
                pg.wait_for_timeout(180)
                pg.locator('#tile1').click()
                expect(pg.locator('#moves')).to_contain_text('23')
                report['scenarios'].append('Memory real turn and hidden tiles')
                begin('river','#castNet')
                canvas=pg.locator('#gameVisual canvas');canvas.wait_for(timeout=15000)
                import math
                for attempt in range(5):
                    river=ctx.request.get(origin+'/api/marina/river').json()
                    st=river['state']; t=math.floor(max(0,river['server_ms']-st['started'])/100)
                    wave=(t*(1+st['map'])+st['seed']%160)%160
                    x=10+min(wave,160-wave);y=18+(st['seed']%61+(t//32)*19)%59
                    if 40<=x<=59 and 58<=y<=82:y-=12
                    bounds=canvas.bounding_box()
                    pg.mouse.click(bounds['x']+bounds['width']*x/100,bounds['y']+bounds['height']*y/100)
                    pg.wait_for_timeout(850)
                    if int(pg.locator('#score').inner_text().split()[-1])>0:break
                assert int(pg.locator('#score').inner_text().split()[-1])>0
                pg.locator('#pause').click();pg.get_by_text('Партия на паузе.',exact=False).wait_for()
                report['scenarios'].append('Phaser river, pointer cast scored by server, pause')

                visit('/')
                pg.evaluate("navigator.serviceWorker.ready.then(() => true)")
                names=pg.evaluate("caches.keys().then(async keys=>{const rs=[];for(const key of keys){for(const r of await (await caches.open(key)).keys())rs.push(new URL(r.url).pathname);}return rs;})")
                assert names and all(n=='/offline' or n.startswith('/static/pwa/') for n in names),names
                ctx.set_offline(True)
                offline=pg.goto(origin+'/account?offline=1',wait_until='domcontentloaded')
                assert 'Похоже, вы без связи' in pg.locator('h1').inner_text(),offline.status
                ctx.set_offline(False)
                report['scenarios'].append('PWA offline fallback, cache allowlist')
                visit('/certificates')
                expect(pg.locator('[data-gift-rub]')).to_have_count(11)
                token=ctx.request.get(origin+'/api/store/auth/token').json()['csrf_token']
                signup=ctx.request.post(origin+'/api/store/auth/register',
                    headers={'X-CSRF-Token':token},
                    data={'email':'local-gift-test@example.test','password':secrets.token_urlsafe(28)})
                assert signup.status==201
                visit('/certificates')
                pg.locator('[data-gift-rub="1500"]').click()
                purchase=pg.locator('#gift-form form')
                expect(purchase.locator('[name="amount_rub"]')).to_have_value('1500')
                purchase.locator('[name="recipient"]').fill('Получатель')
                with pg.expect_response(lambda reply: reply.url.endswith('/api/certificates/purchase')) as created:
                    purchase.get_by_role('button',name='Оформить заявку').click()
                assert created.value.status==201
                pg.wait_for_url('**/certificates/purchase/GIFT-*',wait_until='domcontentloaded')
                pid=pg.url.rsplit('/',1)[-1]
                expect(pg.locator('#gift-code')).to_have_count(0)

                staff_context=browser.new_context(reduced_motion='reduce')
                staff=staff_context.new_page()
                staff.goto(origin+'/team/rakovar-control/login',wait_until='domcontentloaded')
                staff.locator('[name="username"]').fill('owner')
                staff.locator('[name="password"]').fill(password)
                staff.get_by_role('button',name='Войти').click()
                expect(staff.locator('#adminNav')).to_be_visible()
                staff.goto(origin+'/admin/certificates',wait_until='domcontentloaded')
                card=staff.locator('[data-gift-endpoint="/api/admin/certificates/'+pid+'/issue"]')
                card.locator('[name="reference"]').fill('synthetic-browser-gift')
                card.locator('[name="confirmed"]').check()
                with staff.expect_response(lambda reply: reply.url.endswith('/issue')) as issued:
                    card.get_by_role('button',name='Подтвердить и выпустить код').click()
                assert issued.value.status==200

                pg.reload(wait_until='domcontentloaded')
                code=pg.locator('#gift-code').inner_text()
                assert code.startswith('RK-')
                visit('/account/balance')
                pg.locator('[name="code"]').fill(code)
                pg.get_by_role('button',name='Активировать').click()
                expect(pg.get_by_role('heading',name='Доступно 1 500 ₽')).to_be_visible()
                report['scenarios'].append('Gift catalog, pending purchase, staff receipt and buyer activation')
                staff_context.close()
                report['page_errors']=errors
                (output/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
                wide={(w,p):x for w,rows in report['responsive'].items() for p,x in rows.items() if x['width']>x['viewport']+1}
                assert not wide,wide
                assert not errors,errors
                print('Passed',sum(map(len,report['responsive'].values())),'viewport checks and',len(report['scenarios']),'browser scenarios')
                browser.close()
        finally:
            server.terminate()
            try:server.wait(timeout=5)
            except subprocess.TimeoutExpired:server.kill()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app-python', default=sys.executable)
    parser.add_argument('--chromium')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='rakovar-browser-unified-') as directory:
        run(args, directory)


if __name__ == '__main__':
    main()
