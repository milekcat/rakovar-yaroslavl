"""Installable storefront with a static offline page and a narrow cache allowlist."""
from flask import jsonify, make_response, send_from_directory


def register(app, root, versions):
    @app.get('/manifest.webmanifest')
    def manifest():
        response=jsonify({
            'id':'/','name':'Раковаръ','short_name':'Раковаръ','description':'Каталог, заказы и морской клуб.',
            'lang':'ru','start_url':'/?source=pwa','scope':'/','display':'standalone','background_color':'#201910',
            'theme_color':'#201910','icons':[
                {'src':'/static/pwa/icon-192.png','sizes':'192x192','type':'image/png','purpose':'any'},
                {'src':'/static/pwa/icon-512.png','sizes':'512x512','type':'image/png','purpose':'any'},
                {'src':'/static/pwa/icon-mask.png','sizes':'512x512','type':'image/png','purpose':'maskable'}],
            'shortcuts':[{'name':'Каталог','url':'/#catalog'},{'name':'Клуб','url':'/club'}],
        })
        response.mimetype='application/manifest+json'
        return response

    @app.get('/sw.js')
    def service_worker():
        revision=versions.get('sw.js','1')
        response=make_response("const RAKOVAR_VERSION = "+repr(revision)+";\n"+(root/'static'/'sw.js').read_text(encoding='utf-8'))
        response.mimetype='application/javascript'
        response.headers['Cache-Control']='no-cache'
        response.headers['Service-Worker-Allowed']='/'
        return response

    @app.get('/offline')
    def offline():
        response=send_from_directory(root/'static'/'pwa','offline.html')
        response.headers['Cache-Control']='no-cache'
        return response
