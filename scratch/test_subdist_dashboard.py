import os, sys
sys.path.insert(0, r'd:\HiveForest\Application\hiveforest\hiveforest-main')
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cfg.settings')
django.setup()
from django.test import Client
from django.contrib.auth import get_user_model
User = get_user_model()
client = Client()
u = User.objects.filter(is_superuser=True).first()
if u:
    client.force_login(u)
res = client.get('/en/bom/customer-maintenance/sub-distributor/dashboard/')
print('SubDist Dashboard Status:', res.status_code)
content = res.content.decode('utf-8')
print('Has CARTO Voyager:', 'basemaps.cartocdn.com/rastertiles/voyager' in content)
print('Has data-accordion="true":', 'data-accordion="true"' in content)
