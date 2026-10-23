import os
import sys

sys.path.insert(0, r"d:\HiveForest\Application\hiveforest\hiveforest-main")
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cfg.settings')
import django
django.setup()

from django.template import Template, Context
from django.utils import translation

for lang in ['en', 'id']:
    translation.activate(lang)
    t = Template("{% url 'admin:index' %}")
    print(lang, '->', t.render(Context({})))
