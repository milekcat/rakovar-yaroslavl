"""Cart additions grounded in confirmed co-purchases and published catalog items."""
import datetime as dt
import json
from collections import Counter

PAIRINGS = {
    'Раки': ('sauce-creamy-garlic','sauce-sweet-chili'),
    'Живые раки': ('crayfish-cooking-kit','sauce-creamy-garlic'),
    'Креветки': ('sauce-sweet-chili','sauce-creamy-garlic'),
    'Лангустины': ('sauce-sweet-chili','sauce-creamy-garlic'),
    'Мидии и моллюски': ('sauce-creamy-garlic',),
    'Сеты': ('sauce-sweet-chili','sauce-creamy-garlic'),
    'Бургеры': ('sauce-cheese','sauce-ketchup'),
    'Комбо': ('sauce-cheese','sauce-ketchup'),
    'Рыба': ('sauce-creamy-garlic',),
}


def recommendations(c,store,ids,settings):
    if not ids or settings['cart_advice_mode']=='off' or not settings['accepting_orders']:return []
    products={p['id']:p for p in store.catalog(c)}
    chosen={pid for pid in ids if pid in products}
    if not chosen:return []
    suggestions=[]
    if settings['cart_advice_mode']=='auto':
        end=store.now()
        start=(dt.datetime.fromisoformat(end)-dt.timedelta(days=90)).isoformat(timespec='seconds')
        counts=Counter()
        for row in c.execute("""SELECT o.items_json FROM orders o JOIN shop_order_quotes q ON q.order_id=o.id
          JOIN shop_order_settlements p ON p.order_id=o.id AND p.kind='receipt'
          WHERE q.sales_mode='live' AND o.is_demo=0 AND o.status='completed'
            AND o.created_at BETWEEN ? AND ?
            AND NOT EXISTS(SELECT 1 FROM shop_order_settlements f WHERE f.order_id=o.id AND f.kind='refund')
          ORDER BY o.created_at DESC,o.id LIMIT 500""",(start,end)):
            purchased={i['id'] for i in json.loads(row['items_json']) if i.get('id') and not i.get('gift') and i.get('line_total',0)>0}
            if purchased & chosen:counts.update(purchased-chosen)
        suggestions.extend((pid,'Покупали вместе') for pid,n in sorted(counts.items(),key=lambda pair:(-pair[1],pair[0])) if n>=3)
    suggestions.extend((pid,'Выбор магазина') for pid in settings['cart_advice_products'])
    if settings['cart_advice_mode']=='auto':
        for pid in dict.fromkeys(ids):
            if pid in products:suggestions.extend((addon,'Подходит к заказу') for addon in PAIRINGS.get(products[pid]['category'],()))
    result=[]
    for pid,reason in suggestions:
        product=products.get(pid)
        if pid in chosen or not product or product['available_quantity']<product['quantity_step']:continue
        if not store.a.DEMO_MODE and not (product['stock_tracked'] and product['price_verified'] and product['stock_confirmed']):continue
        chosen.add(pid)
        result.append({'id':pid,'reason':reason})
        if len(result)==3:break
    return result
