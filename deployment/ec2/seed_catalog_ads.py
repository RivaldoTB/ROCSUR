"""Generate an idempotent SQL seed from the storefront before migration."""
import re
from app import app
from db import SETUP_OFFERS, all_products


def sql(value):
    return "CONVERT(X'" + value.encode('utf8').hex() + "' USING utf8mb4)"


def seed():
    products = all_products()
    by_slug = {p['slug']: p['id'] for p in products}
    categories = sorted({p['category'] for p in products})
    entries = [(key, pid, percent, i) for i, (key, (pid, percent)) in enumerate(SETUP_OFFERS.items())]
    with app.test_client() as client:
        for placement, query in [('catalogo', {}), ('familia:perifericos', {'familia': 'perifericos'}),
                                 *((name, {'categoria': name}) for name in categories)]:
            response = client.get('/catalogo', query_string=query)
            if response.status_code != 200:
                raise RuntimeError(f'Catalog seed failed for {placement}')
            html = response.get_data(as_text=True)
            slugs = re.findall(r'<a class="catalog-ad" href="/producto/([^"]+)"', html)
            entries.extend((placement, by_slug[slug], 0, i) for i, slug in enumerate(slugs))
    print('START TRANSACTION;')
    print("INSERT IGNORE INTO storefront_settings (setting_key, payload) VALUES ('ads_initialized_v1', '{}');")
    print('SET @seed_ads = ROW_COUNT();')
    for placement, pid, percent, index in entries:
        print('INSERT INTO storefront_ads (placement, product_id, title, discount, sort) '
              f'SELECT {sql(placement)}, id, LEFT(name,180), {percent}, {index} FROM products '
              f'WHERE id={sql(pid)} AND @seed_ads=1;')
    print('COMMIT;')


if __name__ == '__main__':
    seed()
